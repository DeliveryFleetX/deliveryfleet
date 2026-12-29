#ifndef DELIVERY_CORE__CORE_NODE_HPP_
#define DELIVERY_CORE__CORE_NODE_HPP_


#include <fstream>
#include <string>

#include "delivery_core/telemetry.hpp"
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/battery_state.hpp"

namespace delivery_core
{

class CoreNode : public rclcpp::Node
{
public:
  explicit CoreNode(const rclcpp::NodeOptions & options = rclcpp::NodeOptions());

private:
  void on_battery(const sensor_msgs::msg::BatteryState & msg);
  void publish_telemetry();
  void setup_output();

  // 파라미터 (config/core.yaml)
  std::string robot_id_;
  double telemetry_period_sec_{1.0};
  bool save_to_file_{false}; 
  std::ofstream file_;       
  rclcpp::Subscription<sensor_msgs::msg::BatteryState>::SharedPtr battery_sub_;
  rclcpp::TimerBase::SharedPtr telemetry_timer_;

  Telemetry telemetry_;
};

}  // namespace delivery_core

#endif  // DELIVERY_CORE__CORE_NODE_HPP_
