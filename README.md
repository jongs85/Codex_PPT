# ytvision — 화면까지 보는 유튜브 요약기

유튜브 링크를 AI에 던지면 요약해 주지만, 대부분의 도구는 **자막 텍스트만 읽고** 화면은 단 1초도 보지 않습니다. 차트, 코드, 슬라이드, 시연 장면 같은 비주얼 중심의 핵심 정보는 통째로 날아가죠.

`ytvision`은 [**claude-real-video**](https://github.com/HUANGCHIHHUNGLeo/claude-real-video)(MIT)를 기반으로, 영상에서 **의미 있는 장면만 골라낸 프레임**을 자막과 함께 Claude(비전 모델)에 보내 화면에서만 확인 가능한 정보까지 반영된 한국어 요약을 만들어 줍니다.

## claude-real-video가 프레임을 고르는 방식

고정 간격으로 아무 프레임이나 캡처하는 게 아니라:

1. **ffmpeg 장면 전환 감지** — 화면에 의미 있는 시각적 변화가 있을 때만 캡처. 편집이 빠른 구간은 많이, 정적인 구간은 적게.
2. **픽셀 차이 기반 중복 제거** — 다운스케일한 RGB 픽셀 차이를 최근 프레임들(슬라이딩 윈도우)과 비교해 근접 중복을 제거. A-B-A처럼 반복되는 컷도 한 번만 남김.

그 결과 58초 클립 기준 58프레임이 들던 데이터를 **정보 손실 없이 26프레임 수준으로 압축**합니다. API 비용은 줄고, 모델이 보는 화면 정보는 그대로입니다.

## 두 가지 사용 방법

| | ① Claude Code 스킬 (추천) | ② `ytvision` CLI |
|---|---|---|
| 요약하는 주체 | Claude Code 자신 | Anthropic API 호출 |
| 비용 | **Claude 구독 요금제 안에서 처리** (API 키 불필요) | API 토큰 종량제 과금 (API 키 필요) |
| 사용법 | 이 폴더를 Claude Code로 열고 유튜브 링크 붙여넣기 | 터미널에서 `ytvision "URL"` |
| 어울리는 경우 | 평소 사용, 후속 질문·대화 | 스크립트 자동화, Claude Code 없이 실행 |

이 레포에는 `.claude/skills/watch-video` 스킬이 포함되어 있어서, **이 폴더에서 Claude Code를 실행하고 영상 링크를 붙여넣으면** Claude가 알아서 crv로 프레임을 추출하고 화면을 직접 본 뒤 요약합니다. API 키 없이 동작합니다.

## 전체 파이프라인

```
유튜브 URL
   │
   ├─ ① yt-dlp로 메타데이터 + 자동 자막(타임스탬프 포함) 확보
   ├─ ② claude-real-video: 영상 다운로드 → 장면 전환 감지 → 중복 제거 프레임 추출
   └─ ③ 프레임 이미지 + 자막을 Claude에 전송 → 한국어 마크다운 요약
```

## 준비물

- Python 3.10 이상
- ffmpeg (설치 스크립트가 brew/winget으로 자동 설치)
- Anthropic API 키 — **② CLI 방식에만 필요** ([console.anthropic.com](https://console.anthropic.com/settings/keys)에서 발급). ① 스킬 방식은 불필요.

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
> ffmpeg를 스크립트가 새로 설치한 경우, **새 PowerShell 창**을 열고 사용하세요 (PATH 반영).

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
| `--max-frames N` | 분석할 최대 프레임 수 (많을수록 정밀·비쌈) | 24 |
| `--scene 0.30` | 장면 전환 감지 민감도 (낮을수록 민감 → 프레임 증가) | 0.30 |
| `--dedup-threshold 10` | 중복 판정 임계값 % (높을수록 공격적으로 제거 → 프레임 감소) | 10 |
| `--two-stage` | 2단계 분석: Haiku가 먼저 프레임을 선별, 최종 모델은 선별분만 봄 | — |
| `--model 모델ID` | 사용할 Claude 모델 | `claude-opus-4-8` |
| `-o 경로.md` | 요약 저장 파일 경로 지정 | `summaries/<제목>.md` |
| `--no-save` | 파일로 저장하지 않고 화면에만 출력 | — |

## 토큰·비용 절약 지침

이미지 토큰은 "장 수 × 해상도"로 결정되므로, 절약의 핵심은 **몇 장을 보느냐**입니다.

1. **영상 유형에 맞게 프레임 수 조절** (가장 큰 레버)
   - 토크쇼·인터뷰·브이로그처럼 화면 정보가 적은 영상: `--max-frames 12`
   - 강의·코딩·시연처럼 화면이 핵심인 영상: `--max-frames 24`
   - Claude Code 스킬은 영상 유형을 보고 자동으로 조절합니다.
2. **중복 제거 강도 조절**: 비슷한 장면이 많이 남으면 `--dedup-threshold 12`로 올리세요.
3. **세션 위생** (스킬 사용 시): 영상 하나 분석이 끝나면 다음 영상은 새 세션(`/clear`)에서.
   같은 세션을 이어가면 앞 영상의 프레임들이 매 턴 컨텍스트로 재처리되어 사용량이 누적됩니다.
4. **2단계 분석** (CLI): `--two-stage`를 켜면 저렴한 Haiku($1/M 입력)가 전체 프레임을
   훑고 요약에 필요한 프레임만 골라, 비싼 최종 모델($5/M 입력)은 선별분만 봅니다.
   프레임이 많은 긴 영상일수록 절감 폭이 커집니다.

### Claude Code에서 쓰기 (API 키 불필요)

설치 후 이 폴더에서 Claude Code를 실행하고 링크만 붙여넣으면 됩니다:

```bash
cd Codex_PPT
claude
> 이 영상 분석해줘: https://www.youtube.com/watch?v=...
```

레포에 포함된 `.claude/skills/watch-video` 스킬이 자동으로 발동해서, crv로 프레임을 추출하고 Claude Code가 화면을 직접 본 뒤 요약합니다. 다른 폴더에서도 쓰고 싶으면 스킬을 전역으로 복사하세요:

```bash
mkdir -p ~/.claude/skills && cp -r .claude/skills/watch-video ~/.claude/skills/
```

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

- **`ffmpeg가 설치되어 있지 않습니다`** → macOS: `brew install ffmpeg`, Windows: `winget install Gyan.FFmpeg` 후 새 터미널.
- **`ANTHROPIC_API_KEY가 설정되어 있지 않습니다`** → 프로젝트 루트의 `.env` 파일에 키를 입력했는지 확인하세요.
- **다운로드 실패 / 403** → `pip install -U yt-dlp`로 yt-dlp를 최신으로 업데이트하세요 (유튜브 측 변경에 대응하는 업데이트가 잦습니다).
- **자막 없는 영상** → 자막 없이 화면 프레임만으로 요약합니다. 음성까지 필요하면 `pip install "claude-real-video[whisper]"` 후 crv를 직접 사용하는 방법도 있습니다.

## 크레딧

- 장면 전환 감지 + 중복 제거 파이프라인: [HUANGCHIHHUNGLeo/claude-real-video](https://github.com/HUANGCHIHHUNGLeo/claude-real-video) (MIT)
