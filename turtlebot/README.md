# turtlebot

담당: 터틀봇 담당

## 환경

- Ubuntu 24.04, ROS 2 Jazzy, Gazebo Harmonic (`gz sim`)
- 로봇: TurtleBot3 `burger`, 라이다: RPLIDAR C1 (드라이버 `sllidar_ros2`) 또는 기본 LDS-02
- 설치: [docs/setup/turtlebot.md](../docs/setup/turtlebot.md)

## 패키지

| 패키지 | 설치하는 곳 | 내용 |
| --- | --- | --- |
| `delivery_bringup` | 터틀봇, 개발 PC | 본체 실행(`robot`), 라이다(`lidar`), 공용 설정 `config/robot.yaml` |
| `delivery_navigation` | 개발 PC | SLAM(`slam`), 자율주행(`navigation`), 지도 `maps/` |
| `delivery_sim` | 개발 PC | Gazebo 시뮬레이션(`sim`) |

터틀봇에는 `delivery_bringup`만 설치한다. Jazzy 의 Nav2 는 Gazebo 연동 패키지를 함께 설치해서,
나눠 두지 않으면 터틀봇에도 시뮬레이터가 설치된다.

## 빌드

저장소 전체가 아니라 `turtlebot/`과 라이다 드라이버만 빌드한다 (다른 팀 폴더는 빌드하지 않는다).

```bash
cd ~/ros2_ws
# 개발 PC
rosdep install --from-paths src/deliveryfleet/turtlebot src/sllidar_ros2 --ignore-src -y
# 터틀봇: delivery_bringup 의 의존성만 설치한다
rosdep install --from-paths src/deliveryfleet/turtlebot/delivery_bringup src/sllidar_ros2 --ignore-src -y

colcon build --symlink-install --base-paths src/deliveryfleet/turtlebot src/sllidar_ros2
source install/setup.bash
```

## 환경 변수 (`env.sh`)

`ROS_DOMAIN_ID` 등 터틀봇과 개발 PC 가 똑같이 맞춰야 하는 값은 `env.sh`에 모아 둔다.
**터틀봇과 개발 PC 모두** 한 번씩 등록한다. `~/.bashrc`의 맨 아래에 추가해야 앞에 적힌 값을 덮어쓴다.

```bash
echo 'source ~/ros2_ws/src/deliveryfleet/turtlebot/env.sh' >> ~/.bashrc
source ~/.bashrc
echo $ROS_DOMAIN_ID   # env.sh 의 값이 나오면 정상
```

| 변수 | 의미 |
| --- | --- |
| `ROS_DOMAIN_ID` | 통신 그룹 번호 (0~101). 같은 번호끼리만 보인다. 다른 팀과 겹치면 안 된다 |
| `ROS_AUTOMATIC_DISCOVERY_RANGE` | `SUBNET`: 같은 네트워크, `LOCALHOST`: 내 PC 안에서만 |
| `RMW_IMPLEMENTATION` | 통신 미들웨어 |
| `TURTLEBOT3_MODEL` | 로봇 모델. `robot.yaml`의 `robot_model`과 같게 맞춘다 (teleop 이 읽는다) |

- **팀 전체 값 변경:** `env.sh`를 고쳐 커밋한다. 각자 pull 한 뒤 터미널을 새로 열고 `ros2 daemon stop`을 실행한다.
- **내 PC 만 변경:** 같은 폴더에 `env.local.sh`를 만들어 적는다. git 에 올라가지 않는다.

```bash
# env.local.sh 예
export DELIVERY_PROFILE=real                     # 터틀봇, 또는 실물에 붙는 PC
export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST   # 혼자 시뮬레이션할 때 팀원과 섞이지 않게
```

## 설정 (`delivery_bringup/config/robot.yaml`)

장비나 환경이 바뀌면 이 파일만 고친다. 기능은 이 파일의 값으로 켜고 끈다.

| 바꿀 것 | 항목 |
| --- | --- |
| 시뮬레이션 / 실물 | 파일은 그대로 두고 PC 마다 `DELIVERY_PROFILE=sim` 또는 `real`. 프로필별 값은 `profiles` |
| 로봇 모델 | `robot_model` |
| RViz 켜기 / 끄기 | `rviz` |
| 여러 대 운용 | `namespace` (로봇마다 다른 이름, 비우면 끔) |
| 본체 보드 포트 | `base.usb_port` |
| 쓸 라이다 | `lidar.use` (`c1` / `lds02`). 다른 라이다는 `lidar.drivers`에 추가 |
| 라이다 포트, 장착 위치 | `lidar.drivers.<이름>.arguments`, `mount` |
| 지도 | `maps.files`(이름: 파일), `maps.default` |
| 시뮬레이션 맵, 시작 위치 | `simulation` |
| SLAM / Nav2 파라미터 파일 | `slam.params_file`, `navigation.params_file` |

- 한 번만 바꿀 때는 명령 뒤에 붙인다: `rviz:=false`, `serial_port:=/dev/ttyUSB1`, `map:=floor6`
- 내 PC 에서만 파일 전체를 다르게 쓸 때는 복사해 고친 뒤 `export DELIVERY_CONFIG=<복사한 파일의 절대 경로>`

## 실행

라이다 단독 (로봇 없이 가능):

```bash
ros2 launch delivery_bringup lidar.launch.py
```

### 시뮬레이션

지도 만들기 (각각 다른 터미널):

```bash
ros2 launch delivery_sim sim.launch.py
ros2 launch delivery_navigation slam.launch.py
ros2 run turtlebot3_teleop teleop_keyboard
ros2 run nav2_map_server map_saver_cli -f ~/sim_map --ros-args -p save_map_timeout:=20.0
```

자율주행 (SLAM 은 종료하고 sim 은 켜 둔 상태):

```bash
ros2 launch delivery_navigation navigation.launch.py map:=$HOME/sim_map.yaml
```

RViz 에서 `2D Pose Estimate`로 초기 위치를 지정한 뒤 `Nav2 Goal`로 목표를 준다.

### 실물

터틀봇과 PC 모두 `env.local.sh`에 `export DELIVERY_PROFILE=real`을 둔다.

```bash
# 터틀봇 (SSH)
ros2 launch delivery_bringup robot.launch.py

# 개발 PC
ros2 launch delivery_navigation slam.launch.py                  # 지도 만들기
ros2 launch delivery_navigation navigation.launch.py map:=floor1  # 자율주행
```

## 지도

지도는 `delivery_navigation/maps/`에 저장하고 `robot.yaml`의 `maps.files`에 이름을 등록한다.

```bash
ros2 run nav2_map_server map_saver_cli \
  -f ~/ros2_ws/src/deliveryfleet/turtlebot/delivery_navigation/maps/floor1 \
  --ros-args -p save_map_timeout:=20.0
```

새 지도 파일을 추가한 뒤에는 다시 빌드한다 (`colcon build`). 이름 대신 절대 경로도 쓸 수 있다.

## 여러 대 운용

로봇마다 `robot.yaml`의 `namespace`를 다르게 준다 (예: `tb1`, `tb2`). 로봇마다 파일을 따로 두려면
`DELIVERY_CONFIG`를 쓴다. 토픽과 TF 가 `/tb1/scan`, `/tb1/tf`처럼 로봇별로 나뉜다.
시뮬레이션은 지원하지 않는다. 실물 두 대 이상에서 아직 확인하지 않았다.

## 동작 확인

- 라이다: `ros2 topic hz /scan`이 계속 출력된다. RViz 에서는 Add > By topic > `/scan` 추가
- SLAM: RViz 에 지도가 점점 채워진다
- Nav2: 목표를 주면 경로가 그려지고 로봇이 이동한다

## 디버깅

```bash
ros2 topic echo /scan --once
ros2 run tf2_tools view_frames
ros2 lifecycle get /amcl
```

## 알려진 문제

| 증상 | 원인 / 해결 |
| --- | --- |
| `/dev/ttyUSB0` 권한 오류 | `dialout` 그룹 추가 후 다시 로그인 |
| `KeyError: 'TURTLEBOT3_MODEL'` | `env.sh`를 source 하지 않음 |
| 실물에서 노드가 멈춘 채 움직이지 않음 | 프로필이 `sim`이라 시뮬레이션 시계를 기다림. `DELIVERY_PROFILE=real` |
| `지도를 정하지 않았습니다` / `지도 파일이 없습니다` | `map:=`을 주거나 `maps.files`에 등록. 새 파일은 다시 빌드 |
| 터틀봇 토픽이 PC 에서 안 보임 | 양쪽의 `echo $ROS_DOMAIN_ID`와 Wi-Fi 가 같은지 확인. 같은데도 안 보이면 공유기가 멀티캐스트를 막는 것일 수 있으니 `env.local.sh`에 `export ROS_STATIC_PEERS=<상대 IP>`를 추가 |

## 실물 도착 후 할 일

- [ ] C1 과 기본 라이다(LDS-02) 중 무엇을 쓸지 정해 `lidar.use`에 적기
- [ ] C1 을 쓰면 장착 위치를 실측해 `lidar.drivers.c1.mount`에 적기 (지금 값은 LDS 자리 기준 추정값)
- [ ] Nav2 파라미터를 기체에 맞게 조정 (파일을 만들어 `navigation.params_file`에 지정)
- [ ] 1층, 6층 지도 제작 후 `maps.files` 확인, `maps.default` 정하기
