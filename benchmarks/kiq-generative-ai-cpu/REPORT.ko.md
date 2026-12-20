# KIQ CPU 생성형 애니메이션 실증

## 입력과 판정 방법

승인 PNG 6장과 기준 목록을 `1f7b8ccddf753363b0e2664a6e4db88756b6e69e`에서 받아 SHA-256을 대조했다. 01번 원화에서 키큐와 러닝머신을 함께 자르고, 옆 거울 속 키큐를 제외했다. 06번 배경은 원본을 대조하고 비교용 미리보기를 보존했다. 새 출력의 판정에는 생성된 픽셀을 그대로 사용했다. 원본 배경이나 얼굴을 합성하여 외형 차이를 가리지 않았다. [원본 자산](https://github.com/a7892a-dot/KIQ-Animation/tree/1f7b8ccddf753363b0e2664a6e4db88756b6e69e/originals)

캐릭터 일관성은 하늘색 얼굴 윤곽, 크기가 다른 두 눈, 노란 반점, 오른쪽으로 기운 구형 안테나, 파란 운동복·신발과 머리띠를 원본과 대조했다. 동작은 발 접지·공중 자세의 구분, 팔다리의 형태, 연속 프레임에서의 좌우 보폭과 자세 변화로 확인했다. `image-review.json`의 픽셀 차이는 결과 파일과 변화의 존재를 확인하기 위한 보조 지표다. 캐릭터 유사도나 자연스러움의 점수로 사용하지 않았다.

## 실행 환경과 측정

호스트는 AMD EPYC 9V74, cgroup CPU 할당 4 vCPU, RAM 32 GiB다. Stable Diffusion.cpp는 상류 `f5917dd27b6297f65683d1d8aaabf1990dc21e60`의 공식 Linux x86-64 CPU 배포본을 사용했다. 연산·파라미터 백엔드를 모두 `cpu`로 고정하고 4스레드로 실행했다. OpenVINO 2026.5.1은 5개 그래프를 `CPU` 장치에서 실행했고 스케줄러는 PyTorch 2.6.0+cpu를 사용했다. 각 런타임이 실제 선택한 장치와 모델 파일 SHA-256을 `evidence/`에 보존했다. [호스트와 버전](evidence/environment.txt)

평균 CPU는 프로세스 CPU초를 경과 시간으로 나눈 코어 수다. 최고 CPU는 약 250ms 간격의 샘플 최대값이다. 샘플 창과 cgroup 할당 주기가 달라 짧은 최고값은 가상 할당량 4코어를 넘을 수 있다. 최대 RAM은 각 실행 프로세스의 RSS 최고값이며 호스트 페이지 캐시는 제외된다. 모델 용량은 검증 완료 파일의 크기다. 재시도 네트워크 트래픽과 실행 파일·패키지 크기는 제외한다. A와 C가 공유하는 SD 1.5는 전체 모델 용량에서 한 번만 셌다.

| 방식 | 실제 출력 | 전체 추론 프로세스 경과 | 평균·최고 CPU | 최대 RSS | 모델 파일 |
|---|---|---:|---:|---:|---:|
| A. SD.cpp + IP-Adapter Plus | 320×384 PNG 6장 | 668.71초 | 3.93 · 4.61코어 | 2.88 GiB | 6,891,703,040 B |
| B. OpenVINO + ControlNet OpenPose | 320×384 PNG 3장 | 146.45초 | 2.03 · 3.04코어 | 11.38 GiB | 2,937,581,587 B |
| C. SD.cpp + AnimateDiff v3 | 256×320, 8FPS, 4프레임, 0.5초 | 168.47초 | 3.94 · 4.57코어 | 3.47 GiB | 5,101,764,312 B |

A는 시작 122.19초, 왼발 117.55초, 오른발 111.27초, 공중 114.65초, 가속 107.77초, 당황 95.28초가 걸렸다. 각각 별도 프로세스에서 모델 로딩과 저장을 포함한다. B는 49.50초 동안 그래프를 준비했고 그 뒤 각 자세를 31.89초, 29.55초, 25.25초에 생성했다. C는 초기 원화 인코딩 5.78초, 노이즈 제거 107.66초, 4프레임 디코딩 54.01초였다. 세 엔진의 절차가 달라 표의 총시간을 같은 해상도나 같은 수량의 처리 속도로 비교할 수 없다. [실측 원본](evidence/summary.json)

고유 모델 및 설정 파일은 합계 10,665,902,635 B(9.93 GiB)였다. 시험 시작부터 모델 다운로드, 도구 준비, 이미지·영상 생성, 로컬 증거 검증까지 25분 43초가 걸렸다. GitHub 전송과 재다운로드 검증에 든 시간은 제외한다. [모델 지문과 출처](evidence/model-lock.json)

## 정지 자세 검수

**A — Stable Diffusion.cpp + SD 1.5 + IP-Adapter Plus.** 승인 원화 01을 CLIP Vision 참조로 연결하고 시드 `154901`에서 문장만 바꿔 320×384 그림을 6장 생성했다. 시작·공중·가속 그림은 한쪽 눈이 사라지거나 러닝머신 위 발이 제대로 구분되지 않는다. 왼발과 오른발 착지 그림은 발 위치가 거의 같고 접지하는 발이 명확히 바뀌지 않았다. 당황 자세에서 두 눈은 나왔지만 얼굴 비율과 옷이 달라졌다. 이 여섯 장은 새 생성 결과이며, 같은 키큐의 달리기 핵심 자세로 쓰기 어렵다. [원화와 여섯 출력](output/a-keyposes.jpg)

**B — OpenVINO + SD 1.5 + ControlNet OpenPose.** 승인 원화의 초기 이미지 잠재값과 시드를 고정하고 왼발 착지·오른발 착지·공중 가이드만 바꿔 320×384 그림을 3장 생성했다. 가이드별로 팔과 다리 주변 픽셀이 바뀌었다. 운동기구와 팔다리 경계가 겹치고 발이 닿는 위치가 명확하지 않다. 눈 주변에 겹친 윤곽이 생겼고 둥근 고글처럼 보이는 장식, 운동복 문양 변형, 노란 반점과 안테나의 형태 변화가 보인다. 포즈 입력에 반응하는 CPU 추론은 확인했다. 최종 캐릭터 일관성과 접지 자세는 통과하지 못했다. [원화·골격·세 출력](output/b-pose-control.jpg)

## 연속 동작과 최종 판정

**C — Stable Diffusion.cpp + AnimateDiff.** 승인 원화 01을 동영상 초기 이미지로 입력했다. v3 모션 모듈의 560개 텐서가 로드됐고, CPU에서 220초 한도 내에 새 프레임 4장을 생성했다. 네 프레임은 서로 다르다. 눈과 팔다리 윤곽, 옷 무늬와 배경 경계가 프레임마다 크게 뒤섞인다. 발이 교대로 바닥을 딛는 달리기는 확인되지 않았다. [원본 AVI](generated/c/kiq-animatediff-native.avi) · [생성 4프레임](output/c-native-frames.jpg) · [모바일 MP4](output/kiq-animatediff-native-preview.mp4)

세 방식 모두 모델 구동에 성공했다. 이번 설정에서 승인 원화의 외형을 보존한 자연스러운 달리기까지 도달한 방식은 없었다. 0.5초 MP4는 네 프레임을 생성 순서와 8FPS 그대로 H.264로 인코딩한 검수본이다. 네 프레임 전부를 오류 없이 디코딩했다. 자세 품질이 3초 제작 조건을 충족하지 않아 RIFE 보간과 1080×1920, 30FPS 제작 단계는 실행하지 않았다. [MP4 검증](evidence/c-mobile-mp4.json)

## 자동화와 상업 이용 조건

- A는 같은 시드와 참조 이미지로 프롬프트를 바꾸고, B는 같은 원화와 시드에서 골격 가이드를 바꿔 생성할 수 있다. 세 B 가이드는 승인 원화의 비율에 맞춰 좌표를 수작업으로 등록했다. 자세 자동 작성과 외형·발 접지·팔다리 검수 자동화는 이번 자료로 입증되지 않았다. 재현 스크립트는 같은 입력의 반복 실행과 결과 기록을 담당한다. [재현 명령](README.md)
- Stable Diffusion.cpp의 MIT와 OpenVINO의 Apache-2.0은 코드의 라이선스다. SD 1.5 가중치는 CreativeML Open RAIL-M의 사용 제한을 따른다. IP-Adapter 저장소는 Apache-2.0으로 표시되어 있다. [SD.cpp MIT](https://github.com/leejet/stable-diffusion.cpp/blob/f5917dd27b6297f65683d1d8aaabf1990dc21e60/LICENSE) · [OpenVINO 라이선스](https://github.com/openvinotoolkit/openvino/blob/master/LICENSE) · [SD 1.5 모델 카드](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5) · [IP-Adapter 모델 카드](https://huggingface.co/h94/IP-Adapter/tree/018e402774aeeddd60609b4ecdb7e298259dc729)
- ControlNet 원본 카드에는 OpenRAIL이 표시되어 있다. AnimateDiff 원 프로젝트와 공식 모델 카드는 Apache-2.0을 표시한다. 시험에 사용한 OpenPose ONNX 변환본과 AnimateDiff v3 safetensors 변환본의 모델 카드에는 라이선스 표시가 없었다. 이 변환본을 그대로 상업 배포할 권한은 확인하지 못했다. 시험 브랜치에는 모델 가중치를 올리지 않았다. [ControlNet 모델 카드](https://huggingface.co/lllyasviel/ControlNet-v1-1) · [AnimateDiff 라이선스](https://github.com/guoyww/AnimateDiff/blob/main/LICENSE.txt) · [OpenPose ONNX 변환본](https://huggingface.co/jdp8/stable-diffusion-1-5-openpose-v11p-onnx/tree/22abc46c62b073fd1a46a996cc521570ac7818c5) · [AnimateDiff safetensors 변환본](https://huggingface.co/conrevo/AnimateDiff-A1111/tree/aa4a0ef5bd366a0ec898e7a64b6fc0f612e37444)
