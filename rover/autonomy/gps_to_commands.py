"""Turn a list of GPS points into rover commands with GeNIE, running on MLX (Apple GPU).

Input:   POINTS = [(latitude, longitude), (latitude, longitude, "teleop"), ...]
Output:  commands such as {"linear": 0.3, "angular": 0.0, "seconds": 1.2}

GeNIE needs a new camera image for every decision, so commands are made one step at a time:
stand still -> read GPS, compass and camera -> GeNIE picks a clear path -> turn -> drive up to 0.4 m -> repeat

Set up once as in autonomy/genie_mlx/README.md, and set ROVER_API_KEY to the key of the SDK server. Then:
  .venv/bin/python autonomy/gps_to_commands.py --gps    measures GPS noise for a minute while parked, to choose ARRIVE_M
  .venv/bin/python autonomy/gps_to_commands.py          prints the first step only, the rover does not move
  .venv/bin/python autonomy/gps_to_commands.py --go     drives; keep a person next to the rover

A person (the follower) walks next to the rover and shares the driving with GeNIE:
  - Press Enter at any time to take over, then steer by phone.
  - Before a "teleop" point, such as the far side of a crosswalk, the rover stops and waits for you.
  - It also waits for you when GeNIE finds no path, or when GPS, compass or camera fail.
While you have control, type "go" to let GeNIE drive to the current point, or "next" if you already
steered past it. GeNIE stops to look every 0.4 m, so it is far too slow for a road with traffic.
Ctrl+C stops the rover and ends the program.
"""
import base64, http.client, json, math, os, select, sys, termios, time, urllib.error, urllib.request
from pathlib import Path

import cv2
import numpy as np

# ---- Fill these in ----
POINTS = []               # (latitude, longitude) in driving order. Add "teleop" to a point if you want to
                          # steer the way TO it. Put the point before a crosswalk well back from the
                          # road: the rover may stop up to ARRIVE_M past it, plus the GPS error
CAMERA_TILT_DEG = None    # how far the camera looks down, in degrees
TURN_DEG_S = None         # turning speed at angular = SPIN: time 5 full turns, then 1800 / seconds
DRIVE_M_S = None          # driving speed at linear = DRIVE: time a measured 5 m, then 5 / seconds
LEFT_SIGN = 1             # 1 if angular = +0.4 turns the rover left, -1 if it turns right. Test it!

# ---- Driving ----
DRIVE, SPIN = 0.5, 0.6    # command strength, 0 to 1. Measure the two speeds again after changing these.
                          # SPIN = 0.4 was too weak to turn the rover on carpet
STEP_M = 0.4              # longest drive before looking again
ARRIVE_M = 2.0            # a GPS point counts as reached within this distance. Check it with --gps
SETTLE_S = 1.0            # wait after stopping, so that the delayed video shows the rover standing still
SEARCH_DEG = (30, -60, 90, -120)   # turns to try when no path is clear: looks 30 deg to one side,
                                   # 30 to the other, then 60 and 60. After that a person must help

# ---- Camera check: a covered lens looks like safe ground to GeNIE ----
# A covered lens gave brightness 43 and detail 1.6, a lit room 118 and 8.3, a plain hallway 112 and 3.7.
# Check both again at night
MIN_BRIGHTNESS, MIN_DETAIL = 50, 2.5

# ---- Rover: Mini+ values from the SDK README ----
CAMERA_HEIGHT_M = 0.148
CAMERA_FOV_DEG = (126, 67)         # horizontal, vertical
BODY_HALF_M = 0.14                 # half the rover's width (0.095 m) plus a margin

SDK_URL = "http://127.0.0.1:8000"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "GENIE-SAMTP"))
from genie_path_planner import PlannerConfig, logits_to_traversability, plan_on_bev, project_score_to_bev
from genie_path_planner.path_sampling import sample_paths_polynomial

# ---- GeNIE: a map 2 m ahead and 1 m to each side, and a fixed set of candidate paths on it ----
GRID = 120
PLANNER = PlannerConfig(grid_size=GRID, footprint_px=18, unknown_cost=1.0, best_k=1, number_of_points_to_filter=101)
PATHS = sample_paths_polynomial(robot=(GRID - 1, GRID // 2), num_goals=30, num_mid_points_per_goal=20,
                                grid_size=GRID, random_seed=42)


def step_point(path, distance):
    """The point where a path is this far from its start."""
    return path[np.argmax(np.hypot(*(path - path[0]).T) >= distance)]


PATH_ANGLES = np.array([math.degrees(math.atan2(col - p[0][1], p[0][0] - row))       # + = right
                        for p in PATHS for row, col in [step_point(p, STEP_M * GRID / 2)]])


def body_cells():
    """For each path, the map cells the rover's body covers when it drives that path's next step."""
    ahead, side = np.meshgrid(np.arange(0.05, STEP_M + 0.2, 0.04), np.linspace(-BODY_HALF_M, BODY_HALF_M, 8))
    turn_by = np.radians(PATH_ANGLES)[:, None]
    x = ahead.ravel() * np.sin(turn_by) + side.ravel() * np.cos(turn_by)
    y = ahead.ravel() * np.cos(turn_by) - side.ravel() * np.sin(turn_by)
    # Row and column on the 40 x 40 map. On a bend, a corner of the body starts just behind the camera,
    # where the rover already stands, so it uses the nearest row.
    return np.minimum(39, 39 - np.floor(y / 0.05).astype(int)), 20 + np.floor(x / 0.05).astype(int)


BODY_ROWS, BODY_COLS = body_cells()


def body_fits(bev):
    """For each path, whether the whole body stays on safe ground.

    GeNIE averages the ground under a path, so it drives through thin things such as a chair leg.
    """
    return (bev[BODY_ROWS, BODY_COLS] >= 0.5).all(axis=1)


def load_model():
    """Returns a function: RGB image -> how safe each pixel is to drive on (0 to 1)."""
    from genie_mlx.model import Genie
    genie = Genie(HERE / "genie_mlx/tiny.safetensors")

    def safe_ground(image):
        # The MLX model only takes 720p or 1080p; the rover sends 1024x576, which has the same shape.
        logits, _ = genie.predict(cv2.resize(image, (1280, 720)))
        if not np.isfinite(logits).all():
            raise RuntimeError("GeNIE returned invalid numbers")
        return logits_to_traversability(logits)

    safe_ground(np.zeros((576, 1024, 3), np.uint8))  # the first run is slow, so do it before driving
    return safe_ground


def distance_and_angle(lat, lon, heading, point):
    """Metres to a GPS point, and degrees to turn towards it (+ = right)."""
    north = (point[0] - lat) * 111320
    east = (point[1] - lon) * 111320 * math.cos(math.radians(lat))
    angle = math.degrees(math.atan2(east, north)) - heading
    return math.hypot(north, east), (angle + 180) % 360 - 180


def ground_map(score):
    """Camera view of safe ground (0 to 1) -> map seen from above."""
    # The lens is a wide fisheye, so first resample it to the straight, level view GeNIE expects.
    h, w = score.shape
    lens = np.array([[w / math.radians(CAMERA_FOV_DEG[0]), 0, w / 2],
                     [0, h / math.radians(CAMERA_FOV_DEG[1]), h / 2], [0, 0, 1]])
    view = np.array([[600.0, 0, 1000], [0, 600, 0], [0, 0, 1]])
    c, s = math.cos(math.radians(CAMERA_TILT_DEG)), math.sin(math.radians(CAMERA_TILT_DEG))
    tilt = np.array([[1, 0, 0], [0, c, s], [0, -s, c]])
    maps = cv2.fisheye.initUndistortRectifyMap(lens, np.zeros(4), tilt, view, (2000, 600), cv2.CV_32FC1)
    level = cv2.remap(score.astype(np.float32), *maps, cv2.INTER_LINEAR,
                      borderMode=cv2.BORDER_CONSTANT, borderValue=float("nan"))
    pose = np.array([[0, 0, 1, 0], [-1, 0, 0, 0], [0, -1, 0, CAMERA_HEIGHT_M], [0, 0, 0, 1.0]])
    bev, _, _ = project_score_to_bev(level, view, pose, 0.0, 0.05, 2.0, 1.0, 0.0)
    # Unseen ground (-1) counts as blocked. The ground just under the bumper is never visible,
    # so it copies the nearest ground seen in the same column.
    for column in bev.T:
        seen = np.flatnonzero(column[-8:] >= 0)
        if len(seen):
            nearest = len(column) - 8 + seen[-1]
            column[nearest + 1:] = column[nearest]
    return bev


def genie_path(safe_ground, image, angle):
    """GeNIE's best clear path towards the goal, as (x right, y forward) in metres, or None."""
    bev = ground_map(safe_ground(image))
    fits = body_fits(bev)
    x, y = 10 * math.sin(math.radians(angle)), 10 * math.cos(math.radians(angle))
    # GeNIE mostly ranks paths by ground, so offer it the paths that head for the goal first.
    for limit in (15, 45, 90):
        group = [p for p, a, ok in zip(PATHS, PATH_ANGLES, fits) if ok and abs(a - angle) <= limit]
        path = plan_on_bev(bev, None, x, y, 0.05, PLANNER, group).final_path_xy_m if group else []
        if len(path):
            return path
    return None


def turn(angle):
    return {"linear": 0.0, "angular": -math.copysign(SPIN, angle) * LEFT_SIGN,
            "seconds": round(abs(angle) / TURN_DEG_S, 2)}


def forward(metres):
    return {"linear": DRIVE, "angular": 0.0, "seconds": round(metres / DRIVE_M_S, 2)}


def gps_to_commands(point, look, safe_ground):
    """The main function. Yields one list of commands per step until the point is reached.

    Yields None when it needs the follower to take over.
    """
    near = 0             # looks in a row that were close enough
    tries = 0            # search turns made since the way to the goal was last clear
    searching = False    # looking around, so do not turn back to the goal yet
    while True:
        try:
            lat, lon, heading, image = look()
        except (RuntimeError, OSError, http.client.HTTPException) as error:
            print(f"The rover cannot see where it is: {error}")
            near, tries, searching = 0, 0, False
            yield None
            continue
        distance, angle = distance_and_angle(lat, lon, heading, point)
        print(f"  {distance:.1f} m away, {angle:+.0f} deg")
        near = near + 1 if distance < ARRIVE_M else 0
        if near == 2:                            # twice, so that one GPS jump does not count
            return
        if near:
            yield []
            continue
        if abs(angle) > 45 and not searching:    # goal is not in view: face it first
            yield [turn(angle)]
            continue
        path = genie_path(safe_ground, image, max(-45, min(45, angle)))
        if path is None:
            if tries == len(SEARCH_DEG):
                print("GeNIE found no clear path in any direction")
                tries, searching = 0, False
                yield None
                continue
            print(f"GeNIE found no clear path, search turn {tries + 1}/{len(SEARCH_DEG)}")
            yield [turn(SEARCH_DEG[tries])]
            tries, searching = tries + 1, True
            continue
        if not searching:
            tries = 0
        searching = False
        x, y = step_point(path, STEP_M)
        bend = math.degrees(math.atan2(x, y))
        yield ([turn(bend)] if abs(bend) > 5 else []) + [forward(min(STEP_M, math.hypot(x, y)))]


def drive_to(point, rover, safe_ground):
    """Drive to one point, sharing control with the follower."""
    if is_teleop(point):
        rover.stop()
        if follower_decides() == "next":
            return
    for commands in gps_to_commands(point, rover.look, safe_ground):
        for command in commands or []:
            print("  ", command)
        if commands is None or enter_pressed():
            rover.stop()
            if follower_decides() == "next":
                return
            continue
        for command in commands:
            if not rover.run(command):
                if follower_decides() == "next":
                    return
                break                            # the rover may have moved, so look again


class Rover:
    def __init__(self, key):
        self.headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # local server: no proxy
        self.frame = None

    def call(self, path, body=None, timeout=5):
        data = None if body is None else json.dumps(body).encode()
        with self.http.open(urllib.request.Request(SDK_URL + path, data, self.headers), timeout=timeout) as reply:
            return json.load(reply)

    def position(self):
        """Wait for a new sensor report. Returns latitude, longitude, heading."""
        old, deadline = self.call("/data").get("timestamp"), time.monotonic() + 10
        while time.monotonic() < deadline:
            time.sleep(0.2)
            data = self.call("/data")
            if data.get("timestamp") == old:
                continue
            try:
                lat, lon, heading = (float(data[k]) for k in ("latitude", "longitude", "orientation"))
            except (KeyError, TypeError, ValueError):
                raise RuntimeError("The sensor report has no GPS or compass") from None
            if not (abs(lat) <= 90 and abs(lon) <= 180 and 0 <= heading <= 360) or (lat == 0 and lon == 0):
                raise RuntimeError(f"No valid GPS or compass: {lat}, {lon}, {heading}")
            return lat, lon, heading
        raise RuntimeError("No new sensor report for 10 seconds")

    def look(self):
        """A new sensor report and a new image, both taken while standing still."""
        time.sleep(SETTLE_S)
        lat, lon, heading = self.position()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                frame = self.call("/v2/front")["front_frame"]
            except urllib.error.HTTPError as error:
                if error.code not in (404, 503):     # these two mean: no picture ready yet
                    raise
                frame = self.frame
            if frame == self.frame:                  # no picture, or the video is frozen
                time.sleep(0.2)
                continue
            self.frame = frame
            image = cv2.imdecode(np.frombuffer(base64.b64decode(frame), np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                raise RuntimeError("The camera image cannot be read")
            grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            detail = cv2.Laplacian(cv2.GaussianBlur(grey, (9, 9), 0), cv2.CV_64F).var()
            if grey.mean() < MIN_BRIGHTNESS or detail < MIN_DETAIL:
                raise RuntimeError("The camera is covered or it is too dark")
            return lat, lon, heading, cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        raise RuntimeError("No new camera image for 10 seconds")

    def send(self, linear, angular):
        self.call("/control", {"command": {"linear": linear, "angular": angular, "lamp": 0}}, timeout=1)

    def run(self, command):
        """Carry out one command, then stop. Returns False if the person pressed Enter.

        No compass steering here: indoors the compass swung 24 degrees on a straight drive.
        """
        end, pressed = time.monotonic() + command["seconds"], enter_pressed()
        try:
            while not pressed and time.monotonic() < end:
                self.send(command["linear"], command["angular"])
                time.sleep(max(0, min(0.1, end - time.monotonic())))
                pressed = enter_pressed()
        finally:
            self.stop()
        return not pressed

    def stop(self):
        """Send stop three times, because one message can get lost."""
        errors = []
        for _ in range(3):
            try:
                self.send(0, 0)
            except (OSError, http.client.HTTPException) as error:
                errors.append(error)
            time.sleep(0.1)
        if len(errors) == 3:
            raise RuntimeError(f"STOP FAILED, take over by hand: {errors[-1]}")


def enter_pressed():
    return bool(select.select([sys.stdin], [], [], 0)[0])


def is_teleop(point):
    return len(point) == 3


def follower_decides():
    """The follower has control and nothing is sent. Returns "go" or "next"."""
    termios.tcflush(sys.stdin, termios.TCIFLUSH)     # forget earlier key presses
    print("YOUR CONTROL. Steer by phone, then let go of the phone controls and type:\n"
          "  go    GeNIE drives to this point\n"
          "  next  you already passed this point, continue with the one after it")
    while (answer := input("> ").strip().lower()) not in ("go", "next"):
        pass
    return answer


def gps_check(rover, seconds=60):
    """Show how far the GPS position wanders while the rover is parked."""
    print(f"Keep the rover parked for {seconds} seconds")
    spots, end = [], time.monotonic() + seconds
    while time.monotonic() < end:
        spots.append(rover.position()[:2])
    middle = np.median(spots, axis=0)
    away = [distance_and_angle(*middle, 0, spot)[0] for spot in spots]
    print(f"{len(spots)} reports. Distance from the middle: usually under {np.percentile(away, 95):.1f} m, "
          f"at most {max(away):.1f} m")
    print(f"ARRIVE_M is {ARRIVE_M} and should be clearly larger. "
          "GPS can also be off by a fixed amount, which this check cannot see.")


def main():
    args, key = sys.argv[1:], os.environ.get("ROVER_API_KEY")
    if args not in ([], ["--go"], ["--gps"]):
        sys.exit("Use no option, --go or --gps")
    if not key:
        sys.exit("Set ROVER_API_KEY to the key of the SDK server.")
    rover, go = Rover(key), args == ["--go"]
    if args == ["--gps"]:
        return gps_check(rover)
    if not POINTS or CAMERA_TILT_DEG is None or not TURN_DEG_S or not DRIVE_M_S:
        sys.exit("Fill in POINTS, CAMERA_TILT_DEG, TURN_DEG_S and DRIVE_M_S in this file.")
    if any(len(point) != 2 and tuple(point[2:]) != ("teleop",) for point in POINTS):
        sys.exit('Write each point as (latitude, longitude) or (latitude, longitude, "teleop").')
    if go and not sys.stdin.isatty():
        sys.exit("Run --go in a terminal, so that the follower can take over.")
    safe_ground = load_model()
    if not go:
        for command in next(gps_to_commands(POINTS[0], rover.look, safe_ground), None) or []:
            print("  ", command)
        return
    print("Press Enter to take over, Ctrl+C to end")
    try:
        for number, point in enumerate(POINTS, 1):
            print(f"Point {number}/{len(POINTS)}{' (teleop)' if is_teleop(point) else ''}")
            drive_to(point, rover, safe_ground)
        print("All points reached")
    finally:
        rover.stop()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Ended")
    except (RuntimeError, OSError, http.client.HTTPException) as error:
        sys.exit(f"ENDED: {error}")              # short, so that STOP FAILED is easy to see
