# 터틀봇 개발 환경 설치 (Ubuntu 24.04 + ROS 2 Jazzy)

터틀봇과 개발 PC 모두 Ubuntu 24.04, ROS 2 Jazzy 를 쓴다. 시뮬레이터는 Gazebo Harmonic(`gz sim`)이다.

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
# 개발 PC: Nav2, SLAM, Gazebo Harmonic 까지
sudo apt install -y ros-jazzy-navigation2 ros-jazzy-nav2-bringup \
  ros-jazzy-slam-toolbox ros-jazzy-turtlebot3 \
  ros-jazzy-turtlebot3-simulations

# 터틀봇: 본체와 라이다만. Nav2 와 Gazebo 는 설치하지 않는다
sudo apt install -y ros-jazzy-turtlebot3-bringup ros-jazzy-ld08-driver
```

## 3. 저장소 받기와 환경 변수

저장소는 워크스페이스의 `src/` 아래에 받는다. 저장소 폴더 이름은 `deliveryfleet`이다.
`env.sh`의 내용은 [turtlebot/README.md](../../turtlebot/README.md) 참고.

```bash
mkdir -p ~/ros2_ws/src && cd ~/ros2_ws/src
git clone https://github.com/DeliveryFleetX/deliveryfleet.git

echo 'source /opt/ros/jazzy/setup.bash' >> ~/.bashrc
echo 'source ~/ros2_ws/src/deliveryfleet/turtlebot/env.sh' >> ~/.bashrc
source ~/.bashrc
```

## 4. 라이다 (RPLIDAR C1)

apt 의 `rplidar_ros`에는 C1 용 launch 가 없어서 Slamtec 공식 드라이버를 소스로 빌드한다.
이 저장소 안이 아니라 워크스페이스의 `src/`에 나란히 받는다. 빌드 명령이 이 폴더를 포함하므로
시뮬레이션만 하는 PC 에도 받아 둔다.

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

### WSL2 에서 USB 연결

Windows PowerShell(관리자)에서 [usbipd-win](https://github.com/dorssel/usbipd-win)을 설치하고 라이다를 넘긴다.
`attach`는 USB를 다시 꽂을 때마다 필요하다.

```powershell
winget install usbipd
usbipd list
usbipd bind --busid <BUSID>
usbipd attach --wsl Ubuntu-24.04 --busid <BUSID>
```

WSL 에서 `/dev/ttyUSB0`이 안 보이면 `sudo modprobe cp210x`를 실행한다.
