#ifndef DELIVERY_CORE__TELEMETRY_HPP_
#define DELIVERY_CORE__TELEMETRY_HPP_

#include <optional>
#include <string>

namespace delivery_core
{

struct Battery
{
  float percentage{0.0F};
  float voltage{0.0F};   // V
};

struct Pose 
{
  double x{0.0};     
  double y{0.0};     
  double yaw{0.0};   
};

struct Velocity
{
  double linear{0.0};    // m/s
  double angular{0.0};   // rad/s
};

struct Telemetry
{
  std::string robot_id;
  std::optional<Battery> battery;   
  std::optional<Pose> pose;         // 현재 위치와 바라보는 방향
  std::optional<Velocity> velocity; // 속도
  std::string state;   // state_machine.hpp 
};

std::string to_json(const Telemetry & telemetry, const std::string & timestamp);
std::string iso8601_now();

}  // namespace delivery_core

#endif  // DELIVERY_CORE__TELEMETRY_HPP_
