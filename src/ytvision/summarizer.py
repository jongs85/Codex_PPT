"""프레임 이미지 + 자막을 Claude에 보내 화면 내용까지 반영된 요약을 생성한다."""

from __future__ import annotations

import base64

import anthropic

from .downloader import VideoInfo
from .frames import Frame

DEFAULT_MODEL = "claude-opus-4-8"

SYSTEM_PROMPT = """\
당신은 영상 분석 전문가입니다. 유튜브 영상의 실제 화면 프레임들과 자막을 함께 받아,
자막만으로는 알 수 없는 시각 정보(화면에 표시된 차트, 코드, 슬라이드, 자료 화면, 시연 장면,
텍스트 오버레이, 인물의 행동 등)까지 반영한 요약을 작성합니다.

원칙:
- 프레임 이미지를 실제로 관찰하고, 화면에서만 확인 가능한 정보를 요약에 적극 포함하세요.
- 각 프레임에 표기된 타임스탬프를 활용해 주요 내용의 등장 시점을 표기하세요.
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
(불릿 5~10개, 각 항목에 관련 타임스탬프 표기)

## 타임라인
(구간별 흐름: `MM:SS — 내용` 형식)

## 화면에서만 확인되는 정보
(자막에는 없지만 화면에 나온 차트/코드/슬라이드/시연/텍스트 등. 없으면 "없음")

## 총평
(2~3문장)
"""


def summarize(
    info: VideoInfo,
    frames: list[Frame],
    transcript: str | None,
    model: str = DEFAULT_MODEL,
    api_key: str | None = None,
) -> str:
    client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()

    content: list[dict] = [
        {
            "type": "text",
            "text": (
                f"영상 제목: {info.title}\n"
                f"채널: {info.channel}\n"
                f"길이: {int(info.duration // 60)}분 {int(info.duration % 60)}초\n"
                f"URL: {info.url}\n\n"
                f"아래는 영상에서 추출한 {len(frames)}개의 프레임입니다."
            ),
        }
    ]

    for frame in frames:
        content.append({"type": "text", "text": f"[{frame.label} 시점 화면]"})
        content.append(
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": "image/jpeg",
                    "data": _b64(frame.path),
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


def _b64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode("utf-8")
