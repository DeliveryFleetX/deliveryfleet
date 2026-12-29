# turtlebot


## 환경

- Ubuntu 24.04, ROS 2 Jazzy, Gazebo Harmonic (`gz sim`)
- 로봇: TurtleBot3 `burger` (라즈베리파이 4), 라이다: RPLIDAR C1 (드라이버 `sllidar_ros2`) 또는 기본 LDS-02
- 터틀봇: 본체, 라이다, SLAM, Nav2 를 `bringup.sh` 하나로 실행한다
- 조종 PC: RViz, 키보드 조종, 지도 저장을 직접 실행한다
- 설치: [docs/setup/turtlebot.md](../docs/setup/turtlebot.md)

## 패키지

| 패키지 | 설치하는 곳 | 내용 |
| --- | --- | --- |
| `delivery_bringup` | 터틀봇, 조종 PC | 본체 실행(`robot`), 라이다(`lidar`), 공용 설정 `config/robot.yaml` |
| `delivery_navigation` | 터틀봇, 조종 PC | SLAM(`slam`), 자율주행(`navigation`), 터틀봇 통합 실행(`bringup`), 지도 `maps/` |
| `delivery_sim` | 조종 PC | Gazebo 시뮬레이션(`sim`) |

## 빌드

터틀봇은 `bringup.sh`가 처음이거나 파일이 바뀌었을 때 알아서 빌드한다 (`--build`로 강제).
조종 PC 는 직접 빌드한다. 


## 환경 변수 (`env.sh`)

`ROS_DOMAIN_ID`(팀 값 41) 등 터틀봇과 조종 PC 가 똑같이 맞춰야 하는 값은 `env.sh`에 모아 둔다.


| 변수 | 의미 |
| --- | --- |
| `ROS_DOMAIN_ID` | 통신 그룹 번호 (0~101). 같은 번호끼리만 보인다. 다른 팀과 겹치면 안 된다 |
| `ROS_AUTOMATIC_DISCOVERY_RANGE` | `SUBNET`: 같은 네트워크, `LOCALHOST`: 내 PC 안에서만 |
| `RMW_IMPLEMENTATION` | 통신 미들웨어 |
| `TURTLEBOT3_MODEL` | 로봇 모델. `robot.yaml`의 `robot_model`과 같게 맞춘다 (teleop 이 읽는다) |

- **팀 전체 값 변경:** `env.sh`를 고쳐 커밋한다. 각자 pull 한 뒤 터미널을 새로 열고 `ros2 daemon stop`을 실행한다.
- **내 PC 만 변경:** 같은 폴더에 `env.local.sh`를 만들어 적는다. git 에 올라가지 않는다.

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

### 터틀봇에서 한 번에 실행 (`bringup.sh`)

터틀봇(라즈베리파이)에 SSH 로 접속해 실행한다. 빠진 패키지 설치, 라이다 드라이버 받기, 빌드,
`dialout` 권한 확인을 알아서 하고 브링업한다. 프로필은 따로 정하지 않으면 `real`이다.

```bash
cd ~/ros2_ws/src/deliveryfleet/turtlebot
git pull                      # 최신 코드. 바뀐 파일이 있으면 bringup.sh 가 다시 빌드한다
./bringup.sh                  # 본체 + 라이다
./bringup.sh slam             # + SLAM (Nav2 없음). 지도 만들기
./bringup.sh nav map:=floor6  # + Nav2. 저장된 지도로 자율주행
./bringup.sh --help
```

## 지도

지도는 `delivery_navigation/maps/`에 저장하고 `robot.yaml`의 `maps.files`에 이름을 등록한다.

저장한 `.pgm`, `.yaml`을 커밋하고 터틀봇에서 `git pull` 한 뒤 `./bringup.sh nav map:=floor1`로 쓴다
(새 파일은 `bringup.sh`가 알아서 다시 빌드한다). 이름 대신 절대 경로도 쓸 수 있다.

## 여러 대 운용

로봇마다 `robot.yaml`의 `namespace`를 다르게 준다 (예: `tb1`, `tb2`). 로봇마다 파일을 따로 두려면
`DELIVERY_CONFIG`를 쓴다. 토픽과 TF 가 `/tb1/scan`, `/tb1/tf`처럼 로봇별로 나뉜다.
시뮬레이션은 지원하지 않는다. 실물 두 대 이상에서 아직 확인하지 않았다.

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
| `./bringup.sh: Permission denied` | 실행 권한이 없음. `chmod +x bringup.sh` 또는 `bash bringup.sh` |
| `bringup.sh`가 예전과 다르게 동작 | `./` 없이 실행해서 PATH 의 다른 `bringup.sh`가 실행됨. `./bringup.sh`로 실행 |
| `nav`에서 `planner_server`, `bt_navigator`가 inactive | 초기 위치 대기 중이라 정상. RViz 에서 `2D Pose Estimate`로 찍으면 켜진다 |
| `turtlebot3_ros` 가 `'namespace' must be initialized`로 죽음 | TurtleBot3 2.4 이후 필수 파라미터. 최신 코드로 `git pull` |
| `KeyError: 'TURTLEBOT3_MODEL'` | `env.sh`를 source 하지 않음 |
| 실물에서 노드가 멈춘 채 움직이지 않음 | 프로필이 `sim`이라 시뮬레이션 시계를 기다림. `DELIVERY_PROFILE=real` |
| `지도를 정하지 않았습니다` / `지도 파일이 없습니다` | `map:=`을 주거나 `maps.files`에 등록. 새 파일은 다시 빌드 |
| 터틀봇 토픽이 PC 에서 안 보임 | 양쪽의 `echo $ROS_DOMAIN_ID`와 Wi-Fi 가 같은지 확인. 같은데도 안 보이면 공유기가 멀티캐스트를 막는 것일 수 있으니 `env.local.sh`에 `export ROS_STATIC_PEERS=<상대 IP>`를 추가 |

