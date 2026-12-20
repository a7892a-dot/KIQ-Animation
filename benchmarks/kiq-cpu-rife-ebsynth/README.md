# KIQ CPU 보간·스타일 전이 비교

기준은 GitHub에 보존된 `1f7b8ccddf753363b0e2664a6e4db88756b6e69e`의 3초 영상, PNG 원화 01·03·05·06, 레이어 등록이다. 기존 제작본은 원본 입력으로 읽는다. GPU·유료 서비스·자체 모션 엔진이 필요하지 않다.

## 실행

Linux x86-64, FFmpeg·FFprobe, Python 3·Pillow·NumPy, g++·OpenMP와 unzip이 필요하다. 도구는 현재 시험 브랜치 바깥의 사용자 작업경로에 설치한다. 필요하면 KIQ_COMPARE_TOOLS 및 KIQ_COMPARE_WORK를 지정할 수 있다. 시퀀스 비교군을 다시 만들 때는 깨끗한 새 작업경로를 사용한다.

```bash
git clone --branch codex/kiq-cpu-rife-ebsynth https://github.com/a7892a-dot/KIQ-Animation.git
cd KIQ-Animation
(cd originals && sha256sum -c SHA256SUMS.txt)
cd benchmarks/kiq-cpu-rife-ebsynth
sha256sum -c SHA256SUMS
bash src/install_tools.sh
python3 src/experiment.py prep
python3 src/experiment.py rife
python3 src/experiment.py rife-keys
python3 src/experiment.py ebsynth
python3 src/experiment.py combo
python3 src/evaluate.py
python3 src/experiment.py encode
```

- RIFE는 30 FPS 기준에서 짝수 인덱스만 받은 뒤 사이의 44개 프레임을 추론한다. 마지막 입력 프레임은 그대로 이어 90프레임으로 맞춘다. 모델에 384×640 패딩 영상을 공급하고 360×640으로 자른 뒤 인코딩한다.
- EbSynth는 원화 01을 등록한 고정 스타일판으로 90개 기준 가이드의 257×291 영역을 각각 처리한다. RGB와 윤곽 가이드를 쓰며 네이티브 변환 영역 바깥은 기준 영상을 유지한다.
- 조합은 EbSynth 출력에 RIFE를 적용한다. EbSynth의 짝수 인덱스와 마지막 프레임을 공유해 별도 회차로 똑같은 스타일 전이를 중복 계산하지 않는다.
- 세 MP4 모두 내부 360×640에서 1080×1920으로 확대 인코딩한 3초·30 FPS·90프레임이다. 별도 핵심 원화 사이 시험은 320×352이고, 비교 이미지로 저장한다.

배포 자료의 SHA-256은 재렌더링 전에 확인한다. 다른 패키지 버전과 스레드 스케줄을 쓰면 새 출력의 비트 단위 결과가 달라질 수 있다. 원시 프레임·모델·바이너리는 저장소에서 제외했으며 도구 지문과 실측값은 evidence에 보존했다. [비교 보고서](REPORT.ko.md)
