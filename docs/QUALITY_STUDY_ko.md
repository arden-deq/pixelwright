# 픽셀 규격, 복합 구도, 보행 스프라이트 검증

2026년 12월 1일, 시드 `20261201`로 규격 32개, 레이어 장면 3종, 배달부 보행 8프레임을 생성했다. 같은 실험을 빈 디렉터리에서 다시 실행했을 때 규격 증거 ZIP, 세 장면의 최종 PNG, 보행 시트와 GIF가 각각 바이트 단위로 일치했다. 별도 시드의 결과는 아래에 구분했다. [통합 재검증 결과](examples/quality-study/verification.json) · [실행 순서와 시각](examples/quality-study/pipeline.jsonl) · [파일별 SHA-256](examples/quality-study/files.json)

## 픽셀 규격

| 시드 | 생성한 규격 | 저장 PNG 검사 횟수 | 검출 후 원래 규격으로 재생성 | 보이지 않는 RGB 변경을 허용한 대조군 |
| --- | ---: | ---: | ---: | ---: |
| [20261201](examples/quality-study/contracts/contracts.json) | 32 | 93 | 29/29 | 3/3 |
| [7331](examples/quality-study/development/contract-stress/contracts.json) | 128 | 372 | 116/116 | 12/12 |

먼저 논리 해상도, 정수 배율, 허용 RGBA 팔레트와 알파 정책을 고정했다. 공개 빌더와 검사기를 실행한 다음 독립 판독기가 실제 PNG를 열어 색과 셀 내부를 다시 계산했다. 시험에는 가로·세로 1셀짜리 이미지, 직사각형 캔버스, 2·3·4·5·7·8·11배 확대, 크롭, 가로세로 배율 불일치, 셀 안 색 분할, 색 수 초과, 부분 투명과 숨겨진 RGB가 들어간다. 양성 대조군은 검사기가 `visible` 정책에서 허용되는 변경을 통과시키는지 확인한다. 145건의 주입 결함은 전부 예상한 이유로 실패했고, 수정 후 원래와 같은 PNG를 만들었다. [사례별 규격과 판정](examples/quality-study/contracts/cases.jsonl) · [진단과 재검사 기록](examples/quality-study/contracts/events.jsonl)

## 격자선

청록 단색 70×10셀을 2배 확대한 검사에서, 이전 검사기도 2,100개 경계 픽셀에 선을 그렸다. 하지만 선과 원화의 색이 같아서 합성 결과에서는 2,100개 모두 보이지 않았다. 수정 후 같은 이미지에서 2,100개 모두 구별되며 경계 밖의 픽셀 변화는 0개였다. 전체 오버레이는 원본 좌표를 그대로 사용한다. `grid_detail.png`는 선택한 셀 사이와 바깥에 여백을 넣어 마지막 셀의 가장자리와 내부 색을 함께 보여준다. 작은 미리보기에서 촘촘한 선을 읽기 어려울 때 이 파일을 확인할 수 있다. [전후 원본과 재현 코드](examples/quality-study/development/grid/README.md)

## 복합 장면

하늘, 지형, 구조물, 주 피사체, 전경을 따로 그린 뒤 합성했다. 각 레이어와 최종 PNG의 픽셀 규격을 검사하고, 완성된 그림에서 표식, 접점, 피사체 노출 면적, 보이는 깊이층, 전경 겹침과 달 주변의 간격을 쟀다. 아래 세 장면 모두 실제 사용색은 15개다. 시각 검수 의견은 확인한 원본의 크기와 RGBA 해시에 연결했다. [구도별 판정](examples/quality-study/scenes/scenes.json) · [시각 검수](examples/quality-study/scene-reviews.json)

| 장면 | 논리 크기 · 배율 | 첫 시안에서 발견하고 수정한 문제 | 최종 원본과 검사기 출력 |
| --- | --- | --- | --- |
| 철교의 열차 | 120×76 · 4배 | 전경 나무가 열차를 가렸다. 위치를 바꾸자 노출 면적이 82.3%에서 100%로 늘었다. | [원본](examples/quality-study/scenes/viaduct/attempt-2/audit/rendered.png) · [전체 격자](examples/quality-study/scenes/viaduct/attempt-2/audit/final/grid_overlay.png) · [확대 격자](examples/quality-study/scenes/viaduct/attempt-2/audit/final/grid_detail.png) |
| 절벽의 전파 망원경 | 152×92 · 3배 | 달과 나무 꼭대기가 닿아 보였다. 둘 사이를 벌려 달 중심에서 전경까지 거리를 5.4셀에서 13셀로 늘렸다. | [원본](examples/quality-study/scenes/observatory/attempt-2/audit/rendered.png) · [전체 격자](examples/quality-study/scenes/observatory/attempt-2/audit/final/grid_overlay.png) · [확대 격자](examples/quality-study/scenes/observatory/attempt-2/audit/final/grid_detail.png) |
| 항구의 비행선 | 128×84 · 5배 | 크레인이 비행선 문양을 가렸다. 크레인을 옮겨 선체 노출 면적을 85.9%에서 100%로 회복했다. | [원본](examples/quality-study/scenes/harbor/attempt-2/audit/rendered.png) · [전체 격자](examples/quality-study/scenes/harbor/attempt-2/audit/final/grid_overlay.png) · [확대 격자](examples/quality-study/scenes/harbor/attempt-2/audit/final/grid_detail.png) |

| 최종 항구 장면 | 동일 PNG의 전체 격자 |
| --- | --- |
| ![항구에서 계류 중인 비행선](examples/quality-study/scenes/harbor/attempt-2/audit/rendered.png) | ![항구 장면 128×84셀의 전체 경계](examples/quality-study/scenes/harbor/attempt-2/audit/final/grid_overlay.png) |

세 장면마다 주 피사체를 숨기는 경우와 접점을 한 셀 지우는 경우도 만들었다. 6개 대조군 모두 PNG 규격을 통과했으나 구도 검사에서 의도한 원인으로 거절됐다. 별도로 시드 18개의 PNG를 검수하다가 달과 비행선 꼬리가 겹치는 두 사례를 발견했다. 달에서 주 피사체까지의 거리도 측정하고, 이러한 배치는 브리프를 확정하기 전에 바로잡도록 수정했다. 같은 54개를 다시 생성한 결과 첫 시도 18개, 두 번째 시도 35개, 세 번째 시도 1개가 통과했다. 저장된 일반 후보 91개와 대조군 108개의 레이어를 다시 합성해 판정을 확인했다. [추가 시드, 전후 사례와 그림](examples/quality-study/development/scene-stress/README.ko.md)

메모리에서 계산한 별도 배치 실험은 시드 4,096개 × 세 장면으로 진행했다. 12,288개 중 3,918개는 첫 배치, 7,503개는 두 번째, 867개는 세 번째에서 일곱 가지 구도 조건을 만족했다. 선택한 시도 7개를 실제 PNG 파이프라인으로 생성해 수치를 대조했다. 이 집계가 다루는 범위는 세 가지 장면에서 무작위로 선택한 배치·팔레트·크기다. 육안 평가는 별도로 연 PNG에 한정했다. [집계](examples/quality-study/development/layout-stress/compact.json) · [디스크 검사와 대조](examples/quality-study/development/layout-stress/comparison.json) · [전체 배치 기록](examples/quality-study/development/layout-stress/cases.jsonl.gz)

## 캐릭터 보행

게임에 쓸 시트는 투명 배경의 256×128 PNG다. 64×64셀짜리 8프레임을 4열 2행에 배치했다. 검사본은 4배, 재생은 프레임당 100ms, 한 주기는 800ms다. 29개 가시색을 사용했다. [네이티브 시트](examples/quality-study/sprite/redraw/audit/walk/native.png) · [개별 프레임](examples/quality-study/sprite/redraw/audit/walk/frames/) · [고정 규격과 접지 구간](examples/quality-study/sprite/frozen/contract.json)

![깃털 모자를 쓴 지도 배달부의 한 걸음](examples/quality-study/sprite/redraw/audit/walk/pixel-audit/animations/walk.gif)

| 최종 8프레임 시트 | 동일 시트의 전체 격자 |
| --- | --- |
| ![배달부 보행 시트](examples/quality-study/sprite/redraw/audit/walk/rendered.png) | ![보행 시트의 4픽셀 간격 전체 격자](examples/quality-study/sprite/redraw/audit/walk/pixel-audit/sheet/grid_overlay.png) |

- 0부터 세는 좌표에서 실루엣 바닥은 전 프레임 59행이다. 캐릭터가 프레임당 3셀 전진하는 설정에서 지지발의 발끝에 이동량을 더해 세계 좌표를 계산했다. 앞발은 프레임 0~4, 뒷발은 4~7 및 다음 0에서 미끄러짐 0셀이다.
- 눈·코와 나침반 바늘의 5×5셀 무늬를 기준 시안과 비교해 전 프레임에서 정확히 일치했다. 밝은 깃털과 지도 두루마리가 작은 크기에서도 유지된다. 검은 배경에서는 다리가 겹칠 때 어두운 뒷신발의 윤곽이 약해진다.
- 초안의 프레임 2는 뒷신발 밑창 6셀 중 4셀이 가려졌다. 두 프레임의 보폭을 다시 그렸다. 검사기 자체도 손봤다. 몸통 무늬가 그대로인데 소매가 굽어 중심점이 이동하자 같은 무늬를 다르다고 판단하던 문제, 작은 배지의 색 위치를 바꿔도 통과하던 문제를 각각 재현해 수정했다.
- 별도 대조군에서 발끝을 이동하고 나침반 바늘을 뒤집었다. 원래 규격에서 지지발 미끄러짐, 바닥선 이탈, 표식 변화가 모두 검출됐다. 원본과 관측값을 다시 열어 초안 실패, 대조군 실패, 수정본 통과를 재현했다. [시도별 측정값](examples/quality-study/sprite/result.json) · [실패 당시의 원본과 검사 결과](examples/quality-study/development/sprite-registration/record.json) · [프레임·관측값 재검증](examples/quality-study/sprite/verification.json)

### 같은 캐릭터로 두 동작 만들기

깃발을 든 변형에서도 한 장의 기준 그림, 하나의 33색 팔레트, 하나의 규격으로 걷기와 제자리 신호 동작을 제작했다. 각 동작은 8프레임이다. 두 동작의 얼굴·나침반 무늬는 전부 일치했고, 지지 구간에서 양발의 미끄러짐은 0셀이었다. 신호 동작에서는 두 발이 멈춘 상태로 깃발 끝이 51행에서 27행까지 올라간다. 걷기 시트를 신호에 복사한 대조군은 접지·높이·이동량 검사를 통과하지 못했다. 신호만 다시 제작해 두 동작을 함께 검사했다. [걷기 GIF](examples/quality-study/development/courier-states/final/walk/pixel-audit/animations/walk.gif) · [신호 GIF](examples/quality-study/development/courier-states/final/signal/pixel-audit/animations/signal.gif) · [동작별 시트와 측정값](examples/quality-study/development/courier-states/result.json) · [실패와 수정 기록](examples/quality-study/development/courier-states/events.jsonl)

```sh
python tools/study_sprite_states.py --out-dir runs/courier-states-01
```

## 재현과 증거 확인

소스 체크아웃 또는 개발 키트에서 Python 3.12 이상과 프로젝트 의존성을 사용한다. 기준 실행 환경은 Python 3.12.7, Pillow 13.0.0, NumPy 2.5.4였다. 첫 명령은 새 폴더를 사용한다. 두 번째는 기존 결과를 읽고 기록 순서, 해시, 독립 판정, 재생성 결과를 확인한다. 세 번째는 이 문서와 함께 제공된 실행 기록을 다시 검증한다.

```sh
python tools/quality_study.py run --seed 20261201 --cases 32 --out-dir runs/study-01
python tools/quality_study.py verify --out-dir runs/study-01
python tools/quality_study.py verify --out-dir docs/examples/quality-study
```

종합 판정은 파일과 절차 재검증에 성공하고 최종 작품의 시각 검수도 완료되면 `pass`다. 새로운 시드의 작품이 시각 검수 기록에 없으면 `evidence_status: pass`와 함께 `status: review`를 출력하고 종료 코드 2를 반환한다. [미검수 시드의 실제 출력](examples/quality-study/development/review-status-control/verification.json)

논리 셀로 직접 그린 원본을 사용했다. 새로운 생성 모델, 임의의 캐릭터와 미검수 장면에는 해당 입력의 생성·관측·시각 검수를 다시 수행해야 한다. [고정된 입력과 실행 환경](examples/quality-study/plan.json)
