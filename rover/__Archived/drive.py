"""
주행 프로그램 (멈췄다 가기 방식)
① 통신  ② 목표 변환  ③ 경로 계획(가짜)  ④ 경로 추종  ⑤ 임무 관리
"""

import base64
import json
import math
import time

import paho.mqtt.client as mqtt
import requests

SERVER = "http://localhost:8001"   # 실제 로버로 바꿀 때: "http://10.10.16.11:8000"

# MQTT 설정
MQTT_HOST = "localhost"            # MQTT 브로커 주소. 팀 서버 주소로 바꿈
MQTT_PORT = 1883
MQTT_TOPIC = "rover/rover_01/status"
ROVER_ID = "bb8-dna-valve"

# 경유 지점 (위도, 경도). 마지막이 목적지
WAYPOINTS = [
    (37.55018, 126.940000),   # 시작점에서 북쪽으로 약 20m
    (37.55018, 126.940114),   # 거기서 동쪽으로 약 10m
]

ARRIVE_RADIUS = 3.0   # 이 거리(m) 안에 들어오면 도착으로 판단
GOAL_MAX = 4.0        # GeNIE에 넘길 목표의 최대 거리(m). BEV 범위에 맞춤
LOOKAHEAD = 0.7       # 경로에서 몇 m 앞의 점을 볼지
STEP = 1.0            # 한 번 계획한 뒤 전진할 거리(m)
SPEED = 0.5           # 보낼 linear 값

# 가짜 서버와 같은 가정
MAX_SPEED = 1.1       # linear = 1 일 때 m/s
MAX_TURN = 90.0       # angular = 1 일 때 도/s. 양수 = 오른쪽

DRIVE_TIME = STEP / (SPEED * MAX_SPEED)   # STEP만큼 가는 데 걸리는 시간(초)


# ① 통신
def get_data():
    return requests.get(SERVER + "/data").json()


def get_image():
    data = requests.get(SERVER + "/v2/front").json()
    return base64.b64decode(data["front_frame"])   # 이미지 파일 내용(bytes)


def send_command(linear, angular):
    command = {"command": {"linear": linear, "angular": angular, "lamp": 0}}
    requests.post(SERVER + "/control", json=command)


def send_status(client, status, lat, lon, drive_time_s):
    message = {
        "rover_id": ROVER_ID,
        "status": status,
        "latitude": lat,
        "longitude": lon,
        "drive_time_s": drive_time_s,
    }
    client.publish(MQTT_TOPIC, json.dumps(message))


# ② 목표 변환
def distance_and_bearing(lat1, lon1, lat2, lon2):
    # 짧은 거리에서는 평면으로 계산해도 충분히 정확함
    north = (lat2 - lat1) * 111000
    east = (lon2 - lon1) * 111000 * math.cos(math.radians(lat1))
    distance = math.hypot(north, east)
    bearing = math.degrees(math.atan2(east, north)) % 360   # 0 = 북쪽, 시계 방향
    return distance, bearing


def to_goal(lat, lon, heading, waypoint):
    distance, bearing = distance_and_bearing(lat, lon, waypoint[0], waypoint[1])
    angle = math.radians(bearing - heading)   # 로버 기준 각도, 오른쪽이 양수
    distance = min(distance, GOAL_MAX)        # 방향은 유지하고 거리만 줄임
    goal_x = distance * math.sin(angle)       # 오른쪽 m
    goal_y = distance * math.cos(angle)       # 앞쪽 m
    return goal_x, goal_y


# ③ 경로 계획 (가짜: 사진은 무시하고 목표까지 직선, 점 101개)
#    나중에 이 함수 안을 GeNIE 호출로 바꿈. 입력과 출력 형식은 그대로 유지
def plan_path(image, goal_x, goal_y):
    path = []
    for i in range(101):
        t = i / 100
        path.append((goal_x * t, goal_y * t))
    return path


# ④ 경로 추종
def follow(path):
    # 로버(0, 0)에서 LOOKAHEAD 이상 떨어진 첫 번째 점
    target = path[-1]
    for x, y in path:
        if math.hypot(x, y) >= LOOKAHEAD:
            target = (x, y)
            break

    angle = math.degrees(math.atan2(target[0], target[1]))   # 오른쪽이 양수

    # DRIVE_TIME 동안 angle만큼 돌도록 angular 결정
    angular = angle / (MAX_TURN * DRIVE_TIME)
    angular = max(-1.0, min(1.0, angular))

    # 많이 틀어져 있으면 전진하지 않고 제자리에서 돌기만 함
    if abs(angle) > 45:
        linear = 0.0
    else:
        linear = SPEED
    return linear, angular


# ⑤ 임무 관리 + 반복
def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.connect(MQTT_HOST, MQTT_PORT)
    client.loop_start()   # 메시지 전송을 뒤에서 처리하도록 시작

    start_time = time.time()
    index = 0
    while True:
        data = get_data()
        lat = data["latitude"]
        lon = data["longitude"]
        heading = data["orientation"]
        drive_time_s = int(time.time() - start_time)

        waypoint = WAYPOINTS[index]
        distance, _ = distance_and_bearing(lat, lon, waypoint[0], waypoint[1])
        if distance < ARRIVE_RADIUS:
            print(f"경유 지점 {index} 도착")
            index += 1
            if index == len(WAYPOINTS):
                send_command(0, 0)
                send_status(client, "arrived", lat, lon, drive_time_s)
                print("목적지 도착. 종료")
                break
            continue

        send_status(client, "active", lat, lon, drive_time_s)

        goal_x, goal_y = to_goal(lat, lon, heading, waypoint)
        image = get_image()
        path = plan_path(image, goal_x, goal_y)
        if len(path) == 0:
            send_command(0, 0)
            send_status(client, "stopped", lat, lon, drive_time_s)
            print("경로 없음. 정지")
            break

        linear, angular = follow(path)
        print(f"남은 거리 {distance:5.1f}m | 방향 {heading:5.1f}도 | "
              f"goal ({goal_x:5.2f}, {goal_y:5.2f}) | linear {linear:.2f} angular {angular:+.2f}")

        end_time = time.time() + DRIVE_TIME
        while time.time() < end_time:
            send_command(linear, angular)
            time.sleep(0.1)
        send_command(0, 0)

    client.disconnect()   # 앞에서 보낸 메시지를 다 보낸 뒤 연결 종료
    client.loop_stop()


main()
