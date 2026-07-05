"""VTT 자막을 타임스탬프가 달린 평문으로 변환한다."""

from __future__ import annotations

import re

_TIME_RE = re.compile(r"(\d{2}):(\d{2}):(\d{2})[.,](\d{3})\s*-->")
_TAG_RE = re.compile(r"<[^>]+>")

MAX_CHARS = 30_000


def parse_vtt(path: str) -> str:
    """VTT를 '[M:SS] 대사' 줄들로 변환. 자동 자막의 중복 줄은 제거한다."""
    with open(path, encoding="utf-8", errors="replace") as f:
        content = f.read()

    lines: list[str] = []
    last_text = ""
    current_ts: str | None = None

    for raw in content.splitlines():
        raw = raw.strip()
        m = _TIME_RE.match(raw)
        if m:
            h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3))
            total_min = h * 60 + mi
            current_ts = f"{total_min}:{s:02d}"
            continue
        if not raw or raw == "WEBVTT" or raw.startswith(("NOTE", "Kind:", "Language:", "STYLE")):
            continue
        if raw.isdigit():
            continue
        text = _TAG_RE.sub("", raw).strip()
        if not text or text == last_text:
            continue
        last_text = text
        prefix = f"[{current_ts}] " if current_ts else ""
        lines.append(prefix + text)
        current_ts = None

    transcript = "\n".join(lines)
    if len(transcript) > MAX_CHARS:
        # 너무 길면 앞·뒤를 유지하고 중간을 줄인다
        head = transcript[: MAX_CHARS // 2]
        tail = transcript[-MAX_CHARS // 2 :]
        transcript = head + "\n\n... (중간 자막 생략) ...\n\n" + tail
    return transcript
