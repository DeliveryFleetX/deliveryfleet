#include "delivery_core/core_node.hpp"
#include <algorithm>
#include <chrono>
#include <cmath>
#include "tf2/exceptions.h"
#include "tf2/time.h"

namespace delivery_core
{

namespace
{

constexpr char kNavigationStatusTopic[] = "navigate_to_pose/_action/status";
constexpr char kMapFrame[] = "map";
constexpr char kBaseFrame[] = "base_footprint";
constexpr std::chrono::milliseconds kStatePeriod{500};

}  // namespace

// CoreNode 생성자
CoreNode::CoreNode(const rclcpp::NodeOptions & options)
: Node("core_node", options)
{
  robot_id_ = declare_parameter("robot_id", std::string("turtlebot-01"));
  telemetry_period_sec_ = declare_parameter("telemetry.period_sec", 1.0);
  base_timeout_sec_ = declare_parameter("state.base_timeout_sec", 5.0);
  setup_output();
  telemetry_.robot_id = robot_id_;

  // 토픽 이름은 상대 이름으로 둔다 (namespace 를 켜면 /<namespace>/battery_state 가 된다).
  battery_sub_ = create_subscription<sensor_msgs::msg::BatteryState>(
    "battery_state", rclcpp::SensorDataQoS(),
    [this](const sensor_msgs::msg::BatteryState & msg) {on_battery(msg);});

  odom_sub_ = create_subscription<nav_msgs::msg::Odometry>(
    "odom", rclcpp::SensorDataQoS(),
    [this](const nav_msgs::msg::Odometry & msg) {on_odom(msg);});

  tf_buffer_ = std::make_unique<tf2_ros::Buffer>(get_clock());
  tf_listener_ = std::make_unique<tf2_ros::TransformListener>(*tf_buffer_, this, false);

  // Nav2 가 나중에 켜지거나 이 노드가 늦게 떠도 마지막 목표 상태를 받는다
  navigation_sub_ = create_subscription<action_msgs::msg::GoalStatusArray>(
    kNavigationStatusTopic, rclcpp::QoS(1).reliable().transient_local(),
    [this](const action_msgs::msg::GoalStatusArray & msg) {on_navigation_status(msg);});

  state_timer_ = create_wall_timer(kStatePeriod, [this]() {update_state();});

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
  last_battery_time_ = std::chrono::steady_clock::now();
}

void CoreNode::on_odom(const nav_msgs::msg::Odometry & msg)
{
  telemetry_.velocity = Velocity{msg.twist.twist.linear.x, msg.twist.twist.angular.z};
}

void CoreNode::on_navigation_status(const action_msgs::msg::GoalStatusArray & msg)
{
  using action_msgs::msg::GoalStatus;
  if (msg.status_list.empty()) {
    return;
  }

  const auto & latest = *std::max_element(
    msg.status_list.begin(), msg.status_list.end(),
    [](const GoalStatus & a, const GoalStatus & b) {
      return rclcpp::Time(a.goal_info.stamp) < rclcpp::Time(b.goal_info.stamp);
    });

// 이동 중이면 kActive, 도착하면 kReached, 실패하면 kFailed 
  switch (latest.status) {
    case GoalStatus::STATUS_ACCEPTED:
    case GoalStatus::STATUS_EXECUTING:
    case GoalStatus::STATUS_CANCELING:
      movement_ = Movement::kActive;
      break;
    case GoalStatus::STATUS_SUCCEEDED:
    case GoalStatus::STATUS_CANCELED:
    case GoalStatus::STATUS_ABORTED:
      if (movement_ == Movement::kActive) {
        movement_ = latest.status == GoalStatus::STATUS_SUCCEEDED ?
          Movement::kReached : Movement::kFailed;
      }
      break;
    default:
      break;
  }
}

// 본체(OpenCR)와 연결되어 있는지 판단
bool CoreNode::is_base_connected() const
{
  return last_battery_time_ &&
         std::chrono::steady_clock::now() - *last_battery_time_ <
         std::chrono::duration<double>(base_timeout_sec_);
}


bool CoreNode::is_mapping() const
{
  const auto publishers = get_publishers_info_by_topic("map");
  return std::any_of(
    publishers.begin(), publishers.end(),
    [](const rclcpp::TopicEndpointInfo & info) {
      return info.node_name() == "cartographer_occupancy_grid_node";
    });
}

// 지도 기준 현재 위치. 지도가 없거나 위치 갱신이 멈췄으면 빈 값
std::optional<Pose> CoreNode::find_pose() const
{
  try {
    const auto tf = tf_buffer_->lookupTransform(kMapFrame, kBaseFrame, tf2::TimePointZero);
    if ((now() - rclcpp::Time(tf.header.stamp)).seconds() > base_timeout_sec_) {
      return std::nullopt;
    }
    const auto & q = tf.transform.rotation;
    const double yaw = std::atan2(
      2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z));
    return Pose{tf.transform.translation.x, tf.transform.translation.y, yaw};
  } catch (const tf2::TransformException &) {
    return std::nullopt;
  }
}

// 이동 상황
void CoreNode::send_movement_event()
{
  // 이동 중에 Nav2 가 꺼지면 실패
  if (movement_ == Movement::kActive && count_publishers(kNavigationStatusTopic) == 0) {
    movement_ = Movement::kFailed;
  }

  switch (movement_) {
    case Movement::kNone:
      break;
    case Movement::kActive:
      handle_event(Event::kMovingStarted);
      break;
    case Movement::kReached:
      handle_event(Event::kMovingGoalReached);
      movement_ = Movement::kNone;
      break;
    case Movement::kFailed:
      handle_event(Event::kMovingFailed);
      movement_ = Movement::kNone;
      break;
  }
}

// 상태 머신
void CoreNode::update_state()
{
  if (!is_base_connected()) {
    telemetry_.battery.reset();
    telemetry_.velocity.reset();
    base_connected_ = false;
    handle_event(Event::kBaseLost);
    return;
  }

  if (!base_connected_) {
    base_connected_ = true;
    handle_event(Event::kBaseConnected);
  }
  send_movement_event();
  handle_event(is_mapping() ? Event::kMappingStarted : Event::kMappingStopped);
}

void CoreNode::handle_event(Event event)
{
  const State before = state_machine_.state();
  if (state_machine_.handle(event)) {
    RCLCPP_INFO(
      get_logger(), "상태 변경: %s -> %s", to_string(before), to_string(state_machine_.state()));
  }
}

// telemetry_ 를 JSON 문자열로 변환하여 NATS 로 전송하거나 파일에 저장
void CoreNode::publish_telemetry()
{
  telemetry_.pose = is_base_connected() ? find_pose() : std::nullopt;
  telemetry_.state = to_string(state_machine_.state());
  const std::string json = to_json(telemetry_, iso8601_now());
  // TODO:: NATS 연결 후 turtlebot.status.telemetry 로 json 전송

  if (save_to_file_) {
    file_ << json << '\n' << std::flush;   // 전원이 갑자기 꺼져도 남도록 바로 쓴다
  } else {
    RCLCPP_INFO(get_logger(), "%s", json.c_str());
  }
}

}  // namespace delivery_core
