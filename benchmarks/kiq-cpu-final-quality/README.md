# KIQ CPU 최종 작화 시험

이 폴더는 기존 저해상도 IP-Adapter Plus 시험의 왼발 착지 요청을 512×512, 30단계로 한 번 실행한 기록이다. AMD EPYC 9V74 Cloud의 4 vCPU·32 GiB에서 이전 Stable Diffusion.cpp CPU 실행 파일과 동일한 SD 1.5, CLIP Vision, IP-Adapter Plus 가중치를 검증해 재사용했다. 새 실행은 기존 기준 커밋 `b1f6841f3f86ba68fbfdaf4bba64cbeb7ce0523d` 위의 별도 브랜치에서 수행했다.

- 기존 승인 01번 원화에서 준비한 같은 참조 이미지를 사용했다. 원본 PNG와 참조 이미지, 이전 왼발 착지 PNG가 기준 커밋과 바이트 단위로 일치함을 실행 전에 확인했다.
- 이전 프롬프트, 시드 `154901`, DPM++ 2M, Karras, CFG `5.8`, IP-Adapter 가중치 `0.8`을 유지했다. 해상도와 단계 수를 동시에 변경했으므로 각 변경의 효과를 개별적으로 분리할 수 없다. 같은 시드라도 해상도가 달라 잠재 텐서의 크기와 초기 노이즈 배치가 달라진다.
- SD.cpp는 `f5917dd27b6297f65683d1d8aaabf1990dc21e60`의 기존 CPU 배포본이다. 연산과 파라미터 백엔드를 `cpu`로 지정하고 4스레드로 실행했다. 동작은 0에서 시작하는 잠재 텐서와 난수로 생성했다. 승인 원화는 IP-Adapter 조건으로 연결했다.
- `cpu-generation.log`는 장치 선택과 실제 추론 로그다. `cpu-generation.dgl`은 적용된 설정이다. `result.json`은 경과 시간·CPU·최대 RSS·입력 지문을 기록한다. 평균 CPU는 CPU초를 경과 시간으로 나눈 값이고, 최고 CPU는 약 250ms 간격의 표본이다. 짧은 표본의 최고값은 4코어 할당을 잠시 초과할 수 있다. 최대 RSS에는 OS 파일 캐시가 포함되지 않는다.

## 재현

기존 실험 폴더의 `tools/sd-cpu-release`, `tools/sd-cpp`, `models`와 Python 환경(Pillow·psutil)을 재사용한다. [모델별 고정 출처와 SHA-256](../kiq-generative-ai-cpu/evidence/model-lock.json)

결과가 보존된 브랜치에서 내려받은 자료는 `sha256sum -c SHA256SUMS`로 먼저 검증한다. 다시 시험할 경우에는 별도 복사본에서 출력과 실행 로그가 없는 경로를 사용한다. 실행기는 기존 로그나 PNG가 있으면 실행을 거부한다. 실행 경로에는 1,200초 안전 한도가 있으며 단계 자동 재시도는 없다.

```bash
cd benchmarks/kiq-cpu-final-quality
export KIQ_GEN_LAB=/workspace/kiq-gen-cpu
"$KIQ_GEN_LAB/.venv/bin/python" run_one.py
"$KIQ_GEN_LAB/.venv/bin/python" compare.py
```

원화 미리보기는 동일 캐릭터가 보이는 영역을 잘라 함께 배치했다. 원화와 생성 PNG의 원본 파일은 비교판 제작 과정에서 수정하지 않았다. [승인 원화](../../originals/01_KIQ_master_treadmill.png) · [이전 왼발 착지](../kiq-generative-ai-cpu/generated/a/02-left-plant.png) · [신규 그림](kiq-left-landing-512.png) · [비교판](comparison.jpg)
