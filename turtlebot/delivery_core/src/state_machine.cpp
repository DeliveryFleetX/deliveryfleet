#include "delivery_core/state_machine.hpp"

namespace delivery_core
{

  namespace
  {

    struct Transition
    {
      State from;
      Event event;
      State to;
    };

    // 전이 표: 어떤 상태에서 어떤 사건이 오면 어디로 가는지.
    constexpr Transition kTransitions[] = {
        {State::kInit, Event::kBaseConnected, State::kIdle},

        {State::kIdle, Event::kMappingStarted, State::kMapping},
        {State::kMapping, Event::kMappingStopped, State::kIdle},

        {State::kIdle, Event::kMovingStarted, State::kMoving},      // 목적지로 출발
        {State::kMoving, Event::kMovingGoalReached, State::kIdle},  // 목적지 도착
        {State::kMoving, Event::kMovingFailed, State::kError},      // 도착 전에 멈춤
        {State::kIdle, Event::kMovingFailed, State::kError},        // 출발하자마자 실패
        {State::kError, Event::kMovingStarted, State::kMoving},     // 새 목적지로 다시 출발

        {State::kIdle, Event::kBaseLost, State::kError},
        {State::kMapping, Event::kBaseLost, State::kError},
        {State::kMoving, Event::kBaseLost, State::kError},
        {State::kError, Event::kBaseConnected, State::kIdle},
    };

  } // namespace

  // default 를 두지 않는다. 상태를 추가하고 이름을 빠뜨리면 컴파일러가 경고한다.
  const char *to_string(State state)
  {
    switch (state)
    {
    case State::kInit:
      return "INIT";
    case State::kIdle:
      return "IDLE";
    case State::kMapping:
      return "MAPPING";
    case State::kMoving:
      return "MOVING";
    case State::kError:
      return "ERROR";
    }
    return "UNKNOWN";
  }

  bool StateMachine::handle(Event event)
  {
    for (const auto &transition : kTransitions)
    {
      if (transition.from == state_ && transition.event == event)
      {
        state_ = transition.to;
        return true;
      }
    }
    return false;
  }

} // namespace delivery_core
