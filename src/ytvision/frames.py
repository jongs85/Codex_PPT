"""ffmpeg(imageio-ffmpeg 내장 바이너리)로 영상에서 키프레임을 추출한다."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass

import imageio_ffmpeg


@dataclass
class Frame:
    timestamp: float  # seconds
    path: str

    @property
    def label(self) -> str:
        m, s = divmod(int(self.timestamp), 60)
        h, m = divmod(m, 60)
        return f"{h:d}:{m:02d}:{s:02d}" if h else f"{m:d}:{s:02d}"


def extract_frames(
    video_path: str,
    duration: float,
    out_dir: str,
    max_frames: int = 16,
    max_width: int = 1024,
) -> list[Frame]:
    """영상 전체에 걸쳐 균등한 시점의 프레임을 뽑는다. 타임스탬프가 명확해서
    요약에 시각 정보의 등장 시점을 정확히 표기할 수 있다."""
    os.makedirs(out_dir, exist_ok=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    if duration <= 0:
        duration = _probe_duration(ffmpeg, video_path)

    # 40초당 1장 기준, 최소 6장 ~ 최대 max_frames장
    n = max(6, min(max_frames, int(duration // 40) or 6))
    start, end = duration * 0.02, duration * 0.98
    step = (end - start) / max(n - 1, 1)
    times = [start + i * step for i in range(n)]

    frames: list[Frame] = []
    for i, t in enumerate(times):
        out_path = os.path.join(out_dir, f"frame_{i:03d}.jpg")
        cmd = [
            ffmpeg, "-y", "-loglevel", "error",
            "-ss", f"{t:.2f}", "-i", video_path,
            "-frames:v", "1",
            "-vf", f"scale='min({max_width},iw)':-2",
            "-q:v", "3",
            out_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode == 0 and os.path.exists(out_path):
            frames.append(Frame(timestamp=t, path=out_path))

    if not frames:
        raise RuntimeError("영상에서 프레임을 추출하지 못했습니다.")
    return frames


def _probe_duration(ffmpeg: str, video_path: str) -> float:
    """ffprobe 없이 ffmpeg 출력에서 Duration을 읽는다."""
    result = subprocess.run(
        [ffmpeg, "-i", video_path], capture_output=True, text=True
    )
    for line in result.stderr.splitlines():
        line = line.strip()
        if line.startswith("Duration:"):
            hms = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = hms.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 600.0  # 알 수 없으면 10분으로 가정
