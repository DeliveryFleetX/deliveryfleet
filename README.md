# deliveryfleet

터틀봇과 로버, 보관함, 키오스크 서버로 배달 로봇 시스템을 만드는 저장소예요.

## 폴더 구성

| 폴더 | 내용 | 시작하기 |
|---|---|---|
| `turtlebot/` | TurtleBot3 실행, SLAM, 자율주행 (ROS 2 Jazzy) | [turtlebot/README.md](turtlebot/README.md) |
| `rover/` | Earth Rover Mini+의 컨트롤러 운전, GPS 지점 주행, GeNIE 경로 계획 | [rover/README.md](rover/README.md) |
| `firmware/` | Arduino UNO Q로 보관함 서보모터(SG90) 제어 | [SG90 시험 앱](firmware/container-sg90_servo-test/README.md) |
| `kiosk-server/` | 키오스크 서버 (아직 코드가 없어요) | |
| `docs/` | 설치 방법과 장비 문서 | [터틀봇 설치](docs/setup/turtlebot.md), [장비](docs/devices.md) |
| `shared/` | 여러 팀이 함께 쓰는 파일 | |

## 저장소 받기

로버 폴더는 다른 저장소 두 개를 서브모듈로 써요. 처음 받을 때 함께 받아요.

```bash
git clone --recurse-submodules https://github.com/DeliveryFleetX/deliveryfleet.git
```

이미 받았다면 저장소 폴더에서 아래 명령을 실행해요.

```bash
git submodule update --init
```

## 로버

| 경로 | 내용 |
|---|---|
| `rover/controller/` | Xbox 컨트롤러로 로버를 운전하는 프로그램. 실행 방법은 [rover/README.md](rover/README.md)에 있어요 |
| [`rover/autonomy/gps_to_commands.py`](rover/autonomy/gps_to_commands.py) | GPS 지점을 따라 멈추고, 보고, 조금씩 움직이는 주행 프로그램 |
| [`rover/autonomy/genie_mlx/`](rover/autonomy/genie_mlx/README.md) | Apple GPU에서 돌리는 GeNIE 모델. 설치 방법과 가중치 안내가 있어요 |
| `rover/my-earth-rovers/` | 로버와 통신하는 SDK 서버 (서브모듈) |
| `rover/GENIE-SAMTP/` | GeNIE 원본 코드 (서브모듈) |
| `rover/archive/` | 지금은 쓰지 않는 이전 프로그램 |

`gps_to_commands.py`는 가상 로버로만 시험했고, 실제 로버 주행은 아직 확인하지 않았어요. 실행 방법은 파일 맨 위에 있어요.

## 함께 작업하기

모든 변경은 PR로 올려요. 담당 폴더, PR을 합치는 방법, 설정 파일을 바꾸는 방법은 [GitHub 협업 규칙](policy.md)에 있어요.

## 🔖 Citation

This project uses [GENIE-SAMTP](https://github.com/jiaming-ai/GENIE-SAMTP) for rover path planning. If you use **SAM-TP** or the **GeNIE system** in your research, please cite the authors' paper:

**[GeNIE: A Generalizable Navigation System for In-the-Wild Environments](https://arxiv.org/abs/2506.17960)**
Jiaming Wang\*, Diwen Liu\*, Jizhuo Chen\*, Jiaxuan Da, Nuowen Qian, Tram Minh Man, Harold Soh

```bibtex
@article{wang2024genie,
  title={GeNIE: A Generalizable Navigation System for In-the-Wild Environments},
  author={Wang, Jiaming and Liu, Diwen and Chen, Jizhuo and Da, Jiaxuan and Qian, Nuowen and Man, Tram Minh and Soh, Harold},
  journal={arXiv preprint arXiv:2506.17960},
  year={2024}
}
```
