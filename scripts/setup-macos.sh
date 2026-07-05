#!/usr/bin/env bash
# ytvision 설치 스크립트 (macOS — 맥미니용)
# 사용법: 터미널에서 저장소 루트 디렉토리로 이동 후  bash scripts/setup-macos.sh
set -euo pipefail

cd "$(dirname "$0")/.."

echo "=== ytvision macOS 설치 ==="

# 1. Python 3.10+ 확인
PYTHON=""
for cand in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$cand" >/dev/null 2>&1; then
    if "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
      PYTHON="$cand"
      break
    fi
  fi
done

if [ -z "$PYTHON" ]; then
  echo "Python 3.10 이상이 필요합니다."
  if command -v brew >/dev/null 2>&1; then
    echo "Homebrew로 설치합니다: brew install python@3.12"
    brew install python@3.12
    PYTHON="python3.12"
  else
    echo "Homebrew가 없습니다. https://brew.sh 에서 설치 후 다시 실행하거나,"
    echo "https://www.python.org/downloads/ 에서 Python을 설치하세요."
    exit 1
  fi
fi

echo "Python: $($PYTHON --version)"

# 2. ffmpeg/ffprobe 확인 — claude-real-video의 장면 전환 감지에 필요
if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
  echo "ffmpeg가 필요합니다."
  if command -v brew >/dev/null 2>&1; then
    echo "Homebrew로 설치합니다: brew install ffmpeg"
    brew install ffmpeg
  else
    echo "Homebrew가 없습니다. https://brew.sh 에서 설치 후 다시 실행하세요."
    exit 1
  fi
fi
echo "ffmpeg: $(ffmpeg -version 2>/dev/null | head -1)"

# 3. 가상환경 생성 및 설치
if [ ! -d .venv ]; then
  "$PYTHON" -m venv .venv
fi
./.venv/bin/pip install --upgrade pip --quiet
./.venv/bin/pip install -e . --quiet
echo "패키지 설치 완료 (claude-real-video 포함)"

# 4. .env 준비
if [ ! -f .env ]; then
  cp .env.example .env
  echo ""
  echo "⚠️  .env 파일이 생성되었습니다. Anthropic API 키를 입력해 주세요:"
  echo "    open -e .env   (ANTHROPIC_API_KEY=sk-ant-... 형태로 입력)"
fi

echo ""
echo "=== 설치 완료 ==="
echo "사용법:"
echo "  source .venv/bin/activate"
echo "  ytvision \"https://www.youtube.com/watch?v=...\""
echo ""
echo "가상환경 활성화 없이 바로 쓰려면:"
echo "  ./.venv/bin/ytvision \"https://www.youtube.com/watch?v=...\""
