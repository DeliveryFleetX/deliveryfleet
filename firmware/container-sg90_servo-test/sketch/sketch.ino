#include <Arduino_RouterBridge.h>
#include <Arduino_HardwareServo.h>
#include <string.h>

// MASILO | SG90 bench only. Disconnect the door and linkage before powering.
constexpr int SIGNAL_PIN = 9;
constexpr int MIN_US = 1000;   // Software limit, not a measured stop.
constexpr int OPEN_US = 2000;  // User-aligned open reference.
constexpr int NEXT_US = 25;
constexpr int STEP_US = 5;
constexpr int DEFAULT_CLOSED_US = 1000;  // Verified by operator with this horn alignment.
int closedUs = DEFAULT_CLOSED_US;  // SETCLOSE and CLEARCLOSE affect this session only.
int centerUs = OPEN_US;  // Command reference only. Boot never commands motion.
HardwareServo servo;
bool ready = false;
int queuedBytes = 0;  // Do not replay motion commands submitted during a move.

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, HIGH);
  // HardwareServo 0.0.1 permits a 0 us pulse to disable the output.
  ready = servo.attach(SIGNAL_PIN, 0, OPEN_US) != INVALID_SERVO;
  if (ready) servo.writeMicroseconds(0);
  Bridge.begin();
  Monitor.begin();
}

void moveOnce(bool sweep) {
  digitalWrite(LED_BUILTIN, LOW);
  servo.writeMicroseconds(centerUs);
  delay(1000);
  if (sweep) {
    servo.writeMicroseconds(closedUs);
    delay(800);
    servo.writeMicroseconds(OPEN_US);
    delay(800);
    servo.writeMicroseconds(centerUs);
    delay(800);
  }
  // Stop PWM before any blocking console output. This does not cut power.
  servo.writeMicroseconds(0);
  digitalWrite(LED_BUILTIN, HIGH);
}

int parseTarget(const char* cmd) {
  if (!strcmp(cmd, "+")) return centerUs + STEP_US;
  if (!strcmp(cmd, "-")) return centerUs - STEP_US;
  if (strlen(cmd) != 4) return -1;
  int us = 0;
  for (int i = 0; i < 4; ++i) {
    if (cmd[i] < '0' || cmd[i] > '9') return -1;
    us = us * 10 + (cmd[i] - '0');
  }
  return us;
}

void reportCenter() {
  Monitor.print("center_us=");
  Monitor.print(centerUs);
  Monitor.print(" | closed_us=");
  if (closedUs) Monitor.print(closedUs);
  else Monitor.print("UNSET");
  Monitor.print(" | open_us=");
  Monitor.print(OPEN_US);
  Monitor.println(" | 1000..2000 us | SETCLOSE | +/- 5 us");
}

void handleCommand(const char* cmd, bool queued) {
  if (!ready) {
    Monitor.println("ERROR | D9 attach failed");
    return;
  }
  if (!strcmp(cmd, "CHECK")) {
    Monitor.println("READY | D9 attached | no position command");
    reportCenter();
    return;
  }
  const bool sweep = !strcmp(cmd, "TEST");
  if (!strcmp(cmd, "SETCLOSE") || !strcmp(cmd, "SET")) {
    if (centerUs >= OPEN_US) {
      Monitor.println("ERROR | open position cannot be closed");
      return;
    }
    closedUs = centerUs;
    Monitor.println("CLOSE reference set in RAM | no motion");
    reportCenter();
    return;
  }
  if (queued) {
    Monitor.println("BUSY | skipped queued command | resend after DONE");
    return;
  }
  if (!strcmp(cmd, "CLEARCLOSE")) {
    closedUs = 0;
    Monitor.println("CLOSE reference cleared | no motion");
    reportCenter();
    return;
  }
  if (!strcmp(cmd, "SETOPEN") || !strcmp(cmd, "CLEAROPEN")) {
    Monitor.println("OPEN is fixed at 2000 us | use SETCLOSE for closed position");
    return;
  }
  const bool closeCmd = !strcmp(cmd, "CLOSE");
  if ((closeCmd || sweep) && !closedUs) {
    Monitor.println("ERROR | CLOSE unset | verify position then use SETCLOSE");
    return;
  }
  if (closeCmd) {
    centerUs = closedUs;
  } else if (!strcmp(cmd, "OPEN")) {
    centerUs = OPEN_US;
  } else if (!sweep && strcmp(cmd, "CENTER")) {
    const bool next = !strcmp(cmd, "NEXT");
    int target = next ? centerUs + NEXT_US : parseTarget(cmd);
    if (target < 0) {
      Monitor.print("ERROR | unknown input: ");
      Monitor.println(cmd);
      Monitor.println("Use 1000..2000, SETCLOSE, CHECK, OPEN, CLOSE or CLEARCLOSE");
      return;
    }
    if (target < MIN_US || target > OPEN_US) {
      Monitor.println("ERROR | range 1000..2000 us | no motion");
      reportCenter();
      return;
    }
    if (closedUs && target < closedUs) {
      Monitor.println("ERROR | below closed_us | CLEARCLOSE before recalibrating");
      reportCenter();
      return;
    }
    centerUs = target;
  }
  moveOnce(sweep);
  // Keep early SET/CHECK and partial lines. Ignore stacked motion requests.
  queuedBytes = Monitor.available();
  Monitor.println("DONE | PWM off requested | verify shaft by sight");
  reportCenter();
}

void loop() {
  // Require a complete line. Never execute a timed-out numeric prefix.
  static char line[16];
  static size_t used = 0;
  static bool invalid = false;
  static bool queuedLine = false;
  if (Monitor.available() <= 0) {
    delay(30);
    return;
  }
  int c;
  while ((c = Monitor.read()) >= 0) {
    const bool queued = queuedBytes > 0;
    if (queued) --queuedBytes;
    if (c == '\r' || c == '\n') {
      while (used && line[used - 1] == ' ') --used;
      if (invalid) Monitor.println("ERROR | invalid line | no motion");
      else if (used > 0) {
        line[used] = '\0';
        handleCommand(line, queuedLine);
      }
      used = 0;
      invalid = false;
      queuedLine = false;
      continue;
    }
    if (queued) queuedLine = true;
    if (c == '\b' || c == 127) {
      if (used) --used;
      continue;
    }
    if (c == '\t') c = ' ';
    if (c == ' ' && used == 0) continue;
    if (c < 32 || c > 126 || used >= sizeof(line) - 1) {
      invalid = true;
    } else {
      if (c >= 'a' && c <= 'z') c -= 'a' - 'A';
      line[used++] = static_cast<char>(c);
    }
  }
}
