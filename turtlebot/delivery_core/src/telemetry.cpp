#include "delivery_core/telemetry.hpp"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <ctime>
#include <sstream>

namespace delivery_core
{

namespace
{

std::string number(double value)
{
  if (!std::isfinite(value)) {
    return "null";
  }
  char buf[32];
  std::snprintf(buf, sizeof(buf), "%.2f", value);
  return buf;
}

// 문자열을 JSON 문자열로 변환 (따옴표, 역슬래시, 제어문자 등 이스케이프)
std::string quoted(const std::string & text)
{
  std::string out = "\"";
  for (const char c : text) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (static_cast<unsigned char>(c) < 0x20) {
          char buf[8];
          std::snprintf(buf, sizeof(buf), "\\u%04x", c);
          out += buf;
        } else {
          out += c;
        }
    }
  }
  return out + "\"";
}

// 배터리 상태를 JSON 문자열로 변환
std::string battery_json(const std::optional<Battery> & battery)
{
  if (!battery) {
    return "null";
  }
  return "{\"percentage\":" + number(battery->percentage) +
         ",\"voltage\":" + number(battery->voltage) + "}";
}

std::string pose_json(const std::optional<Pose> & pose)
{
  if (!pose) {
    return "null";
  }
  return "{\"x\":" + number(pose->x) +
         ",\"y\":" + number(pose->y) +
         ",\"yaw\":" + number(pose->yaw) + "}";
}

std::string velocity_json(const std::optional<Velocity> & velocity)
{
  if (!velocity) {
    return "null";
  }
  return "{\"linear\":" + number(velocity->linear) +
         ",\"angular\":" + number(velocity->angular) + "}";
}

}  // namespace

std::string iso8601_now()
{
  const std::time_t now = std::chrono::system_clock::to_time_t(std::chrono::system_clock::now());
  std::tm local{};
  localtime_r(&now, &local);

  char buf[32];
  std::strftime(buf, sizeof(buf), "%Y-%m-%dT%H:%M:%S%z", &local);  // ...+0900
  std::string text = buf;
  text.insert(text.size() - 2, ":");  // +0900 -> +09:00
  return text;
}

std::string to_json(const Telemetry & telemetry, const std::string & timestamp)
{
  std::ostringstream out;
  out << "{"
      << "\"robot_id\":" << quoted(telemetry.robot_id)
      << ",\"timestamp\":" << quoted(timestamp)
      << ",\"battery\":" << battery_json(telemetry.battery)
      << ",\"pose\":" << pose_json(telemetry.pose)
      << ",\"velocity\":" << velocity_json(telemetry.velocity)
      << ",\"state\":" << quoted(telemetry.state)
      << "}";
  return out.str();
}

}  // namespace delivery_core
