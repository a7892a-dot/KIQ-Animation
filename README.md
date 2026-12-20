# KIQ Animation

3초 러닝머신 실증의 원화, Synfig 프로젝트와 제작 소스. 코인 저장소와 별개다.

- originals에는 첨부한 PNG 6개가 바이트 단위로 들어 있다. 동봉 SHA256SUMS.txt와 작업공간의 PNG를 비교했다.
- project/kiq-gym-run.sif는 Synfig 1.5.5의 Skeleton Deformation과 상대 경로 PNG 층을 참조한다. 얼굴과 배경은 승인 원화 01과 06의 픽셀을 사용한다.
- src/prepare_layers.py가 마스크와 상대 레이어를, src/scene.py가 네이티브 뼈·키프레임·보간 프로젝트를 생성한다. 자체 렌더러는 없다.
- motion/kiq-gym-run.json은 90프레임의 발 접지, 사지·의상·안테나 등록점과 시간표다. episodes에는 3초 대본이 있다.
- reports에는 원화 검증, 렌더 실측, 접지 제어 점검과 한계가 있다. output에는 검수용 3초 MP4가 있다.

## 다른 환경에서 복원

Linux CPU 환경의 Python 3, Pillow, NumPy, psutil, FFmpeg와 FFprobe가 필요하다. Synfig 1.5.5 Linux64 AppImage는 공식 릴리스의 아래 지문과 대조한다. 이 배포본은 Type 1 형식이다. FUSE가 차단된 환경은 bsdtar로 풀고 실행파일과 공유 라이브러리가 있는 usr 디렉터리를 지정한다. Synfig Studio GUI에서 project/kiq-gym-run.sif를 열어 레이어와 키를 편집할 수 있다. [Synfig 1.5.5 공식 배포](https://github.com/synfig/synfig/releases/tag/v1.5.5)

```text
b85aabc26f690a0c150d2143c656c17f358b73abbedf8d01007f15a7a95740e9
```

```bash
(cd originals && sha256sum -c SHA256SUMS.txt)
python3 src/prepare_layers.py
python3 src/scene.py
KIQ_SYNFIG_ROOT=/absolute/path/to/synfig/usr python3 src/render.py
python3 src/audit_motion.py
```

원화 바이트 복원은 SHA-256에 맞아야 한다. 라이브러리와 버전이 다른 환경에서 렌더한 MP4는 생성 픽셀과 코덱 결과가 달라질 수 있다. 발 접지 점검은 리그의 의도된 접촉점에 대한 검증이다. 완성 영상에서 보이는 픽셀 수준의 정지, 가림부, 자연스러움은 재생으로 확인한다.
