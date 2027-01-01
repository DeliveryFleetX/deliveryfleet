// Drives the rover with an Xbox controller, over USB or Bluetooth. Start ./connect first.
//
// Once:   brew install sdl3
// Build:  clang++ -std=c++17 gamepad.cpp -I/opt/homebrew/include -L/opt/homebrew/lib -lSDL3 -lcurl -o gamepad
// Run:    ./gamepad        (from this folder)
//
// Hold RT and move the left stick to drive. Let go of RT to stop. A switches the lamp.
// There is no obstacle check: the person holding the controller must watch the rover.

#include <SDL3/SDL.h>

#include <cmath>
#include <csignal>
#include <cstdio>
#include <iostream>
#include <string>

#include "rover.h"

const float MAX_DRIVE = 0.5, MAX_TURN = 0.6;  // command strength at full stick, 0 to 1
const float DEAD_ZONE = 0.15;                 // a stick at rest is never exactly 0
const float TRIGGER_HELD = 0.3;               // RT counts as held from here, 0 to 1
const int SEND_EVERY_MS = 100;
const long SEND_TIMEOUT_MS = 1000;

volatile std::sig_atomic_t quit = 0;

struct Command {
    float linear = 0, angular = 0;  // + is forward and left
    bool moving() const { return linear != 0 || angular != 0; }
};

float stick(float value, float strongest) {
    float size = std::fabs(value);
    if (size < DEAD_ZONE) return 0;
    return std::copysign(strongest * (size - DEAD_ZONE) / (1 - DEAD_ZONE), value);
}

// -1 to 1. SDL counts right and down as positive.
float axis(SDL_Gamepad* pad, SDL_GamepadAxis which) {
    return std::max(-1.0f, SDL_GetGamepadAxis(pad, which) / 32767.0f);
}

Command read_command(SDL_Gamepad* pad) {
    if (!pad || axis(pad, SDL_GAMEPAD_AXIS_RIGHT_TRIGGER) < TRIGGER_HELD) return {};
    return {stick(-axis(pad, SDL_GAMEPAD_AXIS_LEFTY), MAX_DRIVE), stick(-axis(pad, SDL_GAMEPAD_AXIS_LEFTX), MAX_TURN)};
}

// Keeps the open controller while it is connected, otherwise opens the first one found.
SDL_Gamepad* find_pad(SDL_Gamepad* pad) {
    if (pad && SDL_GamepadConnected(pad)) return pad;
    if (pad) SDL_CloseGamepad(pad);
    pad = nullptr;
    int count = 0;
    SDL_JoystickID* ids = SDL_GetGamepads(&count);
    for (int i = 0; i < count && !pad; ++i) pad = SDL_OpenGamepad(ids[i]);
    SDL_free(ids);
    return pad;
}

bool send(const std::string& key, Command command, bool lamp) {
    char json[120];
    std::snprintf(json, sizeof json, "{\"command\":{\"linear\":%.2f,\"angular\":%.2f,\"lamp\":%d}}",
                  command.linear, command.angular, lamp);
    Reply reply = request("/control", key, json, SEND_TIMEOUT_MS);
    if (reply.status == 200) return true;
    std::cerr << "Command not accepted: "
              << (reply.status ? reply.body : "no answer from the server. Is ./connect running?") << std::endl;
    return false;
}

int main() {
    const std::string key = read_key();
    if (key.empty()) {
        std::cerr << "No ROVER_API_KEY in " << SERVER_DIR << "/.env. Run this from the rover folder.\n";
        return 1;
    }
    SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS, "1");  // keep reading while the dashboard is in front
    SDL_SetHint(SDL_HINT_NO_SIGNAL_HANDLERS, "1");                // Ctrl+C must send a stop first, see below
    if (!SDL_Init(SDL_INIT_GAMEPAD)) {
        std::cerr << "Cannot read controllers: " << SDL_GetError() << std::endl;
        return 1;
    }
    std::signal(SIGINT, [](int) { quit = 1; });
    std::signal(SIGTERM, [](int) { quit = 1; });

    std::cout << "Waiting for the controller. Ctrl+C to end" << std::endl;
    SDL_Gamepad* pad = nullptr;
    bool had_pad = false, lamp = false, lamp_was_pressed = false;
    int stops_left = 0;  // a stop is sent three times, because one message can get lost
    int failed_stops = 0, result = 0;
    while (true) {
        SDL_Delay(SEND_EVERY_MS);
        SDL_PumpEvents();  // reads the controller
        SDL_FlushEvents(SDL_EVENT_FIRST, SDL_EVENT_LAST);  // only the current state is used
        pad = find_pad(pad);
        if (!quit && had_pad != (pad != nullptr)) {
            had_pad = pad != nullptr;
            std::cout << (had_pad ? "Controller ready. Hold RT and move the left stick" : "Controller lost, stopping")
                      << std::endl;
        }

        bool lamp_pressed = !quit && pad && SDL_GetGamepadButton(pad, SDL_GAMEPAD_BUTTON_SOUTH);
        bool lamp_changed = lamp_pressed && !lamp_was_pressed;
        lamp_was_pressed = lamp_pressed;
        if (lamp_changed) lamp = !lamp;

        Command command = quit ? Command{} : read_command(pad);
        if (command.moving()) {
            stops_left = 3;
            send(key, command, lamp);
        } else if (stops_left > 0) {
            if (send(key, {}, lamp)) --stops_left;  // keep trying until the server accepts it
            else if (quit && ++failed_stops == 5) {
                std::cerr << "STOP FAILED, take over by hand" << std::endl;
                result = 1;
                break;
            }
        } else if (quit) {
            break;
        } else if (lamp_changed) {
            send(key, {}, lamp);
        }
        // Otherwise send nothing, so that the dashboard or GeNIE can drive.
    }
    SDL_Quit();
    return result;
}
