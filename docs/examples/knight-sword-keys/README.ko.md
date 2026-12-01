# 달빛 회랑의 기사 · 다섯 장 베기

![다섯 자세로 검을 들어 크게 휘두르고 회수하는 기사](review/transparent-swing.png)

한 동작을 **다섯 자세와 0.60초**에 담았다. 게임용 합성 시트는 1280×144픽셀이다. 왼쪽부터 256×144픽셀씩 읽으면 된다. 장면의 배경과 무관하게 쓸 수 있도록 기사와 검광을 투명 레이어로도 내보냈다. [검광 포함 투명 시트](assets/knight.png) · [기사만](assets/body.png) · [검광만](assets/fx.png) · [재생 시간표](assets/timing.json)

| 자세 | 표시 시간 | 화면에서 읽히는 변화 |
| --- | ---: | --- |
| 대기 | 170ms | 발을 벌리고 선 기사의 검이 앞쪽 대각선을 가리킨다. |
| 모으기 | 150ms | 무게가 낮아지고 검이 머리 뒤로 넘어가 긴 수평선을 만든다. |
| 머리 위로 베기 | 60ms | 두 손이 들리고 등 뒤에서 현재 칼끝까지 굵고 밝은 청록색 호가 열린다. |
| 내려베기 | 100ms | 앞쪽 무릎에 체중이 실린다. 가늘고 조각난 잔상이 낮은 칼끝까지 따라온다. |
| 회수 | 120ms | 상체가 일어서고 검이 낮은 수평으로 돌아온다. |

## 제작과 수정

기존 전신 원화 가운데 검의 방향, 무게중심, 팔과 몸통 사이의 빈 공간이 크게 달라지는 다섯 자세를 골랐다. 검과 장화를 포함한 원래 셀의 픽셀과 발 배치를 그대로 사용했다. 준비 자세를 길게 읽힌 뒤 가장 밝은 호는 60ms만 남도록 시간을 배분했다. [선택한 원화와 원본 해시](cut.json)

굵은 검광과 찢어지는 잔상은 각각 투명 원화로 생성했다. 두 원화의 획을 실제 칼끝 좌표에 맞춘 곡선에 배치하고 같은 9색으로 정리했다. 첫 시안에서는 획이 칼끝에서 살짝 떨어져 보여, 두 곡선의 종점을 옮겼다. 최종본에서는 양쪽 모두 검과 겹치는 한 픽셀을 검날이 덮는다. 접지 그림자는 기사의 발을 기준으로 합성했다. [검광 생성 요청](fx/generation.json) · [두 곡선과 색상](fx/paths.json) · [최종 레이어 검수](assets/verification.json)

## 재조립

저장소 루트에서 프로젝트 의존성이 설치된 Python으로 실행한다. 첫 명령으로 검광 원화를 네이티브 셀에 투영하고, 두 번째 명령으로 시트를 새 출력 디렉터리에 조립한다. 빌드가 저장된 PNG와 GIF를 다시 열어 프레임·팔레트·픽셀·표시 시간을 확인한다.

```sh
python -m tools.knight_sword_cels.project_fx docs/examples/knight-sword-keys/fx/paths.json docs/examples/knight-sword-keys/fx
python -m tools.knight_sword_cels.key_swing docs/examples/knight-sword-keys/cut.json runs/moonwatch-five
python -m tools.knight_sword_cels.verify_keys runs/moonwatch-five
```

[회랑에서 재생](assets/swing.gif) · [배경 포함 다섯 자세](assets/scene.png) · [재생본 작화 검수](review/visual.json) · [레이어·칼끝·불량 대조 검수](review/independent.json) · [대표 자세 픽셀 격자](assets/audit/grid_overlay.png) · [기준이 된 기사 전신 원화](../knight-sword-cels/README.ko.md)
