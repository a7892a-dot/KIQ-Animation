# KIQ 생성형 AI CPU 실증

기준 자산은 공개 KIQ-Animation의 고정 커밋 1f7b8ccddf753363b0e2664a6e4db88756b6e69e에서 읽었다. 파일과 기존 브랜치는 그대로 보존했다. 새 원화와 연속 동작의 실제 생성 여부를 알아보기 위한 낮은 해상도의 비교 시험이다.

- A: Stable Diffusion.cpp, SD 1.5, IP-Adapter Plus. 승인 원화 01의 캐릭터 부분을 CLIP Vision 입력으로 쓰고 달리기 목표 자세를 프롬프트로 주었다.
- B: OpenVINO CPU에서 SD 1.5와 ControlNet OpenPose의 ONNX 그래프 실행. 승인 원화 크롭을 이미지 초기값으로 쓰고, 동일 기준에서 수작업으로 등록한 세 골격 가이드를 바꿨다.
- C: Stable Diffusion.cpp의 업스트림 AnimateDiff img2video DGL을 CPU로 실행하고, 원화 크롭을 입력했다. 시험 한도는 220초다.

별도 승인 배경 06을 확보해 inputs에 비교용 크기로 남겼다. 생성 결과의 배경이나 캐릭터를 교체하는 후합성은 하지 않았다. 직접 생성한 원화의 보존 상태를 평가하기 위해서다. Synfig 영상 프레임은 입력이나 출력에 사용하지 않았다.

## 재현

Linux x86-64, Python 3.12, uv, Git, curl, unzip, FFmpeg·FFprobe가 필요한 CPU 경로다. 도구·가중치는 Git 체크아웃 밖의 실험 폴더에 둔다. 공식 SD.cpp CPU 배포 파일의 SHA-256과 Hugging Face 가중치 크기·SHA-256은 evidence/model-lock.json에 고정돼 있다. 공개 브랜치에 가중치는 없다.

```bash
started=$(date -u +%s)
mkdir kiq-gen-cpu
cd kiq-gen-cpu
git clone --branch codex/kiq-generative-ai-cpu https://github.com/a7892a-dot/KIQ-Animation.git repo
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python 'openvino==2026.5.1' 'transformers==4.46.3' 'numpy<3' pillow psutil
uv pip install --python .venv/bin/python --index https://download.pytorch.org/whl/cpu --default-index https://pypi.org/simple 'torch==2.6.0+cpu'
uv pip install --python .venv/bin/python 'diffusers==0.32.2'
export KIQ_GEN_LAB="$PWD"
cd repo/benchmarks/kiq-generative-ai-cpu
"$KIQ_GEN_LAB/.venv/bin/python" src/setup_models.py
"$KIQ_GEN_LAB/.venv/bin/python" src/prepare.py
"$KIQ_GEN_LAB/.venv/bin/python" src/openvino_openpose.py
"$KIQ_GEN_LAB/.venv/bin/python" src/sdcpp_trials.py a
"$KIQ_GEN_LAB/.venv/bin/python" src/sdcpp_trials.py c
"$KIQ_GEN_LAB/.venv/bin/python" src/review.py
"$KIQ_GEN_LAB/.venv/bin/python" src/summarize.py --started-epoch "$started"
```

본 실험에서는 큰 가중치의 HTTP 전송이 타임아웃을 만나기 전에 중지한 뒤, src/resume_models.py로 완료된 접두 구간을 이어받고 검증했다. 위 setup_models.py는 모델을 순차 내려받아 동일한 바이트를 확인한다. 출력은 다른 컴파일러나 OpenVINO 런타임에서 조금 달라질 수 있다. 공개 산출물은 재생성 전에 sha256sum -c SHA256SUMS로 확인한다.

[결과와 측정 한계](REPORT.ko.md)
