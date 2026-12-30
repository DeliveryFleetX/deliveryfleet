#include "delivery_core/elevator_exit_node.hpp"

#include <cmath>
#include <limits>

#include "tf2/exceptions.h"
#include "tf2/time.h"

namespace delivery_core
{

namespace
{

constexpr char kMapFrame[] = "map";
constexpr char kBaseFrame[] = "base_footprint";
constexpr std::chrono::milliseconds kUpdatePeriod{50};
constexpr std::chrono::milliseconds kScanTimeout{1000};
constexpr std::chrono::milliseconds kClearTimeout{1000};
constexpr double kPoseTimeoutSec = 0.5;
constexpr int kLogPeriodMs = 2000;

bool held(
  const std::optional<std::chrono::steady_clock::time_point> & since, double seconds)
{
  return since &&
         std::chrono::steady_clock::now() - *since >= std::chrono::duration<double>(seconds);
}

}  // namespace

ElevatorExitNode::ElevatorExitNode(const rclcpp::NodeOptions & options)
: Node("elevator_exit_node", options)
{
  if (!load_parameters()) {
    return;
  }

  tf_buffer_ = std::make_unique<tf2_ros::Buffer>(get_clock());
  tf_listener_ = std::make_unique<tf2_ros::TransformListener>(*tf_buffer_, this, false);
  scan_sub_ = create_subscription<sensor_msgs::msg::LaserScan>(
    "scan", rclcpp::SensorDataQoS(),
    [this](const sensor_msgs::msg::LaserScan & msg) {on_scan(msg);});
  clear_global_ = create_client<ClearCostmap>("global_costmap/clear_entirely_global_costmap");
  clear_local_ = create_client<ClearCostmap>("local_costmap/clear_entirely_local_costmap");
  navigate_client_ = rclcpp_action::create_client<NavigateToPose>(this, "navigate_to_pose");
  timer_ = create_wall_timer(kUpdatePeriod, [this]() {update();});

  ready_ = true;
  RCLCPP_INFO(
    get_logger(), "목적지 (%.2f, %.2f, %.2f), 문 폭 %.2fm. 문이 열리기를 기다립니다",
    goal_.x, goal_.y, goal_.yaw, door_.width());
}

bool ElevatorExitNode::load_parameters()
{
  bool complete = true;
  const auto required = [this, &complete](const std::string & name) {
      const double value = declare_parameter(name, std::numeric_limits<double>::quiet_NaN());
      if (!std::isfinite(value)) {
        RCLCPP_ERROR(get_logger(), "%s 값을 정하지 않았습니다", name.c_str());
        complete = false;
      }
      return value;
    };

  goal_.x = required("goal_x");
  goal_.y = required("goal_y");
  goal_.yaw = declare_parameter("goal_yaw", 0.0);
  const double x1 = required("door_x1");
  const double y1 = required("door_y1");
  const double x2 = required("door_x2");
  const double y2 = required("door_y2");

  door_margin_ = declare_parameter("door_margin", door_margin_);
  door_clearance_ = declare_parameter("door_clearance", door_clearance_);
  open_ratio_ = declare_parameter("open_ratio", open_ratio_);
  open_hold_sec_ = declare_parameter("open_hold_sec", open_hold_sec_);
  stop_ratio_ = declare_parameter("stop_ratio", stop_ratio_);
  stop_hold_sec_ = declare_parameter("stop_hold_sec", stop_hold_sec_);
  commit_distance_ = declare_parameter("commit_distance", commit_distance_);
  if (!complete) {
    return false;
  }

  door_ = Door(x1, y1, x2, y2);
  if (door_.width() <= 2.0 * door_margin_) {
    RCLCPP_ERROR(
      get_logger(), "문 폭이 %.2fm 로 너무 좁습니다. door_ 좌표를 확인하세요", door_.width());
    return false;
  }
  return true;
}

void ElevatorExitNode::on_scan(const sensor_msgs::msg::LaserScan & msg)
{
  const auto now = Clock::now();
  last_scan_time_ = now;
  robot_ = find_pose(kBaseFrame, msg.header.stamp);
  const auto lidar = find_pose(msg.header.frame_id, msg.header.stamp);
  door_ratio_ = lidar ?
    door_.open_ratio(msg, *lidar, door_margin_, door_clearance_) : std::nullopt;

  if (!door_ratio_ || *door_ratio_ < open_ratio_) {
    open_since_.reset();
  } else if (!open_since_) {
    open_since_ = now;
  }

  if (door_ratio_ && *door_ratio_ >= stop_ratio_) {
    blocked_since_.reset();
  } else if (!blocked_since_) {
    blocked_since_ = now;
  }
}

// 라이다를 잰 시각의 지도 기준 위치. 위치 갱신이 멈췄으면 빈 값
std::optional<Pose> ElevatorExitNode::find_pose(
  const std::string & frame, const builtin_interfaces::msg::Time & stamp) const
{
  const rclcpp::Time time(stamp);
  try {
    const bool has_exact = tf_buffer_->canTransform(kMapFrame, frame, time);
    const auto tf = has_exact ?
      tf_buffer_->lookupTransform(kMapFrame, frame, time) :
      tf_buffer_->lookupTransform(kMapFrame, frame, tf2::TimePointZero);
    if (!has_exact &&
      std::abs((time - rclcpp::Time(tf.header.stamp)).seconds()) > kPoseTimeoutSec)
    {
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

bool ElevatorExitNode::is_door_open() const
{
  return last_scan_time_ && Clock::now() - *last_scan_time_ < kScanTimeout &&
         held(open_since_, open_hold_sec_);
}

bool ElevatorExitNode::is_door_closing() const
{
  return !last_scan_time_ || Clock::now() - *last_scan_time_ >= kScanTimeout ||
         held(blocked_since_, stop_hold_sec_);
}

void ElevatorExitNode::update()
{
  switch (step_) {
    case Step::kWaiting:
      wait_for_door();
      break;
    case Step::kPreparing:
      if (is_door_closing()) {
        RCLCPP_WARN(get_logger(), "출발 직전에 문이 닫혀 다시 기다립니다");
        step_ = Step::kWaiting;
      } else if (clear_waiting_ == 0 || Clock::now() - step_time_ > kClearTimeout) {
        send_goal();
      }
      break;
    case Step::kMoving:
    case Step::kStopping:
      watch_door();
      break;
    case Step::kDone:
      break;
  }
}

void ElevatorExitNode::wait_for_door()
{
  if (!last_scan_time_ || Clock::now() - *last_scan_time_ >= kScanTimeout) {
    RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), kLogPeriodMs, "라이다 값이 오지 않습니다");
    return;
  }
  if (!robot_) {
    RCLCPP_WARN_THROTTLE(
      get_logger(), *get_clock(), kLogPeriodMs,
      "지도에서 로봇 위치를 모릅니다. RViz 의 2D Pose Estimate 로 정하세요");
    return;
  }
  if (!is_door_open()) {
    if (door_ratio_) {
      RCLCPP_INFO_THROTTLE(
        get_logger(), *get_clock(), kLogPeriodMs, "문이 열리기를 기다립니다 (열린 비율 %.0f%%)",
        *door_ratio_ * 100.0);
    } else {
      RCLCPP_WARN_THROTTLE(
        get_logger(), *get_clock(), kLogPeriodMs,
        "라이다로 문이 보이지 않습니다. 로봇 위치와 door_ 좌표를 확인하세요");
    }
    return;
  }
  if (!navigate_client_->action_server_is_ready()) {
    RCLCPP_WARN_THROTTLE(
      get_logger(), *get_clock(), kLogPeriodMs, "문은 열렸지만 Nav2 가 준비되지 않았습니다");
    return;
  }
  prepare();
}

// Nav2 는 닫힌 문을 장애물로 기억한다. 열린 뒤에도 남아 길을 막지 않도록 지우고 출발한다
void ElevatorExitNode::prepare()
{
  if (!inside_sign_) {
    inside_sign_ = door_.signed_distance(*robot_) < 0.0 ? -1.0 : 1.0;
  }
  RCLCPP_INFO(get_logger(), "문이 완전히 열렸습니다. 출발합니다");
  step_ = Step::kPreparing;
  step_time_ = Clock::now();
  clear_waiting_ = 0;
  const int number = ++goal_number_;
  for (const auto & client : {clear_global_, clear_local_}) {
    if (!client->service_is_ready()) {
      continue;
    }
    ++clear_waiting_;
    client->async_send_request(
      std::make_shared<ClearCostmap::Request>(),
      [this, number](rclcpp::Client<ClearCostmap>::SharedFuture) {
        if (number == goal_number_) {
          --clear_waiting_;
        }
      });
  }
}

void ElevatorExitNode::send_goal()
{
  step_ = Step::kMoving;
  passing_ = false;
  cancel_sent_ = false;
  goal_handle_.reset();
  const int number = ++goal_number_;

  NavigateToPose::Goal goal;
  goal.pose.header.frame_id = kMapFrame;
  goal.pose.pose.position.x = goal_.x;
  goal.pose.pose.position.y = goal_.y;
  goal.pose.pose.orientation.z = std::sin(goal_.yaw / 2.0);
  goal.pose.pose.orientation.w = std::cos(goal_.yaw / 2.0);

  rclcpp_action::Client<NavigateToPose>::SendGoalOptions options;
  options.goal_response_callback = [this, number](const GoalHandle::SharedPtr & handle) {
      if (number != goal_number_) {
        return;
      }
      goal_handle_ = handle;
      if (!handle) {
        RCLCPP_WARN(get_logger(), "Nav2 가 목적지를 거절했습니다. 다시 시도합니다");
        open_since_.reset();
        step_ = Step::kWaiting;
      }
    };
  options.result_callback = [this, number](const GoalHandle::WrappedResult & result) {
      if (number == goal_number_) {
        on_result(result);
      }
    };
  navigate_client_->async_send_goal(goal, options);
}

// 이동 중 문 확인. 문턱을 넘기 전이면 멈추고, 넘기 시작했으면 끝까지 나간다
void ElevatorExitNode::watch_door()
{
  if (!navigate_client_->action_server_is_ready()) {
    RCLCPP_ERROR(get_logger(), "이동 중에 Nav2 가 꺼졌습니다");
    finish(false);
    return;
  }

  if (step_ == Step::kMoving && !passing_) {
    if (robot_ && *inside_sign_ * door_.signed_distance(*robot_) < commit_distance_) {
      passing_ = true;
      RCLCPP_INFO(get_logger(), "문턱을 넘습니다. 이제 문이 닫혀도 멈추지 않습니다");
    } else if (is_door_closing()) {
      RCLCPP_WARN(get_logger(), "나가기 전에 문이 닫히고 있어 멈춥니다");
      step_ = Step::kStopping;
    }
  }

  if (step_ == Step::kStopping && goal_handle_ && !cancel_sent_) {
    cancel_sent_ = true;
    navigate_client_->async_cancel_goal(goal_handle_);
  }
}

void ElevatorExitNode::on_result(const GoalHandle::WrappedResult & result)
{
  const bool stopping = step_ == Step::kStopping;
  goal_handle_.reset();

  if (result.code == rclcpp_action::ResultCode::SUCCEEDED) {
    RCLCPP_INFO(get_logger(), "목적지에 도착했습니다");
    finish(true);
  } else if (stopping || (!passing_ && !is_door_open() &&
    result.code == rclcpp_action::ResultCode::ABORTED))
  {
    RCLCPP_INFO(get_logger(), "멈췄습니다. 문이 다시 열리기를 기다립니다");
    step_ = Step::kWaiting;
  } else {
    RCLCPP_ERROR(
      get_logger(), "목적지에 도착하지 못했습니다 (%s)",
      result.code == rclcpp_action::ResultCode::CANCELED ? "다른 곳에서 취소함" : "Nav2 이동 실패");
    finish(false);
  }
}

void ElevatorExitNode::finish(bool success)
{
  step_ = Step::kDone;
  succeeded_ = success;
  rclcpp::shutdown();
}

// Ctrl+C 로 끄면 로봇이 혼자 계속 가지 않도록 이동을 취소한다
void ElevatorExitNode::cancel_on_shutdown()
{
  if (goal_handle_ && step_ != Step::kDone) {
    navigate_client_->async_cancel_goal(goal_handle_);
  }
}

}  // namespace delivery_core
