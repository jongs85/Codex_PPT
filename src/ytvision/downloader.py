"""yt-dlp로 영상과 자막을 내려받는다."""

from __future__ import annotations

import glob
import os
from dataclasses import dataclass

import imageio_ffmpeg
import yt_dlp


@dataclass
class VideoInfo:
    video_path: str
    subtitle_path: str | None
    title: str
    channel: str
    duration: float  # seconds
    url: str


def download(url: str, workdir: str, max_height: int = 720) -> VideoInfo:
    os.makedirs(workdir, exist_ok=True)
    outtmpl = os.path.join(workdir, "video.%(ext)s")

    opts = {
        # 프레임 추출용이므로 영상 스트림만 받는다 (오디오 병합 불필요 → 빠르고 가벼움)
        "format": f"bv*[height<={max_height}]/b[height<={max_height}]/b",
        "outtmpl": outtmpl,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["ko", "ko-orig", "en", "en-orig"],
        "subtitlesformat": "vtt",
        "ffmpeg_location": imageio_ffmpeg.get_ffmpeg_exe(),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)

    video_path = _find_video(workdir)
    if video_path is None:
        raise RuntimeError("영상 파일 다운로드에 실패했습니다.")

    return VideoInfo(
        video_path=video_path,
        subtitle_path=_find_subtitle(workdir),
        title=info.get("title") or "제목 없음",
        channel=info.get("channel") or info.get("uploader") or "",
        duration=float(info.get("duration") or 0),
        url=info.get("webpage_url") or url,
    )


def _find_video(workdir: str) -> str | None:
    for path in sorted(glob.glob(os.path.join(workdir, "video.*"))):
        if not path.endswith(".vtt"):
            return path
    return None


def _find_subtitle(workdir: str) -> str | None:
    vtts = sorted(glob.glob(os.path.join(workdir, "*.vtt")))
    # 한국어 자막을 우선 선택
    for path in vtts:
        name = os.path.basename(path)
        if ".ko" in name:
            return path
    return vtts[0] if vtts else None
