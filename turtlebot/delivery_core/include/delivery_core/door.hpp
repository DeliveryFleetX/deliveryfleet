#ifndef DELIVERY_CORE__DOOR_HPP_
#define DELIVERY_CORE__DOOR_HPP_

#include <optional>

#include "delivery_core/telemetry.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

namespace delivery_core
{

// 지도에 그은 엘리베이터 문 선분. 좌표는 모두 map 기준 (m)
class Door
{
public:
  Door() = default;
  Door(double x1, double y1, double x2, double y2);

  double width() const {return width_;}

  // 문 선까지의 거리. 문의 어느 쪽에 있는지에 따라 부호가 다르다
  double signed_distance(const Pose & robot) const;

  // 문 폭 중 뚫린 비율 (0~1). 문을 지나는 라이다 빛이 모자라면 빈 값
  //   margin: 문 양 끝에서 검사하지 않을 폭, clearance: 문 선보다 이만큼 더 멀리 나가야 뚫린 것
  std::optional<double> open_ratio(
    const sensor_msgs::msg::LaserScan & scan, const Pose & lidar,
    double margin, double clearance) const;

private:
  double x1_{0.0};
  double y1_{0.0};
  double ux_{1.0};   // 문 방향 단위 벡터
  double uy_{0.0};
  double width_{0.0};
};

}  // namespace delivery_core

#endif  // DELIVERY_CORE__DOOR_HPP_
