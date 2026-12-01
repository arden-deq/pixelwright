# Pixelwright

[English](README.md) · [한국어](README.ko.md) · 버전 0.7.0 · [Apache License 2.0](LICENSE)

**Pixelwright는 게임용 픽셀아트 스프라이트를 만들고, 저장된 PNG의 격자·팔레트·투명도를 검사합니다.** 전신 원화에서 캐릭터의 외형과 발 위치를 맞추고, 투명 시트와 프레임별 재생 시간을 내보냅니다. [액션 스프라이트 제작 스킬](pixelwright/references/action-sprites.md) · [게임 공통 규격](pixelwright/references/game.md)

## 액션 스프라이트 예제

### 라스트 벨 · 두 복서의 공방

![금색 트렁크와 청록 트렁크의 복서가 스트레이트와 훅을 주고받는 전신 작화판](docs/examples/boxing-redraw/assets/boxing.gif)

같은 두 선수를 한 셀에 함께 그려 글러브가 가드에 닿는 순간과 맞은 몸이 뒤로 밀리는 순간을 맞췄습니다. 접촉 직후 글러브가 너무 빨리 돌아오던 구간을 다시 그린 최종 **21프레임·1.44초** 버전입니다. 두 선수는 256×144픽셀 셀과 88색 팔레트를 공유하며, 게임용 시트에서는 링을 분리했습니다. [투명 시트](docs/examples/boxing-redraw/assets/fighters.png) · [수정 전후 비교](docs/examples/boxing-redraw/review/hook-revision.png) · [작화·검수 기록](docs/examples/boxing-redraw/README.ko.md)

### 달빛 회랑의 기사 · 다섯 자세로 베기

![기사가 검을 뒤로 모아 머리 위로 크게 베고 회수하는 배경 없는 다섯 프레임 애니메이션](docs/examples/knight-sword-keys/review/transparent-swing.png)

**대기 → 모으기 → 머리 위로 베기 → 내려베기 → 회수**를 다섯 전신 자세로 잡았습니다. 밝은 청록색 검광은 세 번째 장에서 60ms 동안 크게 열리고, 네 번째 장에서는 가는 잔상이 낮아진 칼끝까지 이어집니다. 한 주기는 **0.60초**, 투명 시트는 **256×144픽셀씩 5열**입니다. 배경은 장면 미리보기가 필요할 때만 따로 합성합니다. [검광 포함 투명 시트](docs/examples/knight-sword-keys/assets/knight.png) · [검광 레이어](docs/examples/knight-sword-keys/assets/fx.png) · [자세별 표시 시간](docs/examples/knight-sword-keys/assets/timing.json) · [작화·검수 기록](docs/examples/knight-sword-keys/README.ko.md)

## 이번에 추가한 검증

- **격자 표시**에서 모든 행과 열의 경계를 그립니다. 같은 색이 맞닿거나 화면에서 이미지가 작아질 때는 바깥 테두리까지 보이는 확대본으로 확인할 수 있습니다. [실제 격자 확대](docs/examples/knight/4px/grid_detail.png)
- **생성·수정·재검증**은 해상도·정수 배율·팔레트·투명도 조건을 시드로 바꿔 가며 실행합니다. 공개 실험에는 32개 픽셀 규격, 다층 장면 3종, 보행 8프레임의 원본·실패 원인·수정 결과가 남아 있습니다. [실험 기록과 재현 방법](docs/QUALITY_STUDY_ko.md)
- **액션 검수**는 저장된 재생본을 다시 열어 시트의 픽셀과 프레임별 시간을 대조합니다. 기사 예제에서는 발 기준점, 검날과 잔상이 만나는 위치, 효과가 비어야 하는 세 프레임까지 검사합니다. [기사 독립 검수 결과](docs/examples/knight-sword-keys/review/independent.json)

## 핵심 기능: 픽셀아트 검수

| 검사 | 확인하는 내용 |
| --- | --- |
| 이미지 크기·격자 | 논리 캔버스에 동일한 정수 배율을 곱한 크기인지, 원점 `(0, 0)`에서 격자가 맞는지 확인합니다. |
| 정사각형 셀 | 선언한 셀 내부의 모든 샘플이 정확히 같은 RGBA 값인지 검사합니다. |
| 팔레트 | 실제 가시 RGB 색상 수와 선택적으로 지정한 RGBA 팔레트를 검사합니다. |
| 투명도 | 알파 정책과 완전히 투명한 픽셀의 숨은 RGB 처리 규칙을 확인합니다. |
| 검사 근거 | JSON 보고서, 원본·프로필 해시, 격자 미리보기, 전체 불균일 셀 마스크를 남깁니다. |
| 일괄 검사·CI | 여러 PNG에 같은 프로필을 적용하고 통과·검사 실패·실행 오류를 종료 코드로 구분합니다. |

검사는 입력 원본을 보존합니다. 검사 전에 의도한 격자를 선언해야 합니다. 기술적 PASS는 그 규칙의 통과를 뜻하며, 실루엣·가독성·미적 품질은 별도로 검토합니다. 입력은 RGBA8로 읽을 수 있는 정적 PNG입니다. 형식 제한과 출력물은 [품질 규격](pixelwright/references/quality-contract.md)에 정리되어 있습니다.

## 바로 시작하기

**Python 3.12 이상**, Pillow, NumPy가 필요합니다. 저장소 루트에서 실행합니다.

```sh
git clone https://github.com/arden-deq/pixelwright.git
cd pixelwright
python -m venv .venv
```

가상 환경을 활성화합니다.

```sh
# macOS / Linux
source .venv/bin/activate
```

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

의존성을 설치하고 동봉한 기사 PNG를 검사합니다.

```sh
python -m pip install -r pixelwright/requirements.txt
python pixelwright/scripts/pixelwright.py inspect docs/examples/knight/4px/rendered.png --profile docs/examples/knight/4px/profile.json --out-dir runs/knight-4px-audit-v1
```

이미 존재하는 **1024×1536 PNG**를 **256×384 논리 캔버스·4배 배율**, 가시 색상 31개와 투명색 조건으로 검사합니다. 이미지를 새로 생성하거나 보정하지 않습니다. 출력 폴더의 `report.json`과 `grid_overlay.png`를 원본 PNG와 함께 확인합니다. 출력 폴더는 새 폴더이거나 비어 있어야 하며, 재실행할 때는 다른 이름을 사용합니다.

## 지정한 팔레트로 사진 픽셀화하기

![왼쪽은 NASA 우주비행사 원본 사진, 오른쪽은 같은 사진을 64×64 격자로 변환한 결과](docs/images/photo-pixelation.png)

왼쪽의 512×512 사진을 8×8픽셀씩 나눠 오른쪽처럼 4,096개의 단색 셀로 바꿨습니다. 각 셀의 평균 RGB와 가장 가까운 팔레트 색을 고릅니다. 저장된 결과에는 예시 팔레트의 16색이 모두 쓰였고, 팔레트 밖의 픽셀은 0개였습니다. [NASA 원본 사진](https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/data/astronaut.png) · [예시 팔레트](pixelwright/examples/photo-palette.json)

```sh
python pixelwright/scripts/pixelwright.py pixelate photo.jpg --cell-size 8 --palette pixelwright/examples/photo-palette.json --out-dir runs/photo-8px
```

`native.png`에는 셀 하나가 한 픽셀로 저장되고, `rendered.png`에는 정수 배율로 확대한 그림이 저장됩니다. 격자선은 `audit/grid_overlay.png`에서 볼 수 있습니다. 오른쪽과 아래쪽에 남은 픽셀도 마지막 셀의 대표색 계산에 포함합니다. 출력 셀 크기는 `--scale`로 따로 정할 수 있습니다. [대표색 선택과 출력 규격](pixelwright/references/photo-pixelation.md)

## 검수 예시: 같은 기사, 두 가지 격자

![같은 기사의 4×4·8×8 도트 검사: 격자 확대, 공통 팔레트, 실제 QA 결과](docs/images/knight-conditions.ko.png)

두 PNG 모두 **1024×1536**이며 **투명색 포함 32개 RGBA 색상**을 사용합니다. 저장된 이미지에서 실제로 측정한 결과입니다.

| 예제 | 논리 캔버스 | 셀 크기 | 단색 셀 | 판정 |
| --- | --- | --- | ---: | --- |
| [세밀한 도트](docs/examples/knight/4px/rendered.png) | 256×384 | 4×4 px | 98,304 / 98,304 | [PASS 보고서](docs/examples/knight/4px/report.json) |
| [큰 도트](docs/examples/knight/8px/rendered.png) | 128×192 | 8×8 px | 24,576 / 24,576 | [PASS 보고서](docs/examples/knight/8px/report.json) |

두 검사 모두 불균일 셀·반투명 픽셀·지정 팔레트 밖의 샘플이 0개입니다. 별도의 [4 px](docs/examples/knight/4px/verification.json)·[8 px](docs/examples/knight/8px/verification.json) 기록에서도 작화 원본의 정확한 최근접 이웃 확대인지 확인했습니다.

[4 px 전체 격자](docs/examples/knight/4px/grid_overlay.png)와 [8 px 전체 격자](docs/examples/knight/8px/grid_overlay.png)에서 모든 셀을 볼 수 있습니다. 격자선은 별도 진단 이미지이며, 정확한 색상 측정은 원본 PNG의 보고서를 기준으로 합니다. [예제 폴더](docs/examples/knight/)에 프로필·원본·파생 이미지·검증 기록을 보존했습니다. 이 결과는 검사한 기술 규격의 통과이며, 미적 품질의 자동 승인을 뜻하지 않습니다.

셀 사이와 가장자리에 여백을 둔 확대 이미지도 제공합니다. [4 px 확대 격자](docs/examples/knight/4px/grid_detail.png) · [8 px 확대 격자](docs/examples/knight/8px/grid_detail.png)

## 품질 프로필 선언

의도한 규칙을 `profile.json`으로 저장합니다.

```json
{
  "schema_version": 1,
  "name": "24px game items",
  "logical_size": "24x24",
  "scale": 8,
  "max_colors": 10,
  "alpha": "binary",
  "transparent_rgb": "exact"
}
```

**192×192 PNG·8×8 px 셀**, 가시 RGB 10색 이하, 알파 0 또는 255를 요구하는 프로필입니다. 엄격한 프로필의 배율은 2 이상이어야 합니다. `transparent_rgb: "exact"`는 숨은 RGB까지 비교합니다. 알파가 0인 픽셀의 RGB를 정규화하려면 `"visible"`을 명시합니다. 선택 항목 `allowed_palette`로 전체 RGBA 값을 제한할 수 있습니다. 같은 색의 인접 셀이 모여 불규칙한 형태를 이루는 것은 허용됩니다.

한 이미지 또는 여러 이미지를 같은 프로필로 검사합니다.

```sh
python pixelwright/scripts/pixelwright.py inspect input.png --profile profile.json --out-dir runs/audit-v1
python pixelwright/scripts/pixelwright.py batch item-a.png item-b.png --profile profile.json --out-dir runs/batch-v1
```

| 종료 코드 | 의미 |
| --- | --- |
| `0` | 선언한 기술 검사 모두 PASS |
| `2` | 하나 이상의 검사 결과가 FAIL 또는 REVIEW |
| `1` | 입력·프로필·실행 오류 |

격자 크기가 맞지 않으면 셀 색상 통과 판정을 진행하지 않습니다. 상태·정확한 위반 수·미리보기를 함께 확인합니다. 단일 검사에는 `report.json`과 격자 진단 이미지가, 일괄 검사에는 `batch.json`과 번호별 출력 폴더가 생성됩니다. 출력물별 설명은 [품질 규격](pixelwright/references/quality-contract.md)에 있습니다.

## 게임 계약: 게임 전체를 하나의 픽셀 크기로

0.7.0에서 추가했습니다. 프로필은 PNG 한 장을 검사하고, **게임 계약**(`game.json`)은 게임 전체의 공통 격자·팔레트·크기·스타일 브리프를 선언합니다. 기술 검사와 미술 검수는 각각 판정합니다.

<picture>
  <source media="(max-width: 1279px)" srcset="docs/examples/demon-castle-sd/field-native.png">
  <img src="docs/images/game-native-field-preview.png" alt="깨끗한 384×288 SD RPG Maker 필드: 마왕성 앞의 2등신 기사·공주·마왕">
</picture>

[확대용 PNG: 2304×1728, 6배](docs/images/game-native-field-6x.png). 넓은 창은 2배, 좁은 창은 1배 미리보기이며 모든 내보내기는 같은 논리 도트를 유지합니다.

[그리기 전에 최종 규격과 배치를 고정](docs/examples/demon-castle-sd/design-contract.json)했습니다. **타일 32×32, 캐릭터 32×64(1×2타일), 성 192×128(6×4타일), 맵 384×288(12×9타일)**입니다. 모든 에셋을 64색과 투명색을 공유하는 최종 논리 셀에서 직접 작성합니다. 눈동자·하이라이트·눈썹·입도 실제 게임 해상도에서 설계했습니다. [편집 가능한 원본과 검증 기록](docs/examples/demon-castle-sd/)에 제작 과정을 남깁니다.

<picture>
  <source media="(max-width: 479px)" srcset="docs/examples/demon-castle-sd/characters-2x.png">
  <source media="(max-width: 959px)" srcset="docs/examples/demon-castle-sd/characters-3x.png">
  <source media="(max-width: 1279px)" srcset="docs/examples/demon-castle-sd/characters-4x.png">
  <img src="docs/examples/demon-castle-sd/characters-6x.png" alt="최종 32×64 셀에서 표정을 설계한 SD 기사·공주·마왕의 6배 확대">
</picture>

캐릭터 확대는 같은 논리 셀을 6배로 표시합니다(작은 창에서는 4배·3배·2배). [독립 에셋 비교 보드](docs/images/game-sd-assets-preview.png) · [확대본의 실제 검사 격자](docs/examples/demon-castle-sd/characters-grid_overlay.png).

<picture>
  <source media="(max-width: 959px)" srcset="docs/examples/demon-castle-sd/faces-3x.png">
  <img src="docs/examples/demon-castle-sd/faces-6x.png" alt="직접 작성한 얼굴 도트: 기사의 잔잔한 미소, 공주의 연결된 U자 미소, 마왕의 자신 있는 웃음">
</picture>

얼굴 비교는 작성한 **20×18 얼굴 영역·4×6 눈·5×3 입 배치**를 그대로 보여줍니다. [표정 보존 검사](docs/examples/demon-castle-sd/face-preservation.json)는 설계 셀·1× PNG·합성 맵·실제 브라우저 픽셀을 대조하며, 미술의 완성도를 점수화하지 않습니다. 이번 제작에는 고해상도 그림의 축소나 자동 팔레트 치환을 사용하지 않습니다. 이전 이미지 생성 시안은 과거 참고 자료로 보존합니다.

**384×288 필드**는 독립 1× PNG 13개를 합성합니다. 캐릭터 3종, 192×128 성, 32×32 바닥 변형 8종, 28×6 접촉 그림자로 구성됩니다. 최종 에셋의 4배 PNG·캐릭터의 6배 확대·필드의 2배 미리보기도 별도로 검사합니다. [미술 검수](docs/examples/demon-castle-sd/art-review.json)는 가독성과 조화를 기술 PASS와 구분해서 기록합니다.

저장소 루트에서 `python -m http.server 8000`을 실행하고 [SD 필드 데모](http://localhost:8000/pixelwright/examples/demon-castle-sd/)를 엽니다. 방향키는 정적 기사의 위치를 옮기고 **R**은 초기화, **F**는 전체 화면 전환입니다. 걷기 애니메이션 프레임은 없는 합성 예제입니다. [브라우저 검증](docs/examples/demon-castle-sd/runtime-verification.json)은 로딩·이동·충돌·앞뒤 가림·정수 배율을 확인합니다. 실제 실행 화면은 [독립 논리 합성과 일치](docs/examples/demon-castle-sd/composition-verification.json)하고 [화면 검사도 통과](docs/examples/demon-castle-sd/runtime-clean-report.json)합니다.

계약에는 다음을 담습니다.

- **화면:** 기본 해상도 하나(예제는 384×288). 정수 배율로 키우고 남는 공간은 여백 색으로 채웁니다.
- **픽셀 크기:** 스프라이트·타일·이펙트·UI·폰트를 모두 1×로 그려 이미지 픽셀 하나를 게임 픽셀 하나로 유지합니다.
- **색과 크기:** 팔레트 명암 단계, 색 수, 투명도, 에셋 종류별 캔버스
- **스타일 브리프:** 시점, 광원, 음영, 외곽선, 디더링, 안티앨리어싱, 분위기와 기준 에셋. 실제 미술 표현은 시각 검수가 필요합니다.
- **실행:** 폰트 크기, 애니메이션 속도, 회전 정책, 이펙트 혼합과 엔진

`brief`는 이 계약을 사람과 이미지 생성 프롬프트가 따를 규칙으로 바꿉니다. 모든 항목을 선언한 [예제 게임](pixelwright/examples/demon-castle-sd/)이 들어 있습니다.

```sh
python pixelwright/scripts/pixel_game.py brief --contract pixelwright/examples/demon-castle-sd/game.json
python pixelwright/scripts/pixel_game.py asset pixelwright/examples/demon-castle-sd/build/knight.png --category character --contract pixelwright/examples/demon-castle-sd/game.json --out-dir runs/knight-v1
python pixelwright/scripts/pixel_game.py intake new_enemy.png --category character --contract pixelwright/examples/demon-castle-sd/game.json --out-dir runs/intake-v1
python pixelwright/scripts/pixel_game.py screen capture.png --contract pixelwright/examples/demon-castle-sd/game.json --out-dir runs/screen-v1
```

**에셋을 추가하기 전에** `intake`가 새 그림을 논리 원본 옆에 놓습니다. [크기가 잘못된 기사 비교](docs/images/game-sd-intake.png)는 1× 대신 2× 에셋을 의도적으로 넣은 대조입니다. [`COARSE_PIXELS`, `PIXEL_SIZE_DIFFERS`, `CATEGORY_SIZE`로 실패](docs/examples/demon-castle-sd/intake-report.json)합니다.

**실행 중인 게임에서는** `screen`이 무손실 스크린샷을 기본 해상도 격자로 검사합니다. 위 대표 그림은 진단 색상이 없는 정상 화면입니다. [실제 격자 진단](docs/examples/demon-castle-sd/scene-preview-grid_overlay.png)은 별도 파일로 제공합니다.

<details>
<summary>의도적인 실패 대조: 빨간 캐릭터는 무엇인가요?</summary>

`?fault=1`은 두 번째 기사를 격자에서 화면 픽셀 2개만큼 어긋나게 그리고, 투명도 50%인 사각형을 추가합니다. [검사 오버레이](docs/examples/demon-castle-sd/runtime-injected-errors-overlay.png)는 비균일 셀을 빨강, 팔레트 밖 픽셀을 자홍색으로 표시합니다. 빨간 캐릭터는 검사기의 오류 표시이며 완성 아트의 일부가 아닙니다. [실패 검사 기록](docs/examples/demon-castle-sd/runtime-injected-errors-report.json)을 함께 제공합니다.

</details>

| 게임에서 잘못된 것 | 코드 |
| --- | --- |
| 확대해서 내보내거나 한 방향으로 늘린 에셋 | `COARSE_PIXELS` |
| 에셋 일부, 또는 화면 안의 스프라이트·폰트·UI를 2배 이상으로 그림 | `COARSE_REGION` (검토) |
| 소수점 좌표·카메라, 실행 중 회전, 선형 필터, 밉맵, 비정수 배율 | `CELL_NOT_UNIFORM` |
| 반투명·가산 이펙트, 틴트, 색 보정 | `COLOR_OUTSIDE_PALETTE` |
| 여백 색이 아닌 여백 | `LETTERBOX_NOT_UNIFORM` |
| 스타일과 다른 색·투명도·종류별 크기·디더링·외곽선 | `COLOR_OUTSIDE_PALETTE`, `PARTIAL_ALPHA`, `CATEGORY_SIZE`, `DITHERING_FOUND`, `OUTLINE_*` |

`viewport`는 창 크기별 정수 배율과 여백을 알려 줍니다. 항목과 코드 전체는 [게임 계약 문서](pixelwright/references/game.md)에 있고, Unity·Godot 4·Phaser 3·PixiJS·웹 캔버스·LÖVE·GameMaker 설정은 [엔진 설정](pixelwright/references/engines.md)에 있습니다. 점 크기는 색 경계로 측정하므로, 경계가 적은 단순한 1× 그림은 실패가 아니라 검토로 보고합니다. 광원, 음영의 질, 분위기는 측정하지 않으니 나란히 놓은 비교 그림을 보고 판단합니다.

## AI 스킬로 사용하기

스크립트·참조 문서·예제를 포함한 **`pixelwright/` 폴더 전체**를 설치합니다.

| 호스트 | 개인 스킬 경로 | 호출 |
| --- | --- | --- |
| Codex | `~/.agents/skills/pixelwright/` | `$pixelwright` |
| Claude Code | `~/.claude/skills/pixelwright/` | `/pixelwright` |

호스트에서 원본 PNG에 접근하고, 의존성을 설치한 Python을 실행할 수 있어야 합니다. 스킬을 불러온 뒤 다음과 같이 요청할 수 있습니다.

> 이 PNG를 24×24 논리 픽셀·8배 배율, 가시 색상 10개 이하, 이진 투명도로 검사해 줘. 원본과 격자 미리보기, 실제 PASS/FAIL 보고서를 보여 줘.

게임이라면 스타일부터 정합니다.

> 384×288 SD RPG Maker풍 필드야. 타일은 32×32, 캐릭터와 보스는 32×64의 2등신이고, 외곽선은 선택적으로 넣는 어두운 1픽셀이야. 그리기 전에 최종 규격을 고정하고 표정은 논리 셀에서 설계해 줘. 마왕성 예제의 공통 팔레트와 기준 에셋을 써 줘. 브리프를 보여 준 다음, 새 1× 적을 기사·공주·마왕 옆에 놓고 검사해 줘.

원본 파일과 성공한 검사 실행이 없으면 **미검증**입니다. 설치와 실행 조건은 [SKILL.md](pixelwright/SKILL.md)와 [플랫폼 호환성 안내](docs/COMPATIBILITY_ko.md)를 참고합니다.

## 개발 중 기능

다음 기능은 현재 개발 중입니다. README에는 개요만 소개하며, 구현 내용·실험·제약은 각 문서에서 확인할 수 있습니다.

| 기능 | 개발 방향 | 상세 |
| --- | --- | --- |
| 픽셀아트 생성·격자 보정 | 논리 캔버스 렌더링과 재검사가 필요한 파생 보정 후보 생성 | [생성](pixelwright/references/creation.md) · [보정](pixelwright/references/quality-contract.md#artifacts-and-coordinates) |
| 팔레트 편집 | 팔레트 재사용·추출·명암 램프·색상 변환 | [팔레트](pixelwright/references/palettes.md) |
| 레이어 합성 | 공통 격자로 합성하고 레이어별·최종 결과를 검사 | [레이어](pixelwright/references/layers.md) |
| 외부 스프라이트 시트 검증 | sprite-gen PNG·manifest의 팔레트·여백·외곽 크기 일관성 검사 | [시트 규격](pixelwright/references/external-atlases.md) · [검증 기록](docs/VALIDATION_external_atlases_ko.md) |
| 애니메이션·동작 검증 | 선택한 2D 시안·관찰 부위·프레임 일관성·선택적 3D 자세 가이드 | [2D 경로](docs/SPRITE_2D_ko.md) · [3D 경로](docs/SPRITE_3D_ko.md) · [진행 상황](docs/SPRITE_REQUIREMENTS_AND_STATUS_ko.md) |

시트 연동은 [sprite-gen](https://github.com/aldegad/sprite-gen)의 출력 규격을 따릅니다. [패키지 출처 선언](pixelwright/upstream-integrations.json)에 원본 저장소·라이선스·확인한 버전/커밋, `data_format` 관계와 `runtime_required: false`를 기록합니다. 개발 기능의 구현이 생성 작화의 완성도나 자연스러운 움직임의 승인을 뜻하지는 않습니다. 기존 v0.7.0 배포 파일은 그대로이며, 현재 소스에서 빌드한 패키지에는 개발 도구가 포함될 수 있습니다.

## 생성·수정·재검증 재현하기

소스 체크아웃이나 개발 키트에서 무작위 픽셀 규격, 다층 구도, 캐릭터 보행을 함께 검사할 수 있습니다. 아래 두 번째 명령은 저장된 PNG와 사건 기록을 다시 열어 원래 규격과 수정 결과를 대조합니다.

```sh
python tools/quality_study.py run --seed 20261201 --cases 32 --out-dir runs/quality-study-01
python tools/quality_study.py verify --out-dir runs/quality-study-01
```

[실험 기록과 결과물](docs/QUALITY_STUDY_ko.md)에서 첫 시안, 실패 이유, 수정본, 결함을 주입한 대조군을 확인할 수 있습니다.

## 검증과 패키징

```sh
python -m unittest discover -s pixelwright/tests -v
python tools/package_skill.py --out-dir dist
python tools/package_skill.py --verify dist/pixelwright-v0.7.0.zip
```

패키징은 설치 ZIP과 개발 키트 ZIP을 만듭니다. 패키지 검증기는 ZIP 구조와 SHA-256 목록을 검사합니다. 이번 릴리스는 [v0.7.0 검증 기록](docs/VALIDATION_v070_ko.md)에, 정사각형 격자 진단은 [이전 검증 기록](docs/VALIDATION_v051_ko.md)에 있습니다. 이 밖에 구현 근거를 담은 [설계 문서](docs/DESIGN_ko.md)도 확인할 수 있습니다.

## 라이선스와 보안

Pixelwright에는 **Apache License 2.0**을 적용합니다. [LICENSE](LICENSE), [NOTICE](NOTICE), [SECURITY.md](SECURITY.md)를 확인합니다. 저장소에는 [CI](.github/workflows/ci.yml), [CodeQL](.github/workflows/codeql.yml), [의존성 업데이트 설정](.github/dependabot.yml)이 포함됩니다.
