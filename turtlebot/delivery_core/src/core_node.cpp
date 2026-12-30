#include "delivery_core/core_node.hpp"
#include <chrono>

namespace delivery_core
{

// CoreNode 생성자
CoreNode::CoreNode(const rclcpp::NodeOptions & options)
: Node("core_node", options)
{
  robot_id_ = declare_parameter("robot_id", std::string("turtlebot-01"));
  telemetry_period_sec_ = declare_parameter("telemetry.period_sec", 1.0);
  setup_output();
  telemetry_.robot_id = robot_id_;

  // 토픽 이름은 상대 이름으로 둔다 (namespace 를 켜면 /<namespace>/battery_state 가 된다).
  battery_sub_ = create_subscription<sensor_msgs::msg::BatteryState>(
    "battery_state", rclcpp::SensorDataQoS(),
    [this](const sensor_msgs::msg::BatteryState & msg) {on_battery(msg);});

  if (telemetry_period_sec_ > 0.0) {
    telemetry_timer_ = create_wall_timer(
      std::chrono::duration<double>(telemetry_period_sec_),
      [this]() {publish_telemetry();});
  } else {
    RCLCPP_WARN(get_logger(), "telemetry.period_sec 가 0 이하라 주기 전송을 끕니다");
  }

  RCLCPP_INFO(
    get_logger(), "robot_id=%s, 전송 주기 %.2f초", robot_id_.c_str(), telemetry_period_sec_);
}

// telemetry.jsonl 파일을 열거나 콘솔로 출력하도록 설정
void CoreNode::setup_output()
{
  const auto output = declare_parameter("telemetry.output", std::string("console"));
  const auto path = declare_parameter("telemetry.file_path", std::string(""));

  if (output == "console") {
    return;
  }
  if (output != "file") {
    RCLCPP_WARN(
      get_logger(), "telemetry.output 은 console 또는 file 입니다 (받은 값: %s). 콘솔로 출력합니다",
      output.c_str());
    return;
  }
  if (path.empty()) {
    RCLCPP_ERROR(get_logger(), "file 로 저장하려면 telemetry.file_path 를 정하세요. 콘솔로 출력합니다");
    return;
  }
  file_.open(path, std::ios::app);
  if (!file_.is_open()) {
    RCLCPP_ERROR(get_logger(), "파일을 열 수 없습니다: %s. 콘솔로 출력합니다", path.c_str());
    return;
  }
  save_to_file_ = true;
  RCLCPP_INFO(get_logger(), "상태를 파일에 저장합니다: %s", path.c_str());
}

void CoreNode::on_battery(const sensor_msgs::msg::BatteryState & msg)
{
  telemetry_.battery = Battery{msg.percentage, msg.voltage};
}

// telemetry_ 를 JSON 문자열로 변환하여 NATS 로 전송하거나 파일에 저장
void CoreNode::publish_telemetry()
{
  const std::string json = to_json(telemetry_, iso8601_now());
  // TODO:: NATS 연결 후 turtlebot.status.telemetry 로 json 전송

  if (save_to_file_) {
    file_ << json << '\n' << std::flush;   // 전원이 갑자기 꺼져도 남도록 바로 쓴다
  } else {
    RCLCPP_INFO(get_logger(), "%s", json.c_str());
  }
}

}  // namespace delivery_core
