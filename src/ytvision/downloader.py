"""영상 메타데이터와 유튜브 자막(VTT)을 가져온다.

영상 파일 자체는 claude-real-video(crv)가 내려받는다. 여기서는 crv가 다루지 않는
유튜브 자동 자막(타임스탬프 포함)과 제목·채널 같은 메타데이터만 가볍게 받는다.
"""

from __future__ import annotations

import glob
import os
from dataclasses import dataclass

import yt_dlp


@dataclass
class VideoInfo:
    title: str
    channel: str
    duration: float  # seconds
    url: str
    subtitle_path: str | None


def fetch_info_and_subtitles(url: str, workdir: str) -> VideoInfo:
    os.makedirs(workdir, exist_ok=True)
    opts = {
        "skip_download": True,  # 영상은 crv가 받는다
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["ko", "ko-orig", "en", "en-orig"],
        "subtitlesformat": "vtt",
        "outtmpl": os.path.join(workdir, "subs.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)

    return VideoInfo(
        title=info.get("title") or "제목 없음",
        channel=info.get("channel") or info.get("uploader") or "",
        duration=float(info.get("duration") or 0),
        url=info.get("webpage_url") or url,
        subtitle_path=_find_subtitle(workdir),
    )


def _find_subtitle(workdir: str) -> str | None:
    vtts = sorted(glob.glob(os.path.join(workdir, "*.vtt")))
    for path in vtts:
        if ".ko" in os.path.basename(path):
            return path
    return vtts[0] if vtts else None
