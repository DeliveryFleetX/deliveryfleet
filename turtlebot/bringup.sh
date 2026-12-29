#!/usr/bin/env bash
# 터틀봇(라즈베리파이)에서 이 파일 하나로 실행한다.
# 없는 것만 설치하고, 바뀐 것이 있을 때만 빌드한 뒤 브링업한다.
#
#   ./bringup.sh                 본체 + 라이다
#   ./bringup.sh slam            + SLAM (Nav2 없음, 지도 만들기)
#   ./bringup.sh nav map:=floor1 + Nav2 (저장된 지도로 자율주행)
#   ./bringup.sh --build slam    빌드를 무조건 다시 한다
#
# 뒤에 붙인 '이름:=값' 은 launch 인자로 그대로 넘어간다 (예: serial_port:=/dev/ttyUSB1).
# 저장소는 어디에 받아도 된다. 빌드 결과는 ~/ros2_ws 에 둔다 (<워크스페이스>/src 안에 받았으면 그 워크스페이스).
# 처음 실행할 때 sudo 비밀번호를 물을 수 있다 (apt 설치, dialout 그룹 추가).
set -eo pipefail

ROS_DISTRO_NAME=jazzy
SLLIDAR_URL=https://github.com/Slamtec/sllidar_ros2.git
SLLIDAR_COMMIT=3430009
# 화면이 없는 터틀봇에는 필요 없는 의존성 (조종 PC 에서 쓴다)
ROSDEP_SKIP_KEYS='rviz2 turtlebot3_teleop'

log() { printf '\033[1;32m[bringup]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[bringup]\033[0m %s\n' "$*" >&2; }
die() { printf '\033[1;31m[bringup]\033[0m %s\n' "$*" >&2; exit 1; }

# ROS 의 setup.bash 는 정의되지 않은 변수를 쓰므로 set -u 없이 불러온다
source_file() { # shellcheck disable=SC1090
  . "$1"
}

# ---------- 인자 ----------
force_build=false
mode=base
while [ $# -gt 0 ]; do
  case "$1" in
    --build) force_build=true; shift ;;
    -h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    base|slam|nav) mode=$1; shift ;;
    *) break ;;
  esac
done

# ---------- 경로 ----------
turtlebot_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
repo_dir=$(dirname "$turtlebot_dir")
# 워크스페이스: DELIVERY_WS > 저장소가 <ws>/src/ 안에 있으면 그 <ws> > ~/ros2_ws
# 저장소가 워크스페이스 밖에 있어도 된다 (빌드할 때 --base-paths 로 저장소를 직접 가리킨다)
if [ -n "${DELIVERY_WS:-}" ]; then
  ws_dir=$DELIVERY_WS
elif [ "$(basename "$(dirname "$repo_dir")")" = src ]; then
  ws_dir=$(dirname "$(dirname "$repo_dir")")
else
  ws_dir=$HOME/ros2_ws
fi
mkdir -p "$ws_dir/src" || die "워크스페이스 폴더를 만들 수 없습니다: $ws_dir/src"
ws_dir=$(cd "$ws_dir" && pwd)
sllidar_dir=$ws_dir/src/sllidar_ros2
packages=("$turtlebot_dir/delivery_bringup" "$turtlebot_dir/delivery_navigation" "$sllidar_dir")

# ---------- 1. OS 확인 ----------
. /etc/os-release
[ "${VERSION_CODENAME:-}" = noble ] || die "Ubuntu 24.04(noble) 전용입니다. 지금: ${PRETTY_NAME:-알 수 없음}"

# ---------- 2. ROS 2 Jazzy (없을 때만) ----------
if [ ! -f "/opt/ros/$ROS_DISTRO_NAME/setup.bash" ]; then
  log "ROS 2 $ROS_DISTRO_NAME 이 없어 설치합니다 (화면 없는 ros-base)."
  sudo apt-get update
  sudo apt-get install -y locales software-properties-common curl
  sudo locale-gen en_US.UTF-8
  sudo add-apt-repository -y universe
  if ! dpkg -s ros2-apt-source >/dev/null 2>&1; then
    version=$(curl -fsSL -o /dev/null -w '%{url_effective}' \
      https://github.com/ros-infrastructure/ros-apt-source/releases/latest | awk -F/ '{print $NF}')
    deb=$(mktemp --suffix=.deb)
    curl -fL -o "$deb" \
      "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${version}/ros2-apt-source_${version}.${VERSION_CODENAME}_all.deb"
    sudo dpkg -i "$deb"
    rm -f "$deb"
  fi
  sudo apt-get update
  sudo apt-get install -y "ros-$ROS_DISTRO_NAME-ros-base" ros-dev-tools
fi
command -v rosdep >/dev/null || sudo apt-get install -y ros-dev-tools
command -v git >/dev/null || sudo apt-get install -y git

if [ ! -f /etc/ros/rosdep/sources.list.d/20-default.list ]; then
  log "rosdep 을 처음 설정합니다."
  sudo rosdep init
fi
if [ ! -d "$HOME/.ros/rosdep/sources.cache" ]; then
  rosdep update
fi

source_file "/opt/ros/$ROS_DISTRO_NAME/setup.bash"

# ---------- 3. 라이다 드라이버 소스 (없을 때만) ----------
if [ ! -d "$sllidar_dir" ]; then
  log "RPLIDAR 드라이버(sllidar_ros2)를 받습니다."
  git clone "$SLLIDAR_URL" "$sllidar_dir"
  git -C "$sllidar_dir" checkout -q "$SLLIDAR_COMMIT"
fi

# ---------- 4. 의존 패키지 (빠진 것만) ----------
if ! rosdep check --from-paths "${packages[@]}" --ignore-src --skip-keys "$ROSDEP_SKIP_KEYS" >/dev/null 2>&1; then
  log "빠진 패키지를 설치합니다 (Nav2, SLAM 이 처음이면 오래 걸립니다)."
  sudo apt-get update
  rosdep install --from-paths "${packages[@]}" --ignore-src -y --skip-keys "$ROSDEP_SKIP_KEYS"
fi

# ---------- 5. 시리얼 포트 권한 ----------
# id -nG 는 지금 접속에 적용된 그룹, id -nG "$USER" 는 등록된 그룹이다
if ! id -nG | grep -qw dialout; then
  id -nG "$USER" | grep -qw dialout || sudo usermod -aG dialout "$USER"
  die "$USER 가 dialout 그룹에 들어갔지만 지금 접속에는 아직 적용되지 않았습니다. SSH 를 다시 접속한 뒤 다시 실행하세요."
fi

# ---------- 6. 빌드 (처음이거나 바뀐 파일이 있을 때만) ----------
stamp=$ws_dir/build/.delivery_bringup_stamp
need_build=$force_build
if [ ! -f "$ws_dir/install/setup.bash" ] || [ ! -d "$ws_dir/install/delivery_navigation" ] \
   || [ ! -f "$stamp" ]; then
  need_build=true
elif [ -n "$(find "${packages[@]}" -path '*/.git' -prune -o -newer "$stamp" -print -quit)" ]; then
  need_build=true
fi
if [ "$need_build" = true ]; then
  log "빌드합니다."
  (cd "$ws_dir" && colcon build --symlink-install \
    --base-paths "$turtlebot_dir" "$sllidar_dir" --packages-skip delivery_sim)
  touch "$stamp"
fi

# ---------- 7. 환경 ----------
source_file "$ws_dir/install/setup.bash"
source_file "$turtlebot_dir/env.sh"
export DELIVERY_PROFILE=${DELIVERY_PROFILE:-real}   # 터틀봇은 실물. env.local.sh 에서 정했으면 그 값

# ---------- 8. 장치 확인 (없어도 실행은 한다. 포트를 인자로 바꿨을 수 있다) ----------
ports=$(python3 - <<'EOF' 2>/dev/null || true
from delivery_bringup.config import load_config, selected_lidar
config = load_config()
print(config['base']['usb_port'])
print((selected_lidar(config).get('arguments') or {}).get('serial_port', ''))
EOF
)
for port in $ports; do
  [ -e "$port" ] || warn "$port 가 없습니다. USB 연결과 robot.yaml 의 포트를 확인하세요."
done

log "실행: mode=$mode $* (ROS_DOMAIN_ID=$ROS_DOMAIN_ID, 프로필=$DELIVERY_PROFILE)"
exec ros2 launch delivery_navigation bringup.launch.py mode:="$mode" "$@"
