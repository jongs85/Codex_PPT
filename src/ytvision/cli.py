"""ytvision CLI — 유튜브 링크를 받아 화면까지 분석한 요약을 출력한다."""

from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile

from dotenv import load_dotenv

from . import __version__
from .downloader import download
from .frames import extract_frames
from .summarizer import DEFAULT_MODEL, summarize
from .transcript import parse_vtt


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="ytvision",
        description="유튜브 영상을 자막뿐 아니라 화면(프레임)까지 분석해서 요약합니다.",
    )
    parser.add_argument("url", help="유튜브 영상 URL")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"사용할 Claude 모델 (기본: {DEFAULT_MODEL})")
    parser.add_argument("--max-frames", type=int, default=16, help="분석할 최대 프레임 수 (기본: 16)")
    parser.add_argument("-o", "--output", help="요약을 저장할 마크다운 파일 경로 (기본: summaries/<제목>.md)")
    parser.add_argument("--no-save", action="store_true", help="파일로 저장하지 않고 화면에만 출력")
    parser.add_argument("--version", action="version", version=f"ytvision {__version__}")
    args = parser.parse_args()

    load_dotenv()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "오류: ANTHROPIC_API_KEY가 설정되어 있지 않습니다.\n"
            ".env 파일에 ANTHROPIC_API_KEY=sk-ant-... 를 추가하거나 환경변수로 설정하세요.",
            file=sys.stderr,
        )
        sys.exit(1)

    with tempfile.TemporaryDirectory(prefix="ytvision-") as workdir:
        print(f"[1/4] 영상 다운로드 중... ({args.url})")
        info = download(args.url, workdir)
        mins, secs = divmod(int(info.duration), 60)
        print(f"      → {info.title} ({mins}분 {secs}초)")

        print("[2/4] 화면 프레임 추출 중...")
        frames = extract_frames(
            info.video_path, info.duration,
            os.path.join(workdir, "frames"),
            max_frames=args.max_frames,
        )
        print(f"      → {len(frames)}개 프레임 추출")

        print("[3/4] 자막 처리 중...")
        transcript = parse_vtt(info.subtitle_path) if info.subtitle_path else None
        print("      → 자막 확보" if transcript else "      → 자막 없음 (화면 중심으로 분석)")

        print(f"[4/4] Claude({args.model})가 화면과 자막을 분석 중...")
        summary = summarize(info, frames, transcript, model=args.model)

    print("\n" + "=" * 60 + "\n")
    print(summary)

    if not args.no_save:
        out_path = args.output or os.path.join("summaries", _safe_filename(info.title) + ".md")
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(summary + f"\n\n---\n원본 영상: {info.url}\n")
        print(f"\n요약 저장됨: {out_path}")


def _safe_filename(title: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "_", title).strip()
    return name[:80] or "summary"


if __name__ == "__main__":
    main()
