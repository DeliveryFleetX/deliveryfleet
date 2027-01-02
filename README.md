# deliveryfleet

터틀봇과 로버, 보관함, 키오스크 서버로 배달 로봇 시스템을 만드는 저장소예요.

## 폴더 구성

| 폴더 | 내용 | 시작하기 |
|---|---|---|
| `turtlebot/` | TurtleBot3 실행, SLAM, 자율주행 (ROS 2 Jazzy) | [turtlebot/README.md](turtlebot/README.md) |
| `rover/` | Earth Rover Mini+의 컨트롤러 운전, GPS 지점 주행, GeNIE 경로 계획 | [rover/README.md](rover/README.md) |
| `firmware/` | Arduino UNO Q로 보관함 서보모터(SG90) 제어 | [SG90 시험 앱](firmware/container-sg90_servo-test/README.md) |
| `voice-barista/` | 키오스크 서버 (아직 코드가 없어요) | |
| `server/` | 서버 (아직 코드가 없어요) | |
| `docs/` | 설치 방법과 장비 문서 | [터틀봇 설치](docs/setup/turtlebot.md), [장비](docs/devices.md) |
| `shared/` | 여러 팀이 함께 쓰는 파일 | |

## 저장소 받기

```bash
git clone https://github.com/DeliveryFleetX/deliveryfleet.git
```

## 로버

로버 코드는 비공개 저장소 [DeliveryFleetX/rover](https://github.com/DeliveryFleetX/rover)에서 개발하고 있어요. 어느 정도 완성되면 `rover/` 폴더에 다시 공개할 예정이에요.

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
