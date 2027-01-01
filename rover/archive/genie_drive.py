"""
GeNIE 주행 프로그램 (수동 모드 / 자동 모드)
SDK에서 사진과 GPS를 받아 GeNIE를 돌리고, 결과를 웹 페이지(http://127.0.0.1:8001)로 보여 준다.
노트북에서는 VS Code 포트 전달로 이 페이지를 연다.

웹 페이지에서 누르는 키
  m     : 수동 모드. 프로그램은 명령을 보내지 않음. 대시보드(8000)로 조종
  a     : 자동 모드. GeNIE 경로를 따라 프로그램이 로버를 움직임
  Space : 정지 (수동 모드로 바뀜)
  s / q : 녹화 시작 / 녹화 끝
프로그램 끝내기: 터미널에서 Ctrl+C

rover 폴더에서 rover 환경(.venv)을 켠 뒤 실행한다.
"""

import base64
import math
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import matplotlib
import matplotlib.cm
import numpy as np
import requests

# GeNIE 코드는 matplotlib 3.9부터 없어진 cm.get_cmap 함수를 쓴다.
# 같은 일을 하는 새 함수를 그 이름에 연결해 두어서, GeNIE 코드를 고치지 않고 실행되게 한다.
if not hasattr(matplotlib.cm, "get_cmap"):
    matplotlib.cm.get_cmap = matplotlib.colormaps.get_cmap

from genie_path_planner.io_utils import load_config
from genie_path_planner.pipeline import load_samtp_model, planner_config_from_dict
from genie_path_planner.planner import plan_on_bev
from genie_path_planner.projection import project_score_to_bev, traversability_vis

SERVER = "http://127.0.0.1:8000"
VIEW_PORT = 8001        # 결과 화면 웹 페이지 포트
GENIE_DIR = Path(__file__).resolve().parent.parent / "GENIE-SAMTP"   # rover/GENIE-SAMTP 서브모듈
CONFIG_PATH = GENIE_DIR / "configs" / "stretch_path_planner.yaml"   # 기본 설정을 빌려 씀
OUTPUT_DIR = Path("genie_drive_output")

# 웨이포인트 (위도, 경도). 순서대로 지나간다
WAYPOINTS = [
    (37.542290, 126.841316), #(37.542277, 126.841268),
    (37.542225, 126.841324), #(37.542213, 126.841280),
    (37.542210, 126.841309), #(37.541997, 126.841591),
]
ARRIVE_RADIUS = 1.0     # 이 거리(m) 안에 들어오면 그 웨이포인트에 "도착"으로 봄
GOAL_MAX = 4.0          # GeNIE에 줄 목표의 최대 거리(m). BEV 범위에 맞춤
VIDEO_FPS = 2           # 녹화 영상의 초당 장수 (실제 처리 속도와 비슷하게)

# 자동 모드 주행 값
LINEAR_SPEED = 0.5      # 앞으로 가는 속도 (0~1)
MAX_ANGULAR = 0.5       # 회전 명령의 최댓값 (0~1)
TURN_GAIN = 1.0         # 경로 방향 각도(라디안)에 곱해서 회전 명령을 만드는 값
TURN_IN_PLACE_DEG = 30  # 경로 방향이 이 각도보다 많이 틀어져 있으면 멈춰서 회전만 함
LOOKAHEAD_M = 1.0       # 경로에서 이 거리만큼 앞의 점을 향해 감
TURN_SIGN = -1          # SDK는 왼쪽 회전이 +로 추정됨(대시보드 코드 기준). 반대로 돌면 1로 바꿀 것
VIEW_TIMEOUT_S = 2.0    # 웹 페이지가 이 시간(초) 동안 화면을 안 가져가면 자동 모드를 멈춤

# 복구 동작: 경로가 없으면 제자리에서 왼쪽으로 조금 회전하고, 멈춘 뒤 다시 확인함
SEARCH_TURN_S = 4       # 한 번에 회전하는 시간(초)
SEARCH_WAIT_S = 1.0     # 회전 후 새 사진이 PC에 도착할 때까지 기다리는 시간(초)
SEARCH_MAX_STEPS = 12   # 이만큼 회전해도 경로가 없으면 멈추고 수동 모드로 바꿈. 실제 회전량을 보고 조정할 것

# 카메라 값
FOCAL_PX_1024 = 518.0   # 가로 1024 사진 기준 초점 거리(픽셀) = 2.72mm / 0.0028mm * 1024 / 1920
CAMERA_HEIGHT_M = 0.15  # 바닥에서 카메라 렌즈까지 높이(m). 자로 재서 바꿀 것
CAMERA_PITCH_DEG = 0.0  # 카메라가 아래로 기울어진 각도(도). 지면과 수평이면 0

# BEV 지도 범위 (GeNIE 기본값과 같음)
BEV_RESOLUTION_M = 0.03
BEV_FORWARD_M = 4.0
BEV_SIDE_M = 2.0

# 로봇 바로 앞의 "카메라에 안 찍히는 띠" 중, 지나갈 수 있다고 볼 폭(좌우 각각, m)
NEAR_ZONE_HALF_WIDTH_M = 0.3

# 웹 페이지와 주행 반복문이 함께 쓰는 값
shared = {
    "jpg": b"",          # 가장 최근 결과 그림 (JPEG)
    "mode": "manual",    # "manual" 또는 "auto"
    "key": "",           # 녹화 키 (주행 반복문에서 처리)
    "seen": 0.0,         # 웹 페이지가 마지막으로 화면을 가져간 시각
}

PAGE = """<html><body style="margin:0; background:#222; color:#fff; font-family:sans-serif">
<p>m: manual | a: auto | Space: STOP | s: record start | q: record stop</p>
<img id="view" style="width:100%">
<script>
// 사진 한 장이 다 도착하면 다음 사진을 요청함 (도착 전에 새로 요청하면 계속 취소되어 화면이 멈춤)
const view = document.getElementById("view");
function next() { view.src = "/frame.jpg?" + Date.now(); }
view.onload = () => setTimeout(next, 100);
view.onerror = () => setTimeout(next, 500);   // 실패하면 0.5초 뒤 다시 시도
next();
document.onkeydown = (e) => {
  fetch("/key?k=" + e.code);
  if (e.code === "Space") e.preventDefault();   // Space로 페이지가 스크롤되지 않게
};
</script></body></html>"""


def get_front():
    data = requests.get(SERVER + "/v2/front", timeout=3).json()
    buffer = np.frombuffer(base64.b64decode(data["front_frame"]), dtype=np.uint8)
    return cv2.imdecode(buffer, cv2.IMREAD_COLOR)


def get_data():
    return requests.get(SERVER + "/data", timeout=3).json()


def send_command(linear, angular):
    command = {"command": {"linear": linear, "angular": angular}}
    try:
        requests.post(SERVER + "/control", json=command, timeout=3)
    except requests.RequestException:
        print("명령 전송 실패")


class ViewHandler(BaseHTTPRequestHandler):
    # 웹 페이지 요청 처리: "/" 페이지, "/frame.jpg" 결과 그림, "/key?k=..." 키 입력
    def do_GET(self):
        if self.path.startswith("/frame.jpg"):
            shared["seen"] = time.time()
            self.reply(shared["jpg"], "image/jpeg")
        elif self.path.startswith("/key?k="):
            key = self.path.split("=")[1]
            if key == "KeyA":
                shared["mode"] = "auto"
            elif key in ("KeyM", "Space"):
                shared["mode"] = "manual"
                send_command(0.0, 0.0)      # 정지는 반복문을 기다리지 않고 바로 보냄
            elif key in ("KeyS", "KeyQ"):
                shared["key"] = key
            self.reply(b"ok", "text/plain")
        else:
            self.reply(PAGE.encode(), "text/html; charset=utf-8")

    def reply(self, body, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass    # 요청마다 터미널에 기록이 찍히지 않게 함


def valid_position(lat, lon):
    # 위도 -90~90, 경도 -180~180 범위를 벗어나면(예: 1000) GPS를 못 잡은 것으로 봄
    if lat is None or lon is None or abs(lat) > 90 or abs(lon) > 180:
        return None, None
    return lat, lon


def distance_and_bearing(lat1, lon1, lat2, lon2):
    # 짧은 거리에서는 평면으로 계산해도 충분히 정확함
    north = (lat2 - lat1) * 111000
    east = (lon2 - lon1) * 111000 * math.cos(math.radians(lat1))
    distance = math.hypot(north, east)
    bearing = math.degrees(math.atan2(east, north)) % 360   # 0 = 북쪽, 시계 방향
    return distance, bearing


def to_goal(distance, bearing, heading):
    # 웨이포인트를 로버 기준 목표(오른쪽 m, 앞쪽 m)로 바꿈
    angle = math.radians(bearing - heading)   # 오른쪽이 양수
    distance = min(distance, GOAL_MAX)
    goal_x = distance * math.sin(angle)
    goal_y = distance * math.cos(angle)
    if goal_y < 0.5:
        goal_y = 0.5    # GeNIE는 뒤쪽 목표를 다루지 못하므로, 뒤에 있으면 앞쪽 가까이로 바꿈
    return goal_x, goal_y


def follow_path(path_xy):
    # 경로에서 LOOKAHEAD_M 이상 떨어진 첫 점을 향하는 명령을 만듦
    x, y = path_xy[-1]
    for px, py in path_xy:
        if math.hypot(px, py) >= LOOKAHEAD_M:
            x, y = px, py
            break
    angle = math.atan2(x, y)    # 그 점의 방향. 오른쪽이 양수(라디안)
    angular = max(-MAX_ANGULAR, min(MAX_ANGULAR, TURN_GAIN * angle)) * TURN_SIGN
    linear = LINEAR_SPEED
    if abs(angle) > math.radians(TURN_IN_PLACE_DEG):
        linear = 0.0
    return linear, angular


def draw_info(image, lines, near, recording):
    # 결과 그림 위에 정보 글자를 그림 (OpenCV는 한글을 못 그려서 영어로 씀)
    y = 30
    for text in lines:
        cv2.putText(image, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 5)
        cv2.putText(image, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        y += 30
    if near:
        cv2.putText(image, near, (10, y + 20), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 0, 0), 8)
        cv2.putText(image, near, (10, y + 20), cv2.FONT_HERSHEY_SIMPLEX, 1.4, (0, 255, 0), 3)
    if recording:
        x = image.shape[1] - 120
        cv2.circle(image, (x, 30), 12, (0, 0, 255), -1)
        cv2.putText(image, "REC", (x + 20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)


def make_camera_pose():
    # T_world_camera: 세계 좌표(x 앞, y 왼쪽, z 위)에서 본 카메라의 방향과 위치
    # 카메라 좌표는 x 오른쪽, y 아래, z 카메라가 보는 방향
    s = math.sin(math.radians(CAMERA_PITCH_DEG))
    c = math.cos(math.radians(CAMERA_PITCH_DEG))
    return np.array([
        [0.0, -s, c, 0.0],
        [-1.0, 0.0, 0.0, 0.0],
        [0.0, -c, -s, CAMERA_HEIGHT_M],
        [0.0, 0.0, 0.0, 1.0],
    ])


def blind_distance(camera_k, height):
    # 카메라가 볼 수 있는 가장 가까운 바닥까지의 거리(m)
    half_vfov = math.atan((height / 2) / camera_k[1][1])
    lowest_angle = math.radians(CAMERA_PITCH_DEG) + half_vfov
    if lowest_angle >= math.radians(89):
        return 0.0
    return CAMERA_HEIGHT_M / math.tan(lowest_angle)


def to_traversability(logits):
    # SAM-TP 출력(logits)을 0~1 점수로 바꿈. 1에 가까울수록 지나가기 쉬움
    x = np.clip(logits, -40.0, 40.0)
    return (1.0 / (1.0 + np.exp(-x))).astype(np.float32)


def view_half_width(forward_m, hfov_deg):
    # 앞으로 forward_m 떨어진 바닥에서, 카메라 화각 안에 들어오는 좌우 폭의 절반(m)
    p = math.radians(CAMERA_PITCH_DEG)
    depth = forward_m * math.cos(p) + CAMERA_HEIGHT_M * math.sin(p)
    return math.tan(math.radians(hfov_deg) / 2) * depth


def fill_unknown(bev, near_zone_m, hfov_deg):
    # 카메라에 안 보인 칸(-1) 처리
    #   로봇 바로 앞의 안 찍히는 띠: 지나갈 수 있음(1.0)
    #   카메라 화각 바깥(좌우): 지나갈 수 없음(0.0)
    #   화각 안인데 점이 안 찍힌 작은 빈칸: 그대로 둠
    filled = bev.copy()
    rows, cols = bev.shape
    for r in range(rows):
        forward_m = (rows - 1 - r) * BEV_RESOLUTION_M
        for c in range(cols):
            if filled[r, c] >= 0:
                continue
            side_m = abs(c - cols // 2) * BEV_RESOLUTION_M
            if forward_m < near_zone_m and side_m < NEAR_ZONE_HALF_WIDTH_M:
                filled[r, c] = 1.0
            elif side_m > view_half_width(forward_m, hfov_deg):
                filled[r, c] = 0.0
    return filled


def path_to_pixels(path_xy, camera_k, camera_pose):
    # 바닥 위 경로 좌표(오른쪽 m, 앞쪽 m)를 사진 위의 픽셀 위치로 바꿈
    rotation = camera_pose[:3, :3]
    position = camera_pose[:3, 3]
    pixels = []
    for x_right, y_forward in path_xy:
        ground = np.array([y_forward, -x_right, 0.0])
        cam = rotation.T @ (ground - position)
        if cam[2] <= 0.01:
            continue
        u = camera_k[0][0] * cam[0] / cam[2] + camera_k[0][2]
        v = camera_k[1][1] * cam[1] / cam[2] + camera_k[1][2]
        pixels.append((int(round(u)), int(round(v))))
    return pixels


def make_result_image(frame_bgr, heatmap_rgb, bev, plan_rgb, path_xy, camera_k, camera_pose):
    # 왼쪽: 사진 + SAM-TP 결과 + 경로, 가운데: BEV 지도, 오른쪽: 경로 계획 결과
    heatmap_bgr = cv2.cvtColor(heatmap_rgb, cv2.COLOR_RGB2BGR)
    overlay = cv2.addWeighted(frame_bgr, 0.5, heatmap_bgr, 0.5, 0)
    h = overlay.shape[0]

    pixels = path_to_pixels(path_xy, camera_k, camera_pose)
    if len(pixels) >= 2:
        points = np.array(pixels, dtype=np.int32)
        cv2.polylines(overlay, [points], False, (0, 0, 0), 9)
        cv2.polylines(overlay, [points], False, (255, 255, 255), 5)
        cv2.circle(overlay, pixels[-1], 10, (255, 255, 0), -1)

    panels = [overlay]
    for img_rgb in (traversability_vis(bev, draw_robot_marker=True), plan_rgb):
        img = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)
        img = cv2.resize(img, (int(img.shape[1] * h / img.shape[0]), h), interpolation=cv2.INTER_NEAREST)
        panels.append(img)
    return cv2.hconcat(panels)


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    # 사진 크기에 맞춰 K 행렬을 만듦 (사진 가운데를 광학 중심으로 가정)
    first = get_front()
    height, width = first.shape[:2]
    f = FOCAL_PX_1024 * width / 1024
    camera_k = np.array([[f, 0.0, width / 2], [0.0, f, height / 2], [0.0, 0.0, 1.0]])
    hfov_deg = 2 * math.degrees(math.atan(width / 2 / f))
    camera_pose = make_camera_pose()
    near_zone_m = blind_distance(camera_k, height) + 0.1

    config, config_dir = load_config(CONFIG_PATH)
    planner_cfg = planner_config_from_dict(config)
    model = load_samtp_model(config, config_dir)

    # 결과 화면 웹 페이지를 별도 스레드에서 실행
    server = ThreadingHTTPServer(("127.0.0.1", VIEW_PORT), ViewHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"결과 화면: http://127.0.0.1:{VIEW_PORT}  (끝내기: Ctrl+C)")

    path_bank = None
    target = 0          # 다음에 갈 웨이포인트 번호 (len(WAYPOINTS)이면 모두 도착)
    search_steps = 0    # 경로를 찾으려고 회전한 횟수
    writer = None       # 녹화 중이면 영상 저장 객체, 아니면 None
    index = 0
    try:
        while True:
            t0 = time.perf_counter()
            try:
                frame = get_front()
                data = get_data()
            except requests.RequestException:
                print("SDK 응답 없음. 다시 시도")
                continue
            lat, lon = valid_position(data.get("latitude"), data.get("longitude"))
            heading = data.get("orientation", 0.0)

            # 웨이포인트 거리 계산과 GeNIE 목표 정하기
            info = ["", ""]     # 첫 두 줄(모드, GPS)은 아래에서 채움
            near = ""
            goal_x, goal_y = 0.0, GOAL_MAX   # GPS가 없으면 정면을 목표로 함
            if lat is None:
                info[1] = "GPS: no fix"
            else:
                info[1] = f"GPS {lat:.6f}, {lon:.6f}  heading {heading:.0f}"
                for i, (wlat, wlon) in enumerate(WAYPOINTS):
                    d, _ = distance_and_bearing(lat, lon, wlat, wlon)
                    if d < ARRIVE_RADIUS:
                        near = f"NEAR WP {i + 1} ({d:.1f} m)"
                        if i == target:
                            target += 1      # 지금 목표에 도착했으면 다음 웨이포인트로
                if target < len(WAYPOINTS):
                    dist, bearing = distance_and_bearing(lat, lon, *WAYPOINTS[target])
                    goal_x, goal_y = to_goal(dist, bearing, heading)
                    turn = (bearing - heading + 180) % 360 - 180
                    info.append(f"Target WP {target + 1}/{len(WAYPOINTS)}: {dist:.1f} m, "
                                f"bearing {bearing:.0f} (turn {turn:+.0f} deg)")
                else:
                    info.append("All waypoints reached")

            # GeNIE
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            out = model.run_sam2_inference(rgb)
            score = to_traversability(out["logits"])
            bev, _, _ = project_score_to_bev(
                score_map=score,
                camera_k=camera_k,
                camera_pose=camera_pose,
                ground_z=0.0,
                bev_resolution_m_per_px=BEV_RESOLUTION_M,
                bev_forward_range_m=BEV_FORWARD_M,
                bev_side_range_m=BEV_SIDE_M,
                max_ray_distance_m=6.0,
            )
            planned = plan_on_bev(
                bev_traversability=fill_unknown(bev, near_zone_m, hfov_deg),
                observed_mask=None,
                goal_x_m=goal_x,
                goal_y_m=goal_y,
                bev_resolution_m=BEV_RESOLUTION_M,
                config=planner_cfg,
                candidate_path_bank=path_bank,
            )
            if path_bank is None:
                path_bank = planned.candidate_paths
            status = planned.metadata.get("status", "")
            if status == "ok":
                search_steps = 0
            total = time.perf_counter() - t0
            info.append(f"GeNIE goal ({goal_x:+.1f}, {goal_y:.1f}) m: {status}  {total:.2f}s")

            # 자동 모드: 멈춰야 하는 경우가 아니면 경로를 따라가는 명령을 보냄
            linear, angular = 0.0, 0.0
            note = ""
            if shared["mode"] == "auto":
                if time.time() - shared["seen"] > VIEW_TIMEOUT_S:
                    note = "stopped: view page lost"
                    shared["mode"] = "manual"
                elif target >= len(WAYPOINTS):
                    note = "stopped: arrived"
                    shared["mode"] = "manual"
                elif lat is None:
                    note = "waiting: no GPS"
                elif status != "ok":
                    search_steps += 1
                    if search_steps > SEARCH_MAX_STEPS:
                        note = "stopped: no path after search"
                        shared["mode"] = "manual"
                        search_steps = 0
                    else:
                        note = f"searching: turn left {search_steps}/{SEARCH_MAX_STEPS}"
                        send_command(0.0, -MAX_ANGULAR * TURN_SIGN)   # 왼쪽으로 회전 (follow_path와 같은 부호 규칙)
                        time.sleep(SEARCH_TURN_S)
                        send_command(0.0, 0.0)
                        time.sleep(SEARCH_WAIT_S)
                else:
                    linear, angular = follow_path(planned.final_path_xy_m)
                send_command(linear, angular)
            info[0] = f"MODE {shared['mode'].upper()}  cmd ({linear:.2f}, {angular:+.2f})  {note}"
            print(f"{index}: " + " | ".join(info) + (f" | {near}" if near else ""))

            # 결과 그림 만들기
            result = make_result_image(frame, out["heatmap"], bev, planned.visualization,
                                       planned.final_path_xy_m, camera_k, camera_pose)

            # 녹화 키 처리
            if shared["key"] == "KeyS" and writer is None:
                name = time.strftime("%H%M%S")
                raw_dir = OUTPUT_DIR / f"raw_{name}"    # 원본 사진. 나중에 같은 사진으로 다시 시험할 때 씀
                raw_dir.mkdir()
                video_path = OUTPUT_DIR / f"record_{name}.mp4"
                size = (result.shape[1], result.shape[0])
                writer = cv2.VideoWriter(str(video_path), cv2.VideoWriter_fourcc(*"mp4v"), VIDEO_FPS, size)
                print(f"녹화 시작: {video_path}")
            if shared["key"] == "KeyQ" and writer is not None:
                writer.release()
                writer = None
                print("녹화 끝")
            shared["key"] = ""

            # 글자 그리기, 녹화, 웹 페이지로 보내기
            draw_info(result, info, near, writer is not None)
            if writer is not None:
                cv2.imwrite(str(raw_dir / f"{index:05d}.jpg"), frame)
                writer.write(result)
            shared["jpg"] = cv2.imencode(".jpg", result, [cv2.IMWRITE_JPEG_QUALITY, 60])[1].tobytes()   # 품질 60: 파일을 작게 해서 빨리 전송
            index += 1
    except KeyboardInterrupt:
        pass
    finally:
        send_command(0.0, 0.0)
        if writer is not None:
            writer.release()
        print("끝")


main()