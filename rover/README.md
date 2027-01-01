# Rover

Earth Rover Mini+를 컨트롤러로 직접 운전하거나, GPS 지점을 따라 GeNIE로 주행해요.

| 경로 | 내용 |
|---|---|
| `controller/` | 사람이 운전하는 C++ 프로그램. `connect`는 로버에 연결하고, `gamepad`는 Xbox 컨트롤러로 운전해요. 둘이 함께 쓰는 서버 통신 코드는 `rover.h`에 있어요 |
| `autonomy/` | GPS 주행 프로그램 `gps_to_commands.py`와 [GeNIE 모델](autonomy/genie_mlx/README.md) |
| `my-earth-rovers/` | 로버와 통신하는 SDK 서버 (서브모듈) |
| `GENIE-SAMTP/` | GeNIE 원본 코드 (서브모듈) |
| `archive/` | 지금은 쓰지 않는 이전 프로그램 |
| `build/` | `make`로 만든 실행 파일. git에는 올리지 않아요 |

모든 명령은 이 `rover` 폴더에서 실행해요.

## 컨트롤러로 운전하기

```sh
brew install sdl3     # 처음 한 번
make
./build/connect       # 로버에 연결하고 대시보드를 열어요
./build/gamepad       # 다른 터미널에서 실행해요
```

RT를 누른 채 왼쪽 스틱을 움직이면 달리고, RT를 놓으면 멈춰요. A는 램프를 켜고 꺼요.
장애물을 확인하지 않으니 운전하는 사람이 로버를 계속 보고 있어야 해요.

## GPS 지점으로 주행하기

[GeNIE 모델 안내](autonomy/genie_mlx/README.md)대로 설치한 뒤 실행해요. 설정값과 옵션은 파일 맨 위에 있어요.

```sh
.venv/bin/python autonomy/gps_to_commands.py
```

## 새 코드를 넣을 곳

- 다른 입력 장치는 `controller/이름.cpp`로 추가하고 `Makefile`의 `all`에 넣어요.
- 주행 판단과 경로 계획은 `autonomy/`에 넣어요.
