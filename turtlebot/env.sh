# 터틀봇 공용 환경 변수. 실행하지 말고 source 로 불러온다.
#   source <저장소 경로>/turtlebot/env.sh
# 내 PC 에서만 다른 값은 같은 폴더의 env.local.sh 에 적는다 (git 에 올라가지 않음).

# 터틀봇과 개발 PC 가 모두 같아야 서로 보인다. 다른 팀과 겹치지 않게 0~101 에서 정한다.
export ROS_DOMAIN_ID=41  # 팀 확정값 (2026-12-28)

# 통신 범위. SUBNET: 같은 네트워크, LOCALHOST: 내 PC 안에서만
export ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET

# 모든 PC 가 같은 통신 미들웨어를 쓰도록 고정
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

# delivery_bringup/config/robot.yaml 의 robot_model 과 같게 맞춘다
export TURTLEBOT3_MODEL=waffle_pi   # burger

_env_local="$(dirname "${BASH_SOURCE[0]:-$0}")/env.local.sh"
if [ -f "$_env_local" ]; then
  . "$_env_local"
fi
unset _env_local
