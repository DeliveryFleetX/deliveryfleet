# 메시지 약속 (초안)

> 상태: v0.1 초안, 2027-01-01. 아직 팀이 합의하지 않았어요.
> 서브젝트 이름은 팀이 Notion "정책" 페이지에 정리한 **Nats v2**를 그대로 따랐어요. 이 문서는 비어 있던 메시지 내용(JSON)을 채운 것이에요.
> Nats v2에 없던 것은 **[새 제안]** 으로 표시했어요.

로버, 터틀봇, 보관함, 키오스크, 매장 화면은 서로 직접 말하지 않아요. 모두 서버와만 NATS로 메시지를 주고받아요.

```mermaid
flowchart LR
    KIOSK[키오스크] <--> SERVER[서버]
    STORE[매장 화면] <--> SERVER
    SERVER <--> ROVER[로버]
    SERVER <--> BOX[보관함]
    SERVER <--> TB[터틀봇]
```

## 1. 공통 규칙

### 이름

서브젝트(메시지 주소)는 `기기.종류.동작.목적`이에요. 목적은 같은 동작을 여러 용도로 쓸 때만 붙여요.

| 종류 | 뜻 | 보내는 쪽 |
|---|---|---|
| `cmd` | 시키는 일 | 서버 |
| `event` | 한 번 일어난 일 | 기기 |
| `status` | 계속 바뀌는 값 | 기기 |

로버의 모든 사건을 받으려면 `rover.event.>`를 구독해요. `rover.event.*`는 `rover.event.failed`는 받지만 `rover.event.arrived.pickup`은 못 받아요. NATS에서 `*`는 한 칸만 뜻하기 때문이에요.

### 공통 필드

| 필드 | 형식 | 들어가는 곳 | 설명 |
|---|---|---|---|
| `message_id` | 문자열 | `cmd`, `event` | 메시지마다 다른 값(UUID). 기기를 다시 켜도 겹치지 않아요 |
| `timestamp` | 문자열 | 전부 | 일이 일어난 시각. 예: `2027-01-05T14:25:00+09:00` |
| `order_id` | 문자열 또는 `null` | `cmd`, `event` | 주문 번호. 주문과 상관없으면 `null` |
| `robot_id` | 문자열 | 로버, 터틀봇 | `rover-01`, `turtlebot-01` |
| `device_id` | 문자열 | 보관함, 키오스크, 매장 화면 | `container-01`, `kiosk-01`, `store-01` **[새 제안]** |

- 값을 모르면 필드를 빼지 말고 `null`을 넣어요.
- 단위는 m, m/s, rad, rad/s, %(0~100), V예요. 로버의 `heading`만 도(0~360)예요.
- 모르는 필드가 오면 무시해요. 그래야 나중에 필드를 추가해도 다른 기기가 멈추지 않아요.

### 답장과 다시 보내기 **[새 제안]**

`cmd`와 `event`는 받은 쪽이 바로 답장해요. NATS의 request-reply 기능을 써요. `status`는 답장이 없어요.

```json
{"message_id": "받은 메시지의 message_id", "accepted": true, "reason": null}
```

- 답장은 "받았고, 하겠다"는 뜻이에요. 끝났다는 뜻이 아니에요. 끝나면 `event`가 따로 와요.
- 할 수 없으면 `"accepted": false`와 이유를 보내요. 이유: `busy`, `not_ready`, `low_battery`, `unknown_place`, `invalid`
- 2초 안에 답장이 없으면 **같은 `message_id`로** 다시 보내요.
- `cmd`는 3번까지 보내고, 그래도 답장이 없으면 서버가 운영자를 불러요.
- `event`는 답장을 받을 때까지 기기가 보관했다가 다시 보내요. 엘리베이터 안에서 통신이 끊겨도 도착 소식을 잃지 않아요.
- 받은 적 있는 `message_id`가 또 오면 **답장만 하고 다시 움직이지 않아요.** 보관함 문이 두 번 움직이는 일을 막아요.

## 2. 배달 한 번의 순서

번호는 Nats v2와 같아요.

| 번호 | 내용 | 서브젝트 | 방향 | 내용 형식 |
|---|---|---|---|---|
| 1 | 주문 | `kiosk.event.ordered` | 키오스크 → 서버 | [주문](#주문) |
| 2 | 새 주문 표시 | `store.cmd.show_order` | 서버 → 매장 화면 | [주문](#주문) |
| 3 | 수락 | `store.event.accepted` | 매장 화면 → 서버 | 공통 필드만 |
| 4 | 매장으로 출발 | `rover.cmd.move.pickup` | 서버 → 로버 | [이동](#이동과-도착) |
| 5 | 매장 도착 | `rover.event.arrived.pickup` | 로버 → 서버 | [도착](#이동과-도착) |
| 6 | 음식 준비 완료 | `store.event.food_ready` | 매장 화면 → 서버 | 공통 필드만 |
| 7 | 보관함으로 배달 | `rover.cmd.move.delivery` | 서버 → 로버 | [이동](#이동과-도착) |
| 8 | 매장에서 출발함 | `rover.event.departed.delivery` | 로버 → 서버 | [도착](#이동과-도착) |
| 9 | 로버 위치 (계속) | `rover.status.location` | 로버 → 서버 | [로버 상태](#로버-상태) |
| 10 | 보관함 준비 | `container.cmd.prepare` | 서버 → 보관함 | 공통 필드만 |
| 11 | 1층에서 대기 | `turtlebot.cmd.move.standby` | 서버 → 터틀봇 | [이동](#이동과-도착) |
| 11 다음 | 대기 위치 도착 | `turtlebot.event.arrived.standby` | 터틀봇 → 서버 | [도착](#이동과-도착) |
| 12 | 로버가 보관함 도착 | `rover.event.arrived.delivery` | 로버 → 서버 | [도착](#이동과-도착) |
| 13 | 열기 (넣기) | `container.cmd.open.load` | 서버 → 보관함 | 공통 필드만 |
| 14 | 열림 (넣기) | `container.event.opened.load` | 보관함 → 서버 | [보관함 문](#보관함-문) |
| 14 다음 | 음식 넣기 완료 | `container.event.loaded` | 보관함 → 서버 | 공통 필드만 |
| 15 | 닫기 (넣기) | `container.cmd.close.load` | 서버 → 보관함 | 공통 필드만 |
| 16 | 닫힘 (넣기) | `container.event.closed.load` | 보관함 → 서버 | [보관함 문](#보관함-문) |
| 17 | 로버 복귀 | `rover.cmd.move.return` | 서버 → 로버 | [이동](#이동과-도착) |
| 18 | 로버 복귀 완료 | `rover.event.arrived.return` | 로버 → 서버 | [도착](#이동과-도착) |
| 19 | 터틀봇을 보관함 앞으로 | `turtlebot.cmd.move.pickup` | 서버 → 터틀봇 | [이동](#이동과-도착) |
| 20 | 터틀봇이 보관함 도착 | `turtlebot.event.arrived.pickup` | 터틀봇 → 서버 | [도착](#이동과-도착) |
| 21 | 열기 (꺼내기) | `container.cmd.open.unload` | 서버 → 보관함 | 공통 필드만 |
| 22 | 열림 (꺼내기) | `container.event.opened.unload` | 보관함 → 서버 | [보관함 문](#보관함-문) |
| 22 다음 | 음식 꺼내기 완료 | `container.event.unloaded` | 보관함 → 서버 | 공통 필드만 |
| 23 | 닫기 (꺼내기) | `container.cmd.close.unload` | 서버 → 보관함 | 공통 필드만 |
| 24 | 닫힘 (꺼내기) | `container.event.closed.unload` | 보관함 → 서버 | [보관함 문](#보관함-문) |
| 25 | 6층 키오스크로 배달 | `turtlebot.cmd.move.delivery` | 서버 → 터틀봇 | [이동](#이동과-도착) |
| 26 | 키오스크 도착 | `turtlebot.event.arrived.delivery` | 터틀봇 → 서버 | [도착](#이동과-도착) |
| 27 | 수령 확인 | `kiosk.event.picked_up` | 키오스크 → 서버 | 공통 필드만 |
| 28 | 배송 완료 표시 | `kiosk.cmd.show_delivered` | 서버 → 키오스크 | 공통 필드만 |
| 29 | 터틀봇 복귀 | `turtlebot.cmd.move.return` | 서버 → 터틀봇 | [이동](#이동과-도착) |
| 30 | 터틀봇 복귀 완료 | `turtlebot.event.arrived.return` | 터틀봇 → 서버 | [도착](#이동과-도착) |

서버는 로버가 비켜난 뒤에 터틀봇을 보관함 앞으로 보내요. 그래서 19번은 16번과 18번이 모두 끝난 다음이에요. **[새 제안]**

## 3. 언제든 오갈 수 있는 메시지

| 내용 | 서브젝트 | 방향 | 내용 형식 |
|---|---|---|---|
| 실패 | `rover.event.failed`, `turtlebot.event.failed`, `container.event.failed` | 기기 → 서버 | [실패](#실패) |
| 정지 | `rover.cmd.stop`, `turtlebot.cmd.stop` | 서버 → 로봇 | [정지](#정지) |
| 터틀봇 상태 | `turtlebot.status.telemetry` | 터틀봇 → 서버 | [터틀봇 상태](#터틀봇-상태) |
| 보관함 상태 **[새 제안]** | `container.status.state` | 보관함 → 서버 | [보관함 상태](#보관함-상태) |
| 주문 취소 **[새 제안]** | `kiosk.event.canceled` | 키오스크 → 서버 | 공통 필드만. 매장이 수락하기 전까지만 가능해요 |
| 매장 거절 **[새 제안]** | `store.event.rejected` | 매장 화면 → 서버 | 공통 필드와 `reason` |
| 주문 실패 표시 **[새 제안]** | `kiosk.cmd.show_failed` | 서버 → 키오스크 | 공통 필드와 `reason` |

## 4. 메시지 내용

"공통 필드만"이라고 적힌 메시지는 이렇게 생겼어요.

```json
{
  "message_id": "0b1f6c1e-6a0e-4a53-9c55-0f6a8a1f2d10",
  "timestamp": "2027-01-05T14:25:00+09:00",
  "order_id": "order_001",
  "device_id": "container-01"
}
```

`cmd`에서 `robot_id`와 `device_id`는 명령을 **받을** 기기예요. `event`와 `status`에서는 **보낸** 기기예요.

### 주문

```json
{
  "message_id": "5f0c0a52-3a0b-4b58-8b0e-3f8f0f9a7c01",
  "timestamp": "2027-01-05T14:20:00+09:00",
  "order_id": "order_001",
  "device_id": "kiosk-01",
  "items": [
    {
      "menu_id": "caffe_latte",
      "name": "카페 라떼",
      "quantity": 2,
      "options": {"size": "medium", "temp": "iced", "milk": "oat", "shots": "two"},
      "unit_price": 5000
    }
  ],
  "total_price": 10000
}
```

- 가격은 원이고 정수예요. 예시의 메뉴와 가격은 임의로 적은 값이에요.
- `order_id`는 키오스크가 만들어요. 같은 주문을 다시 보내도 번호가 같아요. **[새 제안]**
- 이름, 전화번호, PIN은 넣지 않아요.

### 이동과 도착

이동(`cmd.move`), 도착(`event.arrived`), 출발함(`event.departed`)은 형식이 같아요.

```json
{
  "message_id": "c5a0c8f4-0a57-4b0d-8f6e-6f5f3b1f9e22",
  "timestamp": "2027-01-05T14:30:00+09:00",
  "order_id": "order_001",
  "robot_id": "turtlebot-01",
  "place": "container"
}
```

`place`에는 좌표가 아니라 장소 이름을 넣어요. 실제 좌표는 각 로봇이 갖고 있어요. 출발함에서는 떠난 장소예요.

| `place` | 장소 | 로버 | 터틀봇 |
|---|---|---|---|
| `store` | 매장 | `pickup` | |
| `container` | 1층 정문 보관함 앞 | `delivery` | `pickup` |
| `container_wait` | 보관함 옆 대기 위치 | | `standby` |
| `kiosk_6f` | 6층 키오스크 | | `delivery` |
| `home` | 로봇의 대기 장소 | `return` | `return` |

터틀봇은 `kiosk_6f` 명령 하나로 엘리베이터를 타고 내리는 것까지 혼자 해요. 엘리베이터 안에서는 서버와 통신이 끊길 수 있기 때문이에요.

### 보관함 문

열림(`opened`)과 닫힘(`closed`)은 공통 필드만 보내요.

**지금은 문이 실제로 열렸는지 알 수 없어요.** SG90 서보에는 위치 센서가 없어서, `opened`는 "여는 동작을 마쳤다"는 뜻이에요. 문 센서를 달면 `"verified": true`를 추가해요.

### 실패

```json
{
  "message_id": "9f2b7c36-51c3-4d2c-a0a5-4a1f0d7c8e33",
  "timestamp": "2027-01-05T14:33:00+09:00",
  "order_id": "order_001",
  "robot_id": "turtlebot-01",
  "purpose": "delivery",
  "reason": "path_blocked",
  "detail": "엘리베이터 앞에서 3분 동안 길이 막혀 있었어요"
}
```

- `purpose`는 하던 일이에요. `pickup`, `delivery`, `return`, `standby`, `load`, `unload` 중 하나이고, 하던 일이 없으면 `null`이에요.
- 프로그램은 `reason`만 보고 판단해요. `detail`은 사람이 읽는 설명이에요.

| `reason` | 뜻 | 보내는 기기 |
|---|---|---|
| `path_blocked` | 길이 막혀서 기다려도 못 감 | 로버, 터틀봇 |
| `position_lost` | 지금 위치를 모름 (GPS, 지도) | 로버, 터틀봇 |
| `stuck` | 바퀴를 돌려도 움직이지 않음, 넘어짐 | 로버, 터틀봇 |
| `low_battery` | 배터리가 부족해 그 자리에 멈춤 | 로버, 터틀봇 |
| `elevator_failed` | 엘리베이터에 타거나 내리지 못함 | 터틀봇 |
| `door_error` | 문을 열거나 닫지 못함 | 보관함 |
| `hardware_error` | 센서, 모터, 카메라 고장 | 전부 |

실패하면 로봇은 그 자리에 멈추고, 서버가 운영자를 불러요.

### 정지

```json
{
  "message_id": "1d8e4b7a-2f61-4c0b-b9d4-7e2a5c6f0b44",
  "timestamp": "2027-01-05T14:34:00+09:00",
  "order_id": null,
  "robot_id": "rover-01",
  "reason": "operator"
}
```

- **정지는 서버가 로봇을 멈추는 명령이에요.** 로봇이 혼자 못 움직이게 된 것은 정지가 아니라 [실패](#실패)예요.
- 로봇은 다른 일을 하던 중이어도 바로 멈춰요. 다시 움직이려면 새 이동 명령이 필요해요.
- **이 메시지만 믿으면 안 돼요.** 통신이 끊기면 정지 명령도 오지 않아요. 로봇은 통신이 끊기면 스스로 멈춰야 하고, 시험할 때는 사람이 옆에 있어야 해요. 예외는 엘리베이터 안의 터틀봇이에요.

### 터틀봇 상태

지금 `delivery_core`가 만드는 JSON과 같아요. 3초마다 보내요.

```json
{
  "robot_id": "turtlebot-01",
  "timestamp": "2027-01-05T14:30:03+09:00",
  "battery": {"percentage": 78.5, "voltage": 11.9},
  "pose": {"x": 1.2, "y": 3.4, "yaw": 0.5},
  "velocity": {"linear": 0.1, "angular": 0.0},
  "state": "MOVING"
}
```

`state`는 `INIT`, `IDLE`, `MAPPING`, `MOVING`, `ERROR` 중 하나예요.

### 로버 상태

**[새 제안]** 터틀봇과 같은 모양이고, `pose` 대신 `gps`를 써요. 3초마다 보내요.

```json
{
  "robot_id": "rover-01",
  "timestamp": "2027-01-05T14:30:03+09:00",
  "battery": {"percentage": 87, "voltage": null},
  "gps": {"latitude": 37.5, "longitude": 127.0, "heading": 128},
  "state": "MOVING"
}
```

- 로버 SDK의 `/data`에서 `battery`, `latitude`, `longitude`, `orientation`을 가져와요.
- GPS가 안 잡히면 `gps`는 `null`이에요. SDK는 실내에서 위도와 경도를 `1000`으로 주니 그대로 보내지 않아요.
- `timestamp`는 SDK가 준 센서 시각이에요. 센서값이 멈추면 서버가 바로 알 수 있어요.
- `state`는 `INIT`, `IDLE`, `MOVING`, `MANUAL`(사람이 운전), `ERROR` 중 하나로 제안해요.

### 보관함 상태

**[새 제안]** 바뀔 때마다, 그리고 10초마다 보내요. 통신이 돌아온 뒤 서버와 보관함의 상태를 맞추는 데 써요.

```json
{
  "device_id": "container-01",
  "timestamp": "2027-01-05T14:31:00+09:00",
  "order_id": "order_001",
  "state": "STORED"
}
```

`state`는 `EMPTY`(비어 있음), `RESERVED`(준비됨), `LOADING`(넣는 중), `STORED`(보관 중), `UNLOADING`(꺼내는 중), `ERROR` 중 하나예요.

## 5. 지금 코드와 다른 점

| 기기 | 지금 | 이 약속에 맞추려면 |
|---|---|---|
| 터틀봇 | 상태 JSON을 화면이나 파일로만 내보내요 | NATS 연결, `cmd` 받기, `event` 보내기 |
| 로버 | NATS 코드가 없어요. 12월 시험에서는 MQTT와 `rover_id`를 썼어요 | NATS로 바꾸고 `robot_id`로 통일. GPS 지점도 파일이 아니라 `place`로 받기 |
| 보관함 | 사람이 시리얼 모니터에 `OPEN`, `CLOSE`를 입력해요 | UNO Q의 Python 앱이 NATS를 받아 서보 쪽에 전달하기 |
| 키오스크, 매장 화면 | 이 저장소에 코드가 없어요 | 담당자 확인 필요 |

## 6. 팀이 정해야 할 것

- [ ] 답장과 다시 보내기 규칙(2초, 3번)을 쓸까요?
- [ ] 음식을 넣고 꺼낸 것을 어떻게 알까요? 센서가 없으면 운영자 버튼으로 시작할 수 있어요.
- [ ] 수령 확인은 어느 기기에서 할까요? 터틀봇의 픽셀폰에서 PIN을 받는다면 27번을 보내는 기기가 바뀌어요.
- [ ] 통신이 돌아오면 자동으로 다시 움직일까요, 운영자가 확인한 뒤 움직일까요? 정책 표는 자동 재개인데, 댓글에는 운영자 확인 의견도 있어요.
- [ ] 서버가 꺼지면 로봇은 하던 일을 끝낼까요, 바로 멈출까요?
- [ ] 로버와 터틀봇의 대기 장소(`home`)는 어디인가요?
- [ ] 터틀봇 배터리 `percentage`가 실물에서 0~100으로 나오나요?

## 7. 바꾸는 방법

1. 이 문서를 고치는 PR을 올려요.
2. 그 메시지를 보내는 쪽과 받는 쪽 담당자에게 알리고 확인을 받아요.
3. 문서를 합친 뒤에 코드를 고쳐요.
