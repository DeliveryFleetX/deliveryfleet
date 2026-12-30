#ifndef DELIVERY_CORE__STATE_MACHINE_HPP_
#define DELIVERY_CORE__STATE_MACHINE_HPP_


namespace delivery_core
{

  enum class State
  {
    kInit,       // 시작 직후. 본체 데이터를 아직 받지 못함
    kIdle,       // 대기
    kMapping,    // SLAM 으로 지도 만드는 중
    kMoving,     // 목표로 이동 중
    kError,      // 본체 데이터가 끊김, 또는 도착 전에 이동이 멈춤
    // kStopped,
  };

  enum class Event
  {
    kBaseConnected,
    kBaseLost,          // 본체(OpenCR)와 연결 끊김
    kMappingStarted,
    kMappingStopped,
    kMovingStarted,
    kMovingGoalReached, // 목적지에 도착
    kMovingFailed,      // 도착 전에 멈춤 (실패, 취소, Nav2 종료)
  };

  const char *to_string(State state);

  class StateMachine
  {
  public:
    State state() const { return state_; }

    bool handle(Event event);

  private:
    State state_{State::kInit};
  };

} // namespace delivery_core

#endif // DELIVERY_CORE__STATE_MACHINE_HPP_
