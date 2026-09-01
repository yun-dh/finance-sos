"""Short, evidence-bound current-situation summaries for the result screen."""

from __future__ import annotations

import json
import os

import httpx

from app.schemas import AnalyzeRequest
from app.services.llm_case_profile import (
    HTTP_TIMEOUT_SECONDS,
    LUNA_MODEL,
    OPENAI_RESPONSES_URL,
    response_output_text,
    sanitize_profile_input,
)


CHANNEL_LABELS = {
    "message": "문자·메신저",
    "phone": "전화",
    "email": "이메일",
    "web_qr": "웹사이트·QR코드",
    "app": "앱",
    "social_trade": "SNS·온라인 거래",
    "other": "기타 경로",
}
REQUESTED_ACTION_LABELS = {
    "transfer_or_withdrawal": "송금·계좌이체",
    "loan_repayment": "대출금 상환",
    "upfront_fee": "보증금·수수료 선입금",
    "info_or_code": "개인정보·인증번호 입력",
    "app_or_remote": "앱 설치·원격제어",
    "secrecy_or_isolation": "통화 유지·비밀 유지",
}


def fallback_situation_summary(request: AnalyzeRequest) -> str:
    channels = request.channels or ([request.channel] if request.channel else [])
    channel_text = ", ".join(CHANNEL_LABELS.get(channel, channel) for channel in channels)
    prefix = f"{channel_text}를 통해 " if channel_text else ""

    requested = request.answers.get("requested_action", [])
    requested_values = requested if isinstance(requested, list) else [requested]
    actions = [REQUESTED_ACTION_LABELS[value] for value in requested_values if value in REQUESTED_ACTION_LABELS]
    if actions:
        return f"{prefix}{', '.join(actions)}을 요구받은 상황으로 확인돼요. 실제로 실행하거나 전달했는지는 입력한 답변을 기준으로 추가 확인이 필요해요."
    if request.additional_info.get("description", "").strip() or request.ocr_text.strip():
        return f"{prefix}상대방의 요청 내용을 확인 중이에요. 자료에 나온 사실과 직접 입력한 답변을 기준으로 안내를 준비했어요."
    return f"{prefix}입력한 정보로 상황을 확인 중이에요. 추가 행동은 멈추고, 필요한 경우 공식 채널로 직접 확인하세요."


def _summary_context(request: AnalyzeRequest) -> str:
    channels = request.channels or ([request.channel] if request.channel else [])
    answer_lines = []
    for key, value in request.answers.items():
        values = value if isinstance(value, list) else [value]
        answer_lines.append(f"{key}: {', '.join(str(item) for item in values)}")
    note_lines = [
        f"{key}: {value.strip()}"
        for key, value in request.answer_notes.items()
        if isinstance(value, str) and value.strip()
    ]
    return "\n".join(
        part for part in (
            f"연락 경로: {', '.join(CHANNEL_LABELS.get(channel, channel) for channel in channels)}",
            "사용자 답변:\n" + "\n".join(answer_lines) if answer_lines else "",
            "사용자 직접 설명:\n" + "\n".join(note_lines) if note_lines else "",
            "마스킹된 자료·직접입력:\n" + sanitize_profile_input(request) if sanitize_profile_input(request) else "",
        ) if part
    )[:5000]


class LunaSituationSummarizer:
    def __init__(self, *, client: httpx.Client | None = None) -> None:
        self.client = client

    def summarize(self, request: AnalyzeRequest) -> str:
        fallback = fallback_situation_summary(request)
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        context = _summary_context(request)
        if not api_key or not context:
            return fallback
        try:
            response = self._post(api_key, context)
            response.raise_for_status()
            payload = response.json()
            parsed = json.loads(response_output_text(payload))
            summary = str(parsed.get("summary", "")).strip() if isinstance(parsed, dict) else ""
        except (httpx.HTTPError, ValueError, TypeError, json.JSONDecodeError):
            return fallback
        if not 10 <= len(summary) <= 420:
            return fallback
        return summary

    def _post(self, api_key: str, context: str) -> httpx.Response:
        payload = {
            "model": LUNA_MODEL,
            "input": [
                {
                    "role": "system",
                    "content": (
                        "Return JSON only: {summary: string}. Write 2 or 3 concise Korean sentences. "
                        "Summarize only explicit user answers and supplied text. Do not infer or state that money was sent, "
                        "information was shared, a link was clicked, an app was installed, or damage occurred unless explicitly supplied. "
                        "Do not include names, phone numbers, account numbers, URLs, or instructions."
                    ),
                },
                {"role": "user", "content": context},
            ],
            "text": {"format": {"type": "json_object"}},
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        if self.client is not None:
            return self.client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=HTTP_TIMEOUT_SECONDS)
        with httpx.Client() as client:
            return client.post(OPENAI_RESPONSES_URL, headers=headers, json=payload, timeout=HTTP_TIMEOUT_SECONDS)
