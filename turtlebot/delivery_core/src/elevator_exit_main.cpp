#include <memory>
#include "delivery_core/elevator_exit_node.hpp"
#include "rclcpp/rclcpp.hpp"

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  const auto node = std::make_shared<delivery_core::ElevatorExitNode>();
  if (!node->is_ready()) {
    rclcpp::shutdown();
    return 1;
  }
  rclcpp::contexts::get_global_default_context()->add_pre_shutdown_callback(
    [&node]() {node->cancel_on_shutdown();});
  rclcpp::spin(node);
  rclcpp::shutdown();
  return node->succeeded() ? 0 : 1;
}
