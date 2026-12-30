#ifndef DELIVERY_CORE__CORE_NODE_HPP_
#define DELIVERY_CORE__CORE_NODE_HPP_


#include <chrono>
#include <fstream>
#include <memory>
#include <optional>
#include <string>

#include "action_msgs/msg/goal_status_array.hpp"
#include "delivery_core/state_machine.hpp"
#include "delivery_core/telemetry.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/battery_state.hpp"
#include "tf2_ros/buffer.h"
#include "tf2_ros/transform_listener.h"

namespace delivery_core
{

class CoreNode : public rclcpp::Node
{
public:
  explicit CoreNode(const rclcpp::NodeOptions & options = rclcpp::NodeOptions());

private:
  void on_battery(const sensor_msgs::msg::BatteryState & msg);  // 배터리 상태 토픽
  void on_odom(const nav_msgs::msg::Odometry & msg);

  void on_navigation_status(const action_msgs::msg::GoalStatusArray & msg);
  void update_state();
  void handle_event(Event event);
  bool is_base_connected() const;
  bool is_mapping() const;
  std::optional<Pose> find_pose() const;
  void send_movement_event();
 
  void publish_telemetry();   
  void setup_output();

  // 파라미터 (config/core.yaml)
  std::string robot_id_;
  double telemetry_period_sec_{1.0};  
  double base_timeout_sec_{5.0};
  bool save_to_file_{false}; 
  std::ofstream file_;       
  rclcpp::Subscription<sensor_msgs::msg::BatteryState>::SharedPtr battery_sub_;
  rclcpp::Subscription<nav_msgs::msg::Odometry>::SharedPtr odom_sub_;
  rclcpp::Subscription<action_msgs::msg::GoalStatusArray>::SharedPtr navigation_sub_;
  rclcpp::TimerBase::SharedPtr telemetry_timer_;
  rclcpp::TimerBase::SharedPtr state_timer_;
  std::unique_ptr<tf2_ros::Buffer> tf_buffer_;
  std::unique_ptr<tf2_ros::TransformListener> tf_listener_;

  // 상태 판단에 쓰는 최근 관측값
  std::optional<std::chrono::steady_clock::time_point> last_battery_time_;
  bool base_connected_{false};
  enum class Movement {kNone, kActive, kReached, kFailed};
  Movement movement_{Movement::kNone}; 
  StateMachine state_machine_;

  Telemetry telemetry_;
};

}  // namespace delivery_core

#endif  // DELIVERY_CORE__CORE_NODE_HPP_
