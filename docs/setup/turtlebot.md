# 터틀봇 개발 환경 설치 (Ubuntu 24.04 + ROS 2 Jazzy)

터틀봇과 조종 PC 모두 Ubuntu 24.04, ROS 2 Jazzy 사용

## 요약

| 기기 | 언제 | 해야 할 것 |
| --- | --- | --- |
| **터틀봇** (라즈베리파이) | 처음 한 번 | `bringup.sh` 실행 |
| | 실행할 때마다 | `cd ~/ros2_ws/src/deliveryfleet/turtlebot` 후<br>`./bringup.sh` (본체 + 라이다)<br>`./bringup.sh slam` (+ SLAM, 지도 만들기)<br>`./bringup.sh nav map:=floor6` (+ Nav2, 자율주행) |
| **조종 PC** (Ubuntu 24.04 또는 WSL) | 처음 한 번 | ROS 2 와 패키지 설치 (1, 2장), 저장소 받기와 `env.sh` 등록 (3장) |
| | 실행할 때마다 | RViz: `ros2 run rviz2 rviz2 -d /opt/ros/jazzy/share/nav2_bringup/rviz/nav2_default_view.rviz`<br>키보드 조종: `ros2 run turtlebot3_teleop teleop_keyboard`<br>지도 저장: `ros2 run nav2_map_server map_saver_cli -f ~/floor1 --ros-args -p save_map_timeout:=20.0` |

두 기기의 `ROS_DOMAIN_ID`(41)와 Wi-Fi 가 같아야 서로 보인다. 자세한 실행 방법은 [turtlebot/README.md](../../turtlebot/README.md)의 실행 참고.

## 1. ROS 2 Jazzy

ROS 저장소 키와 주소는 `ros2-apt-source` 패키지로 등록한다. 키가 바뀌어도 이 패키지가 알아서 갱신한다.

```bash
sudo apt update && sudo apt install -y locales software-properties-common curl
sudo locale-gen en_US.UTF-8
sudo add-apt-repository -y universe

export ROS_APT_SOURCE_VERSION=$(curl -fsSL -o /dev/null -w '%{url_effective}' \
  https://github.com/ros-infrastructure/ros-apt-source/releases/latest | awk -F/ '{print $NF}')
curl -L -o /tmp/ros2-apt-source.deb \
  "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo ${UBUNTU_CODENAME:-${VERSION_CODENAME}})_all.deb"
sudo dpkg -i /tmp/ros2-apt-source.deb

sudo apt update && sudo apt upgrade -y
sudo apt install -y ros-jazzy-desktop ros-dev-tools

sudo rosdep init   # 처음 한 번만. 이미 했다는 오류가 나면 무시
rosdep update
```

## 2. TurtleBot3, Nav2, SLAM, Gazebo

나머지 의존성은 빌드할 때 `rosdep`이 설치한다 ([turtlebot/README.md](../../turtlebot/README.md)의 빌드).
여기서는 큰 패키지만 미리 받아 둔다.

```bash
# 조종 PC: Nav2(RViz 설정), SLAM, TurtleBot3(키보드 조종)
sudo apt install -y ros-jazzy-navigation2 ros-jazzy-nav2-bringup \
  ros-jazzy-slam-toolbox ros-jazzy-turtlebot3 \
  ros-jazzy-turtlebot3-simulations
```

터틀봇(라즈베리파이)은 1, 2장을 하지 않아도 된다. `turtlebot/bringup.sh`가 처음 실행될 때
ROS 2(ros-base), 본체·라이다·SLAM·Nav2 의존성, 라이다 드라이버를 설치한다.

## 3. 저장소 받기와 환경 변수
`env.sh`의 내용은 [turtlebot/README.md](../../turtlebot/README.md) 참고.


```bash
mkdir -p ~/ros2_ws/src && cd ~/ros2_ws/src
git clone https://github.com/DeliveryFleetX/deliveryfleet.git
```

터틀봇은 다른 곳(예: `~/deliveryfleet`)에 받아도 된다. 그때 `bringup.sh`는 빌드 결과를 `~/ros2_ws`에 둔다.

조종 PC 는 환경 변수를 `~/.bashrc`에 등록한다. 터틀봇은 `bringup.sh`가 `env.sh`를 `~/.bashrc`에 등록하므로 하지 않아도 된다.

```bash
echo 'source /opt/ros/jazzy/setup.bash' >> ~/.bashrc
echo 'source ~/ros2_ws/src/deliveryfleet/turtlebot/env.sh' >> ~/.bashrc
source ~/.bashrc
```

터틀봇은 여기까지 하고 실행한다. 처음에는 설치 때문에 오래 걸리고 sudo 비밀번호를 묻는다.

```bash
cd ~/ros2_ws/src/deliveryfleet/turtlebot
./bringup.sh
```

`dialout` 그룹에 추가했다는 메시지가 나오면 SSH 를 다시 접속한 뒤 한 번 더 실행한다.
실행 방법은 [turtlebot/README.md](../../turtlebot/README.md)의 실행 참고.

## 4. 라이다 (RPLIDAR C1)

apt 의 `rplidar_ros`에는 C1 용 launch 가 없어서 Slamtec 공식 드라이버를 소스로 빌드한다.
이 저장소 안이 아니라 워크스페이스의 `src/`에 나란히 받는다. 터틀봇은 `bringup.sh`가 받는다.
조종 PC 는 빌드 명령이 이 폴더를 포함하므로 받아 둔다.

```bash
cd ~/ros2_ws/src
git clone https://github.com/Slamtec/sllidar_ros2.git
git -C sllidar_ros2 checkout 3430009
```

### 포트 권한

```bash
sudo usermod -aG dialout $USER   # 다시 로그인해야 적용됨
ls -l /dev/ttyUSB*
```

