# ytvision — 화면까지 보는 유튜브 요약기

유튜브 링크를 AI에 던지면 요약해 주지만, 대부분의 도구는 **자막 텍스트만 읽고** 화면은 단 1초도 보지 않습니다. 차트, 코드, 슬라이드, 시연 장면 같은 비주얼 중심의 핵심 정보는 통째로 날아가죠.

`ytvision`은 영상에서 **실제 화면 프레임을 추출해** 자막과 함께 Claude(비전 모델)에 보내, 화면에서만 확인 가능한 정보까지 반영된 요약을 만들어 줍니다.

## 동작 방식

```
유튜브 URL
   │
   ├─ ① yt-dlp로 영상 + 자막 다운로드
   ├─ ② ffmpeg(내장)로 영상 전체에서 최대 16개 프레임 추출 (타임스탬프 포함)
   ├─ ③ 자막(VTT) 파싱 → 타임스탬프 달린 텍스트
   └─ ④ 프레임 이미지 + 자막을 Claude에 전송 → 한국어 마크다운 요약
```

ffmpeg는 파이썬 패키지(`imageio-ffmpeg`)에 바이너리가 포함되어 있어서 **별도로 설치할 필요가 없습니다.** macOS와 Windows 어디서든 Python만 있으면 됩니다.

## 준비물

- Python 3.10 이상 (설치 스크립트가 없으면 자동 설치를 안내합니다)
- Anthropic API 키 → [console.anthropic.com](https://console.anthropic.com/settings/keys)에서 발급

## 설치

### 맥미니 (macOS)

```bash
git clone https://github.com/jongs85/Codex_PPT.git
cd Codex_PPT
bash scripts/setup-macos.sh
open -e .env   # ANTHROPIC_API_KEY=sk-ant-... 입력 후 저장
```

### 윈도우 PC (Windows)

PowerShell을 열고:

```powershell
git clone https://github.com/jongs85/Codex_PPT.git
cd Codex_PPT
powershell -ExecutionPolicy Bypass -File scripts\setup-windows.ps1
notepad .env   # ANTHROPIC_API_KEY=sk-ant-... 입력 후 저장
```

> git이 없다면 GitHub에서 "Code → Download ZIP"으로 받아 압축을 풀어도 됩니다.

## 사용법

```bash
# macOS
source .venv/bin/activate
ytvision "https://www.youtube.com/watch?v=XXXXXXXXXXX"
```

```powershell
# Windows
.\.venv\Scripts\Activate.ps1
ytvision "https://www.youtube.com/watch?v=XXXXXXXXXXX"
```

요약은 화면에 출력되고 `summaries/영상제목.md` 파일로도 저장됩니다.

### 옵션

| 옵션 | 설명 | 기본값 |
|---|---|---|
| `--max-frames N` | 분석할 최대 프레임 수 (많을수록 정밀·비쌈) | 16 |
| `--model 모델ID` | 사용할 Claude 모델 | `claude-opus-4-8` |
| `-o 경로.md` | 요약 저장 파일 경로 지정 | `summaries/<제목>.md` |
| `--no-save` | 파일로 저장하지 않고 화면에만 출력 | — |

비용을 아끼고 싶으면 `--model claude-haiku-4-5 --max-frames 8` 처럼 조절하세요.

## 출력 예시 구조

```markdown
# 영상 제목

## 한 줄 요약
## 핵심 내용        ← 타임스탬프 포함 불릿
## 타임라인         ← MM:SS — 내용
## 화면에서만 확인되는 정보  ← 자막에 없는 차트/코드/슬라이드 등
## 총평
```

## 문제 해결

- **`ANTHROPIC_API_KEY가 설정되어 있지 않습니다`** → 프로젝트 루트의 `.env` 파일에 키를 입력했는지 확인하세요.
- **다운로드 실패 / 403** → `pip install -U yt-dlp`로 yt-dlp를 최신으로 업데이트하세요 (유튜브 측 변경에 대응하는 업데이트가 잦습니다).
- **자막 없는 영상** → 자막 없이 화면 프레임만으로 요약합니다 (정확도는 다소 낮아질 수 있음).
