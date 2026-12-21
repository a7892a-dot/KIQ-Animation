# KIQ 달리기 개선판

키큐의 자신만만함, 집중, 당황, 필사적인 달리기, 안도감을 5초 안에 이어 붙인 무성 애니메이션이다. 승인 01번 캐릭터의 하늘색 윤곽, 노란 반점, 머리띠, 안테나, 운동복·신발·수건과 승인 06번 배경을 사용했다. 음악과 벨트 소리는 1차에서 만든 합성 자산을 활용했고, 발소리는 새 IK 착지 시점에 다시 맞췄다. [5초 MP4](kiq-gym-run-v2.mp4) · [편집용 Rigby2D 프로젝트](kiq-gym-run-v2.rigby) · [1차 고정 커밋](https://github.com/a7892a-dot/KIQ-Animation/commit/ea943cfb02435aa1731f0f19c2e14b3ea10204ee)

## 표정과 몸 동작

양쪽 눈꺼풀·눈동자·눈썹·볼, 입 중심과 양쪽 입꼬리, 고개와 안테나를 개별 제어한다. 눈 크기의 비대칭을 유지하고, 입이 벌어지는 정도와 입꼬리는 동일한 텍스처의 가중 메시를 연속 변형해 바꾼다. 표정은 가속 구간 전후의 키프레임 사이에서 부드럽게 보간한다. 깜빡임은 눈을 압축하는 동안 감긴 눈 선으로 자연스럽게 넘어가도록 조정했다. 12가지 표정은 JSON 프리셋으로 저장했고, `.rigby` 파일에도 이름이 붙은 Pose Library와 표정 미리보기 타임라인을 넣었다. [12가지 표정 미리보기](expression-gallery.jpg) · [표정 데이터](expressions.json) · [분리한 얼굴 부위](character/)

가속을 앞둔 짧은 웅크림, 당황할 때 고개와 팔의 반동, 최고 속도에서 넓어지는 보폭, 감속 후 숨을 고르는 동작을 추가했다. 두 발과 두 팔의 관절은 네 개의 Rigby2D IK 제약이 조절한다. 가슴 변형, 안테나와 수건의 후속 진동, 시선, 발소리와 벨트 이동은 같은 타임라인을 사용한다. 지지 구간에서의 발바닥과 목표점 차이는 편집 좌표로 계산했다. 실제 발바닥 픽셀과 화면에서의 동작은 렌더 프레임으로 별도로 검수했다. [동작 검증 기록](motion-check.json)

## 재사용할 때

`story.json`에는 장면 길이, 표정과 속도 전환, 카메라와 배경, 소품 이름을 기록한다. `body.mjs`는 달리기 동작을 구성한다. `expressions.json`과 `character/`는 장면별 스토리와 별도로 관리한다. 원화·소품의 기본 레이어는 1차 프로젝트에서 가져오고, `audio.py`는 음향 모듈을 불러 새 착지 목록으로 믹스를 만든다.

같은 캐릭터로 다른 장소를 만들 때 배경과 카메라, 표정 배열을 새 장면에 연결할 수 있다. 수영이나 식사 같은 새 동작과 소품 상호작용은 해당 장면의 동작 자산을 추가해야 한다. 현재 스토리 입력은 구조화 JSON이며, 자유 서술을 문장만으로 영상으로 바꾸는 기능은 이번 산출물에 포함되지 않는다.

## 재현

Rigby2D v0.6.2 `5ff59363a6d85ee125d3dd7f94b84fcc2280ad45`, Chromium SwiftShader, FFmpeg `libx264`를 사용했다. 기존 환경과 [CPU Chromium 패치](../rigby-gym-run/chromium-software.patch)를 재사용한다. Python은 Pillow·NumPy·psutil을 사용한다. 결과 자료는 `sha256sum -c SHA256SUMS`로 확인한다. 다시 렌더링할 경우 완성 MP4를 덮어쓰지 않는 별도 복사본에서 작업한다.

```bash
export RIGBY_SRC=/path/to/rigby2d
export KIQ_PYTHON=/path/to/python
cd productions/rigby-emotion-v2
"$KIQ_PYTHON" face_art.py
node build.mjs
"$KIQ_PYTHON" audio.py
node build.mjs
node "$RIGBY_SRC/bin/rigby.js" validate kiq-gym-run-v2.rigby
./render.sh
```

개선 전후는 동일한 5개 시각에서 얼굴·동작을 대조했다. 작업공간에 직접 비교할 Vidu 영상이 없어 Vidu와의 영상 대조는 미검증이다. [1차와 2차 같은 시각 비교](v1-v2-comparison.jpg)

## 출력 검수와 CPU 실측

1차에서 장면 중간에 교체되던 미소와 열린 입을 2차에서는 편집 가능한 눈·시선·입꼬리 트랙으로 이어지게 했다. 가속 직전 웅크림, 시선 변화와 자세 반동, 감속 후 움직임을 기준 영상과 대조했다. 초벌 검수에서 깜빡임에 남던 흰 눈매와 과도하게 지워진 얼굴 주변을 보정한 뒤 완성본을 다시 렌더링했다.

4 vCPU·32 GiB Cloud에서 Rigby2D가 Chromium의 SwiftShader CPU 장치를 사용했다. 최종 영상은 H.264 1080×1920, 30 FPS, 150프레임, 5.000초다. 150프레임이 모두 디코딩됐고, 12개 프리셋도 서로 다른 얼굴로 렌더됐다. AAC 오디오 트랙을 별도로 디코딩했다. [렌더 로그](rigby-render.log) · [출력 규격](mp4-probe.json) · [디코딩 확인](decode-check.json)

| 단계 | 실제 경과 | 평균 CPU | 최고 표본 CPU | 최대 프로세스 트리 RSS |
|---|---:|---:|---:|---:|
| Rigby2D 150프레임 | 21.66초 | 3.21코어 | 4.27코어 | 2.14 GiB |
| FFmpeg H.264·AAC | 6.00초 | 3.65코어 | 5.49코어 | 0.68 GiB |

CPU와 RSS는 200ms 간격으로 프로세스 트리를 집계했다. 짧은 최고 CPU 표본은 cgroup의 4코어 평균 할당을 넘을 수 있으며, RSS 합계는 공유 페이지가 중복될 수 있다. 표에는 초벌 렌더 및 표정 표본 12장 렌더 시간이 제외된다. [렌더 실측](render-metrics.json) · [인코딩 실측](encode-metrics.json)
