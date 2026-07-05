"""ytvision CLI — claude-real-video로 화면을 '보고' Claude로 요약한다.

파이프라인:
  1. claude-real-video(crv): 영상 다운로드 → ffmpeg 장면 전환 감지로 프레임 추출
     → 픽셀 차이 기반 중복 제거 (정보 손실 없이 프레임 수 압축)
  2. yt-dlp: 유튜브 자동 자막(타임스탬프 포함) 별도 확보
  3. Claude(비전): 프레임 + 자막 → 화면 정보까지 반영된 한국어 요약
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import shutil
import sys
import tempfile

from dotenv import load_dotenv

from . import __version__
from .downloader import fetch_info_and_subtitles
from .summarizer import DEFAULT_MODEL, PREFILTER_MODEL, prefilter_frames, summarize
from .transcript import parse_vtt


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="ytvision",
        description="유튜브 영상을 자막뿐 아니라 화면(장면 전환 프레임)까지 분석해서 요약합니다.",
    )
    parser.add_argument("url", help="유튜브 영상 URL")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"사용할 Claude 모델 (기본: {DEFAULT_MODEL})")
    parser.add_argument("--max-frames", type=int, default=24, help="분석할 최대 프레임 수 (기본: 24)")
    parser.add_argument("--scene", type=float, default=0.30, help="장면 전환 감지 민감도 0~1 (기본: 0.30, 낮을수록 민감)")
    parser.add_argument("--dedup-threshold", type=float, default=10, help="중복 제거 임계값 %% (기본: 10, 높을수록 공격적으로 제거)")
    parser.add_argument("--two-stage", action="store_true",
                        help=f"2단계 분석: 저렴한 {PREFILTER_MODEL}가 먼저 프레임을 선별하고, 최종 모델은 선별된 프레임만 봄 (비용 절감)")
    parser.add_argument("-o", "--output", help="요약을 저장할 마크다운 파일 경로 (기본: summaries/<제목>.md)")
    parser.add_argument("--no-save", action="store_true", help="파일로 저장하지 않고 화면에만 출력")
    parser.add_argument("--version", action="version", version=f"ytvision {__version__}")
    args = parser.parse_args()

    load_dotenv()
    _check_prerequisites()

    from claude_real_video import process  # ffmpeg 확인 후에 import

    with tempfile.TemporaryDirectory(prefix="ytvision-") as workdir:
        print(f"[1/4] 메타데이터·자막 가져오는 중... ({args.url})")
        info = fetch_info_and_subtitles(args.url, os.path.join(workdir, "meta"))
        mins, secs = divmod(int(info.duration), 60)
        print(f"      → {info.title} ({mins}분 {secs}초)")

        print("[2/4] claude-real-video: 영상 다운로드 + 장면 전환 감지 + 중복 제거 중...")
        result = process(
            args.url,
            os.path.join(workdir, "crv"),
            scene=args.scene,
            dedup_threshold=args.dedup_threshold,
            max_frames=args.max_frames,
            do_transcribe=False,  # 자막은 위에서 유튜브 자동 자막으로 확보
        )
        frame_paths = sorted(glob.glob(os.path.join(result.frames_dir, "*.jpg")))
        if not frame_paths:
            print("오류: 프레임을 추출하지 못했습니다.", file=sys.stderr)
            sys.exit(1)
        print(f"      → 추출 {result.extracted_frames}프레임 → 중복 제거 후 {len(frame_paths)}프레임")

        print("[3/4] 자막 처리 중...")
        transcript = parse_vtt(info.subtitle_path) if info.subtitle_path else None
        print("      → 자막 확보" if transcript else "      → 자막 없음 (화면 중심으로 분석)")

        if args.two_stage and len(frame_paths) > 8:
            print(f"      {PREFILTER_MODEL}가 프레임 1차 선별 중...")
            selected = prefilter_frames(frame_paths)
            print(f"      → {len(frame_paths)} → {len(selected)}프레임으로 압축")
            frame_paths = selected

        print(f"[4/4] Claude({args.model})가 화면과 자막을 분석 중...")
        summary = summarize(info, frame_paths, transcript, model=args.model)

    print("\n" + "=" * 60 + "\n")
    print(summary)

    if not args.no_save:
        out_path = args.output or os.path.join("summaries", _safe_filename(info.title) + ".md")
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(summary + f"\n\n---\n원본 영상: {info.url}\n")
        print(f"\n요약 저장됨: {out_path}")


def _check_prerequisites() -> None:
    # 가상환경 bin 디렉토리를 PATH 앞에 추가 — crv가 yt-dlp CLI를 PATH에서 찾는다
    venv_bin = os.path.dirname(sys.executable)
    if venv_bin not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = venv_bin + os.pathsep + os.environ.get("PATH", "")

    missing = [t for t in ("ffmpeg", "ffprobe") if shutil.which(t) is None]
    if missing:
        tools = ", ".join(missing)
        print(
            f"오류: {tools}가 설치되어 있지 않습니다. claude-real-video의 장면 전환 감지에 필요합니다.\n"
            "  macOS:   brew install ffmpeg\n"
            "  Windows: winget install Gyan.FFmpeg  (설치 후 새 터미널 열기)\n"
            "설치 스크립트(scripts/setup-macos.sh 또는 scripts\\setup-windows.ps1)를 다시 실행해도 됩니다.",
            file=sys.stderr,
        )
        sys.exit(1)

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "오류: ANTHROPIC_API_KEY가 설정되어 있지 않습니다.\n"
            ".env 파일에 ANTHROPIC_API_KEY=sk-ant-... 를 추가하거나 환경변수로 설정하세요.",
            file=sys.stderr,
        )
        sys.exit(1)


def _safe_filename(title: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "_", title).strip()
    return name[:80] or "summary"


if __name__ == "__main__":
    main()
