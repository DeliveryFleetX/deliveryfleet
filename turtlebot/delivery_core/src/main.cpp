#include <memory>
#include "delivery_core/core_node.hpp"
#include "rclcpp/rclcpp.hpp"

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<delivery_core::CoreNode>());
  rclcpp::shutdown();
  return 0;
}
