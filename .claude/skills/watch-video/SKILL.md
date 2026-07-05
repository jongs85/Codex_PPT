---
name: watch-video
description: 유튜브 URL이나 로컬 영상 파일을 실제로 '보고' 분석한다. 사용자가 영상 링크/파일을 주면서 요약·분석·질문을 하면 이 스킬을 사용. claude-real-video(crv)로 장면 전환 감지 + 중복 제거된 프레임과 자막을 추출한 뒤, 프레임 이미지를 직접 읽어 화면 정보까지 반영해 답한다. API 키 불필요 — 모든 분석은 이 Claude Code 세션 안에서 수행.
---

# watch-video — 영상을 화면까지 보고 분석하기

사용자가 영상(유튜브 URL 또는 로컬 파일)을 주고 요약/분석/질문을 하면 아래 절차를 따른다.
자막만 읽고 답하지 말 것 — 이 스킬의 목적은 **화면을 실제로 보는 것**이다.

## 0. 도구 확인

`crv`와 `yt-dlp`는 이 레포의 가상환경에 설치되어 있다. 명령 경로는 이 순서로 선택:
1. `./.venv/bin/crv` (macOS/Linux) 또는 `.\.venv\Scripts\crv.exe` (Windows)가 있으면 그것을 사용
2. 없으면 PATH의 `crv` 사용
3. 그것도 없으면 `pip install claude-real-video` 후 진행 (ffmpeg 없으면: macOS `brew install ffmpeg`, Windows `winget install Gyan.FFmpeg`)

이하 `<crv>`, `<yt-dlp>`는 위에서 고른 실제 경로를 뜻한다.

## 1. 프레임 추출 (장면 전환 감지 + 중복 제거)

```bash
<crv> "<URL-또는-파일경로>" -o crv-out --grid --no-transcribe --max-frames 36
```

- 사용자가 특정 질문을 했다면 `--why "<질문>"`을 추가.
- 출력: `crv-out/frames/`(개별 프레임), `crv-out/grids/`(3×3 그리드), `crv-out/MANIFEST.txt`

## 2. 자막 확보 (유튜브인 경우)

crv는 유튜브 자동 자막을 받지 않으므로 별도로 받는다:

```bash
<yt-dlp> --skip-download --write-subs --write-auto-subs \
  --sub-langs "ko,ko-orig,en" --sub-format vtt \
  -o "crv-out/subs.%(ext)s" --no-playlist "<URL>"
```

생성된 `crv-out/*.vtt`를 Read로 읽는다 (한국어 우선). 타임스탬프(`-->` 줄)를 활용해
내용의 등장 시점을 파악한다. 자막이 없으면 화면 중심으로 분석한다고 밝힌다.

## 3. 화면 보기

`crv-out/grids/`의 그리드 이미지를 **전부** Read 도구로 읽는다 (한 장도 빠뜨리지 말 것).
그리드가 없으면 `crv-out/frames/`의 개별 프레임을 읽는다. 프레임은 시간 순서이며,
각각 의미 있는 시각적 변화가 일어난 장면을 대표한다.

## 4. 답변 작성

요약 요청이면 아래 구조의 한국어 마크다운으로 작성한다.
특정 질문이면 구조 없이 답하되 원칙은 동일하게 적용한다.

```markdown
# (영상 제목)

## 한 줄 요약

## 핵심 내용
(불릿 5~10개, 자막 타임스탬프 표기)

## 타임라인
(MM:SS — 내용)

## 화면에서만 확인되는 정보
(자막에 없는 차트/코드/슬라이드/시연/텍스트/시각 개그 등. 없으면 "없음")

## 총평
```

원칙:
- 프레임에서 실제로 관찰한 것만 서술하고, 보이지 않는 내용은 지어내지 않는다.
- 화면에서 읽은 수치·텍스트·시각 자료는 "화면 기준"임을 알 수 있게 쓴다.
- 자막과 화면을 통합하되, **자막만으로 알 수 없는 시각 정보**를 적극적으로 찾아낸다.
- 사용자가 요청하면 요약을 `summaries/<제목>.md`로 저장한다.

## 5. 정리

분석이 끝나면 `crv-out/`을 삭제할지 사용자에게 묻지 말고 그대로 둔다
(후속 질문에서 프레임을 다시 볼 수 있도록). 새 영상 분석 시 `-o crv-out-2`처럼
다른 디렉토리를 쓴다.
