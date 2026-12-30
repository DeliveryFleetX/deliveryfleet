#ifndef DELIVERY_CORE__ELEVATOR_EXIT_NODE_HPP_
#define DELIVERY_CORE__ELEVATOR_EXIT_NODE_HPP_

#include <chrono>
#include <memory>
#include <optional>
#include <string>

#include "delivery_core/door.hpp"
#include "delivery_core/telemetry.hpp"
#include "nav2_msgs/action/navigate_to_pose.hpp"
#include "nav2_msgs/srv/clear_entire_costmap.hpp"
#include "rclcpp/rclcpp.hpp"
#include "rclcpp_action/rclcpp_action.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"
#include "tf2_ros/buffer.h"
#include "tf2_ros/transform_listener.h"

namespace delivery_core
{

// 엘리베이터 안에서 문이 완전히 열릴 때까지 기다렸다가 목적지로 이동한다
class ElevatorExitNode : public rclcpp::Node
{
public:
  explicit ElevatorExitNode(const rclcpp::NodeOptions & options = rclcpp::NodeOptions());

  bool is_ready() const {return ready_;}
  bool succeeded() const {return succeeded_;}
  void cancel_on_shutdown();

private:
  using NavigateToPose = nav2_msgs::action::NavigateToPose;
  using GoalHandle = rclcpp_action::ClientGoalHandle<NavigateToPose>;
  using ClearCostmap = nav2_msgs::srv::ClearEntireCostmap;
  using Clock = std::chrono::steady_clock;

  enum class Step
  {
    kWaiting,     // 문이 완전히 열리기를 기다림
    kPreparing,   // Nav2 가 기억하는 닫힌 문을 지우는 중
    kMoving,      // 목적지로 이동 중
    kStopping,    // 문이 닫혀서 멈추는 중
    kDone,
  };

  bool load_parameters();
  void on_scan(const sensor_msgs::msg::LaserScan & msg);
  void update();
  void wait_for_door();
  void prepare();
  void send_goal();
  void watch_door();
  void on_result(const GoalHandle::WrappedResult & result);
  void finish(bool success);

  bool is_door_open() const;
  bool is_door_closing() const;
  std::optional<Pose> find_pose(
    const std::string & frame, const builtin_interfaces::msg::Time & stamp) const;

  // 파라미터 (config/elevator.yaml)
  Pose goal_;
  Door door_;
  double door_margin_{0.1};
  double door_clearance_{0.3};
  double open_ratio_{0.95};
  double open_hold_sec_{1.0};
  double stop_ratio_{0.8};
  double stop_hold_sec_{0.2};
  double commit_distance_{0.25};

  // 최근 관측값
  std::optional<Clock::time_point> last_scan_time_;
  std::optional<double> door_ratio_;
  std::optional<Pose> robot_;
  std::optional<Clock::time_point> open_since_;
  std::optional<Clock::time_point> blocked_since_;

  Step step_{Step::kWaiting};
  Clock::time_point step_time_;
  std::optional<double> inside_sign_;   // 문의 어느 쪽이 엘리베이터 안인지
  bool passing_{false};                 // 문턱을 넘기 시작했는지
  int goal_number_{0};                  // 지난 목표의 늦은 응답을 걸러낸다
  GoalHandle::SharedPtr goal_handle_;
  bool cancel_sent_{false};
  int clear_waiting_{0};
  bool ready_{false};
  bool succeeded_{false};

  rclcpp::Subscription<sensor_msgs::msg::LaserScan>::SharedPtr scan_sub_;
  rclcpp::Client<ClearCostmap>::SharedPtr clear_global_;
  rclcpp::Client<ClearCostmap>::SharedPtr clear_local_;
  rclcpp_action::Client<NavigateToPose>::SharedPtr navigate_client_;
  rclcpp::TimerBase::SharedPtr timer_;
  std::unique_ptr<tf2_ros::Buffer> tf_buffer_;
  std::unique_ptr<tf2_ros::TransformListener> tf_listener_;
};

}  // namespace delivery_core

#endif  // DELIVERY_CORE__ELEVATOR_EXIT_NODE_HPP_
