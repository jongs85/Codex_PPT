"""claude-real-video가 추출한 장면 프레임 + 자막을 Claude에 보내 요약을 생성한다."""

from __future__ import annotations

import base64
import re

import anthropic

from .downloader import VideoInfo

DEFAULT_MODEL = "claude-opus-4-8"
PREFILTER_MODEL = "claude-haiku-4-5"

SYSTEM_PROMPT = """\
당신은 영상 분석 전문가입니다. 유튜브 영상의 실제 화면 프레임들과 자막을 함께 받아,
자막만으로는 알 수 없는 시각 정보(화면에 표시된 차트, 코드, 슬라이드, 자료 화면, 시연 장면,
텍스트 오버레이, 인물의 행동 등)까지 반영한 요약을 작성합니다.

프레임은 ffmpeg 장면 전환 감지로 추출되고 픽셀 차이 기반 중복 제거를 거친 것으로,
시간 순서대로 정렬되어 있으며 각 프레임은 영상에서 의미 있는 시각적 변화가 일어난
장면을 대표합니다.

원칙:
- 프레임 이미지를 실제로 관찰하고, 화면에서만 확인 가능한 정보를 요약에 적극 포함하세요.
- 자막의 타임스탬프를 활용해 주요 내용의 등장 시점을 표기하세요.
- 자막과 화면이 서로 보완되도록 통합하되, 화면에서 읽은 구체적 수치·텍스트·시각 자료는
  "화면 기준"임을 알 수 있게 서술하세요.
- 프레임에 보이지 않는 내용을 지어내지 마세요.
"""

USER_INSTRUCTION = """\
위 프레임들과 자막을 바탕으로 이 영상을 요약해 주세요. 출력은 한국어 마크다운으로,
다음 구조를 따라 주세요.

# (영상 제목)

## 한 줄 요약

## 핵심 내용
(불릿 5~10개, 자막 타임스탬프가 있으면 관련 시점 표기)

## 타임라인
(구간별 흐름: `MM:SS — 내용` 형식. 자막 타임스탬프와 장면 순서를 근거로 작성)

## 화면에서만 확인되는 정보
(자막에는 없지만 화면에 나온 차트/코드/슬라이드/시연/텍스트 등. 없으면 "없음")

## 총평
(2~3문장)
"""


def summarize(
    info: VideoInfo,
    frame_paths: list[str],
    transcript: str | None,
    model: str = DEFAULT_MODEL,
) -> str:
    client = anthropic.Anthropic()

    content: list[dict] = [
        {
            "type": "text",
            "text": (
                f"영상 제목: {info.title}\n"
                f"채널: {info.channel}\n"
                f"길이: {int(info.duration // 60)}분 {int(info.duration % 60)}초\n"
                f"URL: {info.url}\n\n"
                f"아래는 장면 전환 감지 + 중복 제거로 추출한 {len(frame_paths)}개의 "
                f"프레임입니다 (시간 순서)."
            ),
        }
    ]

    for i, path in enumerate(frame_paths, 1):
        content.append({"type": "text", "text": f"[장면 {i}/{len(frame_paths)}]"})
        content.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": _b64(path),
                },
            }
        )

    if transcript:
        content.append({"type": "text", "text": f"--- 자막 ---\n{transcript}"})
    else:
        content.append(
            {"type": "text", "text": "--- 자막 ---\n(자막이 없는 영상입니다. 화면 정보 중심으로 요약하세요.)"}
        )

    content.append({"type": "text", "text": USER_INSTRUCTION})

    with client.messages.stream(
        model=model,
        max_tokens=16000,
        thinking={"type": "adaptive"},
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": content}],
    ) as stream:
        response = stream.get_final_message()

    return "\n".join(
        block.text for block in response.content if block.type == "text"
    ).strip()


def prefilter_frames(frame_paths: list[str]) -> list[str]:
    """2단계 분석의 1차: 저렴한 Haiku가 전체 프레임을 훑고 요약에 필요한
    프레임만 골라낸다. 최종 요약 모델(Opus)은 선별된 프레임만 본다."""
    client = anthropic.Anthropic()

    content: list[dict] = []
    for i, path in enumerate(frame_paths, 1):
        content.append({"type": "text", "text": f"[프레임 {i}]"})
        content.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": _b64(path),
                },
            }
        )
    content.append(
        {
            "type": "text",
            "text": (
                "위 프레임들은 한 영상에서 시간 순서로 추출된 것입니다. "
                "영상 요약에 꼭 필요한 프레임만 고르세요.\n"
                "선정 기준: 화면 속 텍스트·차트·코드·슬라이드·시연 등 시각 정보가 있는 프레임, "
                "새로운 장면/구간이 시작되는 프레임. 서로 비슷한 프레임 중에서는 하나만.\n"
                f"전체({len(frame_paths)}개)의 절반 이하로 고르되, 최소 6개는 유지하세요.\n"
                "출력은 선택한 프레임 번호만 쉼표로 구분해 한 줄로 쓰세요. 예: 1,3,7,12"
            ),
        }
    )

    response = client.messages.create(
        model=PREFILTER_MODEL,
        max_tokens=200,
        messages=[{"role": "user", "content": content}],
    )
    text = "".join(b.text for b in response.content if b.type == "text")
    indices = sorted({int(n) for n in re.findall(r"\d+", text) if 1 <= int(n) <= len(frame_paths)})

    if len(indices) < 4:  # 선별 실패로 판단 → 전체 사용
        return frame_paths
    return [frame_paths[i - 1] for i in indices]


def _b64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode("utf-8")
