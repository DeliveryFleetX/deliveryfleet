#include "delivery_core/door.hpp"

#include <cmath>
#include <cstddef>

namespace delivery_core
{

namespace
{

constexpr int kMinBeams = 10;

}  // namespace

Door::Door(double x1, double y1, double x2, double y2)
: x1_(x1), y1_(y1), width_(std::hypot(x2 - x1, y2 - y1))
{
  if (width_ > 0.0) {
    ux_ = (x2 - x1) / width_;
    uy_ = (y2 - y1) / width_;
  }
}

double Door::signed_distance(const Pose & robot) const
{
  return ux_ * (robot.y - y1_) - uy_ * (robot.x - x1_);
}

std::optional<double> Door::open_ratio(
  const sensor_msgs::msg::LaserScan & scan, const Pose & lidar,
  double margin, double clearance) const
{
  const double distance = signed_distance(lidar);
  int total = 0;
  int open = 0;

  for (std::size_t i = 0; i < scan.ranges.size(); ++i) {
    const double angle = lidar.yaw + scan.angle_min + static_cast<double>(i) * scan.angle_increment;
    const double dx = std::cos(angle);
    const double dy = std::sin(angle);

    // 이 빛이 문 선과 만나는 곳까지의 거리와, 문 끝에서 그 점까지의 위치
    const double toward = -(ux_ * dy - uy_ * dx);
    if (std::abs(toward) < 1e-6) {
      continue;
    }
    const double to_door = distance / toward;
    if (to_door <= 0.0) {
      continue;
    }
    const double along =
      ux_ * (lidar.x + to_door * dx - x1_) + uy_ * (lidar.y + to_door * dy - y1_);
    if (along < margin || along > width_ - margin) {
      continue;
    }

    ++total;
    const double range = scan.ranges[i];
    // inf 는 측정 거리 안에 아무것도 없다는 뜻. NaN 이나 0 은 알 수 없으므로 막힌 것으로 본다
    if (range >= scan.range_min && range > to_door + clearance) {
      ++open;
    }
  }

  if (total < kMinBeams) {
    return std::nullopt;
  }
  return static_cast<double>(open) / total;
}

}  // namespace delivery_core
