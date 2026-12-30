#!/usr/bin/env bash
# 터틀봇(라즈베리파이)에서 이 파일 하나로 실행한다.
# 없는 것만 설치하고, 바뀐 것이 있을 때만 빌드한 뒤 브링업한다.
#
#   ./bringup.sh                 본체 + 라이다
#   ./bringup.sh slam            + SLAM (Nav2 없음, 지도 만들기)
#   ./bringup.sh nav map:=floor1 + Nav2 (저장된 지도로 자율주행)
#   ./bringup.sh --build slam    빌드를 무조건 다시 한다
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
    -h|--help) sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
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

# ---------- 0. 다른 터미널의 환경 변수 ----------
# 이 스크립트가 export 한 값은 다른 터미널에 전달되지 않는다. ~/.bashrc 에서 env.sh 를 불러오게 해
# 새로 여는 터미널도 같은 ROS_DOMAIN_ID 를 쓰게 한다. 다른 줄이 값을 덮어쓰지 않도록 항상 맨 끝에 둔다.
register_env() {
  local rc=$HOME/.bashrc begin='# >>> deliveryfleet env >>>' end='# <<< deliveryfleet env <<<'
  local env_file current='' rest wanted
  env_file=$(printf '%q' "$turtlebot_dir/env.sh")
  if [ -f "$rc" ]; then current=$(cat "$rc"); fi
  # 끝 표시가 지워졌으면 어디까지가 등록한 부분인지 알 수 없으므로 건드리지 않는다
  if [ "$(grep -cxF "$begin" <<<"$current")" != "$(grep -cxF "$end" <<<"$current")" ]; then
    warn "$rc 의 deliveryfleet env 표시가 짝이 맞지 않아 등록하지 못했습니다. 그 부분을 지우고 다시 실행하세요."
    return 0
  fi
  rest=$(awk -v b="$begin" -v e="$end" '$0==b{skip=1} !skip{print} $0==e{skip=0}' <<<"$current")
  wanted="${rest:+$rest$'\n\n'}$begin
if [ -f $env_file ]; then . $env_file; fi
$end"
  [ "$current" != "$wanted" ] || return 0
  if [ -f "$rc" ] && [ ! -e "$rc.deliveryfleet.bak" ]; then cp "$rc" "$rc.deliveryfleet.bak"; fi
  printf '%s\n' "$wanted" > "$rc"
  log "$rc 에 env.sh 를 등록했습니다. 새로 여는 터미널부터 적용됩니다."
  log "이미 열려 있던 터미널에서는 'source ~/.bashrc' 를 한 번 실행하세요."
}
register_env || warn "$HOME/.bashrc 에 env.sh 를 등록하지 못했습니다. 브링업은 계속합니다."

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

# ---------- 5. 시리얼 장치 이름과 권한 ----------
# LDS-03 드라이버는 라이다를 /dev/tb3_lidar 로 찾는다. 그 이름을 만드는 udev 규칙이 없을 때만 등록한다
udev_rules=/opt/ros/$ROS_DISTRO_NAME/share/turtlebot3_bringup/script/99-turtlebot3-cdc.rules
udev_dir=/etc/udev/rules.d
if ! grep -qsE '^[^#]*tb3_lidar' "$udev_dir"/*.rules; then
  if grep -qsE '^[^#]*tb3_lidar' "$udev_rules"; then
    log "라이다 장치 이름(/dev/tb3_lidar) 규칙을 등록합니다."
    sudo cp "$udev_rules" "$udev_dir/"
    sudo udevadm control --reload-rules
    sudo udevadm trigger
    sudo udevadm settle --timeout=5 || true
    [ -e /dev/tb3_lidar ] || warn "/dev/tb3_lidar 가 아직 없습니다. 라이다 USB 를 뽑았다 다시 꽂으세요."
  else
    warn "$udev_rules 에 라이다 규칙이 없어 /dev/tb3_lidar 를 등록하지 못했습니다."
  fi
fi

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

# ---------- 9. 실행과 종료 ----------
# launch 가 띄운 프로세스는 이 표시를 환경 변수로 물려받는다. 종료할 때 표시가 있는 것만 골라 끝내므로
# 부모가 먼저 죽은 프로세스도 찾고, 다른 터미널에서 실행한 ROS 노드는 건드리지 않는다.
run_marker=DELIVERY_BRINGUP_RUN=$$-$(date +%s)
launch_pid=''
stop_status=''

run_pids() {
  { grep -lszxF -- "$run_marker" /proc/[0-9]*/environ || true; } | cut -d/ -f3
}

signal_run() { # signal_run <시그널>
  local pids
  pids=$(run_pids)
  # shellcheck disable=SC2086
  [ -z "$pids" ] || kill "-$1" $pids 2>/dev/null || true
}

wait_run_end() { # wait_run_end <초>. 모두 끝나면 0
  local i
  for ((i = 0; i < $1 * 5; i++)); do
    [ -n "$(run_pids)" ] || return 0
    sleep 0.2
  done
  [ -z "$(run_pids)" ]
}

stop_run() {
  local i
  trap '' INT TERM HUP TSTP   # 정리 중에 Ctrl+C 를 또 눌러도 끝까지 정리한다
  set +e                      # SSH 가 끊겨 메시지를 출력하지 못해도 정리는 계속한다
  if [ -n "$stop_status" ] && [ -n "$(run_pids)" ]; then
    log "종료합니다. 프로세스가 모두 끝날 때까지 기다리세요 (최대 25초)."
    # launch 가 각 노드에 종료를 전달한다. 응답이 없으면 5초 뒤 SIGTERM, 10초 뒤 SIGKILL 을 보낸다
    kill -INT "$launch_pid" 2>/dev/null
    for ((i = 0; i < 75; i++)); do   # 최대 15초. launch 가 끝나면 바로 남은 것을 정리한다
      kill -0 "$launch_pid" 2>/dev/null || break
      sleep 0.2
    done
  fi
  if [ -n "$(run_pids)" ]; then
    warn "남은 프로세스를 정리합니다."
    signal_run TERM
    wait_run_end 5 || { signal_run KILL; wait_run_end 3; }
  fi
  if [ -n "$(run_pids)" ]; then
    warn "끝나지 않은 프로세스가 있습니다: $(run_pids | tr '\n' ' ')"
  else
    log "모든 프로세스가 종료되었습니다."
  fi
}

trap stop_run EXIT
trap 'stop_status=130' INT
trap 'stop_status=143' TERM
trap 'stop_status=129' HUP
# Ctrl+Z 로 멈추면 노드가 뒤에 남으므로 막는다
trap 'warn "Ctrl+Z 는 쓸 수 없습니다. 종료하려면 Ctrl+C 를 누르세요."' TSTP

log "실행: mode=$mode $* (ROS_DOMAIN_ID=$ROS_DOMAIN_ID, 프로필=$DELIVERY_PROFILE)"
# set -m: launch 를 별도 프로세스 그룹에 둬 Ctrl+C 를 이 스크립트가 먼저 받게 한다.
# 표준 입력이 터미널이 아니면 launch 가 SIGINT 를 각 노드에 직접 전달한다.
set -m
env "$run_marker" ros2 launch delivery_navigation bringup.launch.py mode:="$mode" "$@" </dev/null &
launch_pid=$!
set +m

status=0
while [ -z "$stop_status" ]; do
  status=0
  wait "$launch_pid" || status=$?
  # 시그널 때문에 wait 만 풀린 것이면 (Ctrl+Z 등) 다시 기다린다
  kill -0 "$launch_pid" 2>/dev/null || break
done
exit "${stop_status:-$status}"
