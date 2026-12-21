# KIQ · 헬스장 달리기

승인 원화 01과 헬스장 배경 06으로 제작한 5초 무대다. 0–1초는 미소와 함께 달리기 시작하고, 1–2초에 가속한다. 2–3초에는 입을 벌려 당황하고, 3–4초에는 땀방울과 빠른 보폭으로 버틴다. 4–5초에 벨트가 감속하면서 키큐가 다시 웃는다.

[MP4](kiq-gym-run.mp4) · [Rigby2D 프로젝트](kiq-gym-run.rigby) · [분리 원화](art/) · [자체 제작 음악과 효과음](soundtrack.wav)

## 제작 방식

원본 PNG 6장은 기준 커밋 `1f7b8ccddf753363b0e2664a6e4db88756b6e69e`의 SHA-256과 일치한다. 기존에 승인 원화에서 분리해 둔 머리·안테나·운동복·수건·팔·다리·신발 PNG와 배경을 읽었다. 기존 완성 영상과 동작 파일은 사용하지 않았다. 표정용 입 모양 두 개와 땀방울·벨트 줄무늬를 이번 장면용으로 제작했다. [승인 원화](../../originals/) · [래스터 분리의 기준](../../src/prepare_layers.py)

Rigby2D AutoRig로 몸통과 머리 뼈대를 잡았다. 굽혀져 그려진 팔과 다리에는 원화의 관절 위치를 수동으로 등록했다. Rigby2D가 텍스처의 알파를 따라 삼각형 메시를 만들고 가중치를 계산한다. 양팔·양다리의 두 뼈 IK는 프레임마다 목표점을 푼다. 허리·가슴의 탄성, 안테나와 수건의 시차, 눈 깜빡임과 입 모양 전환, 땀방울과 움직이는 벨트 줄무늬는 프로젝트 키프레임에 들어 있다. 화면의 러닝머신 손잡이는 키큐 앞에 별도 레이어로 놓였다.

발은 지지 구간에서 벨트 방향으로 일정하게 후퇴하고, 반대편 발은 스윙 구간에서 위로 들렸다가 지나온다. 발을 지면에 대는 목표점과 IK 해를 150프레임에서 수치로 확인했다. 발소리는 프로젝트의 착지 프레임 목록에서 동기화했다. 음원은 48kHz 스테레오 자체 합성으로 실로폰·베이스·퍼커션, 벨트 모터와 속도 알림음을 구성했다. [뼈대·메시·접지 기록](motion-check.json)

## 재현

Linux의 시스템 Chromium, Node.js 20+, Python 3의 Pillow·NumPy·psutil, FFmpeg가 필요하다. Rigby2D는 공식 `v0.6.2` 커밋 `5ff59363a6d85ee125d3dd7f94b84fcc2280ad45`를 사용했다. `chromium-software.patch`는 `--allow-software`를 허용했을 때 로컬 Chromium을 SwiftShader로 시작하는 옵션을 추가한다. 애니메이션 평가·합성과 PNG 출력은 Rigby2D 렌더러에서 수행한다. MP4는 FFmpeg의 CPU `libx264`와 AAC로 인코딩한다. [소스 릴리스](https://github.com/jaisurya-dev-art/rigby2d/releases/tag/v0.6.2) · [Rigby2D CLI](https://rigby2d.com/docs/cli.html)

아래 명령은 이 브랜치를 별도 복사한 작업공간에서 실행한다. 기존 산출물은 `sha256sum -c SHA256SUMS`로 검증한다. `KIQ_PYTHON`이 설정돼 있으면 작업 중 사용한 가상환경 인터프리터 경로를 지정할 수 있다.

```bash
git clone --branch v0.6.2 --depth 1 https://github.com/jaisurya-dev-art/rigby2d.git rigby2d
export RIGBY_SRC="$PWD/rigby2d"
cd productions/rigby-gym-run
git -C "$RIGBY_SRC" apply "$PWD/chromium-software.patch"
npm --prefix "$RIGBY_SRC" ci --ignore-scripts
"${KIQ_PYTHON:-python3}" prepare.py
node build.mjs
"${KIQ_PYTHON:-python3}" audio.py
node build.mjs
node "$RIGBY_SRC/bin/rigby.js" validate kiq-gym-run.rigby
./render.sh
```

재렌더링할 폴더에서는 보관본 MP4를 별도 위치에 둔다. FFmpeg는 기존 MP4를 덮어쓰지 않는다. 렌더러의 PNG 중간 파일은 `KIQ_RENDER_DIR` 아래에 둔다. `render-work/`는 기본 로컬 경로다.

Rigby2D 검사에서 네이티브 프로젝트 구조와 이미지가 통과했다. 이 파일의 신축 옵션을 쓴 IK는 해당 버전의 `.skel` 바이너리 내보내기에서 지원되지 않으며, 4.3 스켈레톤 JSON 변환은 완전 동등하지 않다. 편집본은 네이티브 `.rigby`를 사용한다. [CLI 검증](rigby-validate.json)

## 최종 출력과 실측

AMD EPYC 9V74 Cloud의 4 vCPU·32 GiB에서 수행했다. 렌더 로그에서 Chromium의 ANGLE이 SwiftShader 소프트웨어 장치를 사용한 것을 확인했다. 1080×1920, 30 FPS의 H.264 영상과 48kHz 스테레오 AAC를 넣은 MP4다. 영상과 음성 트랙이 각 5.000초이며, 디코딩한 150프레임의 지문이 모두 달랐다. MP4는 3,556,946바이트다. [렌더 로그](rigby-render.log) · [영상 검증](mp4-probe.json)

| 단계 | 실제 경과 | 평균 CPU | 최고 표본 CPU | 최대 프로세스 트리 RSS |
|---|---:|---:|---:|---:|
| Rigby2D PNG 150프레임 | 21.94초 | 3.29코어 | 4.24코어 | 2.16 GiB |
| FFmpeg H.264/AAC 인코딩 | 7.59초 | 3.55코어 | 6.46코어 | 0.68 GiB |

CPU와 RSS는 200ms 간격으로 프로세스 트리를 표본 집계했다. 짧은 CPU 최고값은 cgroup의 4코어 할당량을 초과해 관측될 수 있다. RSS 합계에는 공유 페이지의 중복 집계가 있을 수 있다. 표에는 원화 준비와 미리보기 시간이 제외되어 있다. [렌더 실측](render-metrics.json) · [인코딩 실측](encode-metrics.json)
