# 라스트 벨 · 전신 작화판

금색 트렁크의 복서가 낮게 몸을 실었다가 스트레이트를 뻗는다. 청록 복서는 글러브로 받아낸 뒤 팔 아래로 빠져 몸통을 노린다. 금색 복서의 짧은 훅이 가드에 닿으면 청록 복서의 상체가 먼저 밀리고, 두 선수는 다시 거리를 잡는다.

![라스트 벨 전신 작화 21프레임](assets/boxing.gif)

## 시트 사용

**한 칸은 256×144픽셀**이다. 시트 크기는 1792×432픽셀이며 왼쪽 위에서 오른쪽으로 7칸씩, 총 3줄을 읽는다. 두 선수를 함께 그린 투명 시트에는 배경과 그림자가 없다. 링을 포함한 장면 시트와 재생용 GIF는 같은 순서다. [투명 스프라이트 시트](assets/fighters.png) · [링 포함 시트](assets/scene.png)

게임에서는 프레임마다 [timing.json](assets/timing.json)의 `frames[i].origin`에서 256×144 영역을 잘라 `duration_ms`만큼 표시한다. 준비는 길게, 팔이 뻗는 중간 동작은 짧게 잡았다. 21장에 40~150ms를 배분한 1.44초 루프다. 화면 확대에는 최근접 이웃 보간을 사용한다.

## 작화와 수정

다른 캐릭터에 적용할 때 쓸 프롬프트 양식과 프레임별 수정 기준은 [전신 원화로 액션 스프라이트 만들기](../../SPRITE_FULL_BODY_ko.md)에 있다.

이전 예제의 선수 디자인을 바탕으로 두 복서가 마주 선 [전신 기준 원화](originals/00-guard.png)를 새로 만들었다. 같은 원화를 참조해 11개의 주요 자세를 병렬로 생성했다. 두 그림 사이를 잇는 동작은 앞뒤 원화를 참조해 다시 그렸다. 각 셀에는 머리부터 신발까지 두 선수가 함께 들어 있다. 내보내기는 셀 전체에 균일 배율과 평행이동을 한 번 적용하고 두 앞발의 밑창 기준점을 기록한다. 최종 선수 팔레트는 88색이다. [동작별 원본](originals) · [생성 요청과 재작화 이력](generation.json) · [밑창 좌표와 원본 해시](cels.json)

첫 재생에서는 훅이 가드에 닿은 다음 빨간 글러브가 곧바로 가슴으로 돌아왔다. 접촉이 풀리는 순간을 다시 그리고, 팔꿈치가 접혀 글러브가 자기 얼굴 앞으로 들어오는 자세를 한 장 추가했다. 아래 비교의 위쪽이 첫 시도, 아래쪽이 최종 순서다. 얼굴과 팔 내부의 픽셀 경계에 적용할 선명도도 세 강도로 비교해 0.65를 선택했다. [초안 원본](review/08b-first.png) · [최종 재생에서 추출한 네 컷](review/hook-final.png) · [동작 검수 기록](review/visual-final.json) · [선명도 비교](review/edge-comparison.png)

![훅 접촉과 회수 동작의 수정 전후](review/hook-revision.png)

## 검증

저장된 GIF를 다시 디코딩해 21장의 픽셀과 표시 시간을 장면 시트와 대조했다. 모든 3×3 블록이 해당 원본 셀과 일치했고, 시트에 중복 포즈나 빈 슬롯은 없었다. 각 선수의 글러브·트렁크·부츠 색과 부츠 실루엣도 전 프레임에서 확인했다. 발 기준점은 원화를 무대 위에 맞추는 데 쓰인다. 뒷발이 구르고 자세가 좁아지는 동안에는 밑창 모양과 위치가 달라진다. [내보내기 검증](assets/verification.json) · [색 특징 검사](assets/identity.json) · [프레임별 배치](assets/registration.json) · [손상 대조군](review/negative-controls.json)

| 훅 접촉 장면 · 256×144셀, 3배 확대 | 동일 PNG의 격자 검사 |
| --- | --- |
| ![훅이 가드에 닿는 장면](assets/poster.png) | ![모든 셀 경계를 표시한 격자](assets/audit/grid_overlay.png) |

청록색 격자선은 각 셀의 경계를 나타낸다. 이 검사 이미지에는 모든 행과 열의 선을 표시했다. [격자 확대](assets/audit/grid_detail.png) · [픽셀 규격 보고서](assets/audit/report.json)

## 다시 빌드하기

저장소 루트에서 Python 3.12 이상과 `pixelwright/requirements.txt`의 의존성을 사용한다. 저장한 원화에서 시트와 GIF를 다시 조립하며, 입력 해시를 확인한다. 새 출력 디렉터리를 지정한다.

```sh
python tools/boxing_redraw/build.py docs/examples/boxing-redraw/cels.json runs/last-bell-redraw
python tools/boxing_redraw/verify.py runs/last-bell-redraw
```
