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

struct Telemetry
{
  std::string robot_id;
  std::optional<Battery> battery;   
  std::string state;   // state_machine.hpp 
  // TODO:: pose, velocity
};

std::string to_json(const Telemetry & telemetry, const std::string & timestamp);
std::string iso8601_now();

}  // namespace delivery_core

#endif  // DELIVERY_CORE__TELEMETRY_HPP_
