# 라스트 벨

금색 트렁크의 복서가 먼저 거리를 좁힌다. 청록 복서가 팔을 뻗자 상대가 몸을 낮추고, 몸통 쪽 반격에 이어 높은 훅과 짧은 어퍼컷이 오간다. 두 선수는 발을 나눠 디디며 처음 거리로 돌아간다.

![두 복서가 공방을 주고받는 36프레임 루프](assets/boxing.gif)

## 게임에 넣기

모든 시트는 **1536×864 PNG**다. 256×144셀을 왼쪽 위부터 오른쪽으로 6열, 위에서 아래로 6행 읽는다. 0번부터 35번까지 각 프레임에 [재생 정보](assets/animation.json)의 `duration_ms`를 적용하면 한 주기가 2.89초다. 게임에는 원본 해상도를 사용하고 확대 표시에는 최근접 이웃 보간을 적용한다.

| 필요한 그림 | 파일 |
| --- | --- |
| 링과 두 선수, 충돌 효과까지 합성된 장면 | [완성 시트](assets/scene-sheet.png) |
| 배경 없이 함께 움직이는 두 선수 | [투명 듀오 시트](assets/duo.png) |
| 개별 선수 | [코랄 글러브 · 왼쪽](assets/left.png) · [청록 글러브 · 오른쪽](assets/right.png) |
| 발 그림자가 있는 링과 관중, 투명 효과 레이어 | [링](assets/arena-sheet.png) · [효과](assets/effects-sheet.png) |

모든 레이어의 원점은 프레임 왼쪽 위다. 직접 합성할 때는 링 위에 `frames[i].order`의 첫 번째 선수와 두 번째 선수를 차례로 그리고, 마지막에 효과를 얹는다. 두 선수만 필요하면 투명 듀오 시트를 그대로 쓸 수 있다.

## 동작과 픽셀 검수

앞발과 뒷발을 몸통과 독립적으로 배치했다. 발을 딛는 구간 105곳에서 실제 밑창의 픽셀을 다시 측정한 결과 최대 미끄러짐은 0셀이었다. 두 선수의 머리 모양과 허리 표식을 전 프레임에서 확인했다. 공방의 네 접촉 프레임은 6·16·23·28번이다. 몸통 접촉에는 두 레이어가 일부 겹친다. 각 프레임의 레이어를 다시 합성해 3배 GIF의 모든 픽셀과 재생 시간을 대조했다. [검증 결과](assets/verification.json) · [파일 해시](assets/files.json)

| 23번 프레임 · 256×144셀을 3배 확대 | 같은 PNG의 검사기 오버레이 |
| --- | --- |
| ![대표 장면](assets/poster.png) | ![3픽셀 간격의 실제 격자](assets/audit/grid_overlay.png) |

초안에서는 16번 프레임에서 청록 복서의 허리 표식을 팔이 가렸다. 해당 자세에서도 문양을 읽을 수 있게 수정했고, 다리를 더 잘 읽을 수 있게 상체의 높이와 부츠·종아리 윤곽을 다듬었다. 배경의 우승 문양을 트러스 쪽으로 올리고 접촉 뒤 남는 빛 조각도 줄여 머리 윤곽을 살렸다. 시각 검수는 최종 내보내기와 같은 프레임을 기준으로 했다. [초안 검사](review/first-verification.json) · [초안 16번 프레임](review/first-frame-16.png) · [자세 전후 비교](review/stance-comparison.png) · [배경 문양 수정 전](review/crest-before.png) · [의도적 결함 9종 검사](review/negative-controls.json)

## 재생성

Pixelwright 저장소 루트 또는 배포 ZIP의 `last-bell` 폴더에서 실행한다. Python 3.12 이상과 `pixelwright/requirements.txt`의 의존성이 필요하다. 생성 명령은 새 디렉터리를 사용한다.

```sh
python tools/boxing_exchange/build.py --out-dir runs/last-bell-01
python tools/boxing_exchange/verify.py runs/last-bell-01
```
