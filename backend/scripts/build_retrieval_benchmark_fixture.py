"""Build the checked-in, offline 100-scenario retrieval fixture.

The 60 coverage scenarios quote the existing official-case summaries so they
measure catalog and scoring coverage without inventing new scam facts.  The
remaining scenarios are deliberately sparse or cross-family boundary inputs.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.retrieval import CHANNEL_LABELS, load_case_records


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "tests" / "fixtures" / "retrieval_benchmark_100.json"
INTEGRATION_FIXTURE = ROOT / "tests" / "fixtures" / "evaluation_benchmark.json"


def channels_for(case) -> list[str]:
    reverse = {"sms": "message", "messenger": "message", "phone": "phone", "email": "email", "web_qr": "web_qr", "app": "app", "social": "social_trade", "marketplace": "social_trade"}
    result = []
    for value in case.profile.contact_channels:
        channel = reverse.get(value)
        if channel and channel not in result:
            result.append(channel)
    return result or ["other"]


def request(*, text: str, channels: list[str] | None = None) -> dict:
    return {
        "situation": "suspicious",
        "channels": channels or ["other"],
        "answers": {"financial_loss": "none", "exposed_info": ["none"]},
        "additional_info": {},
        "ocr_text": text,
    }


def balanced_cases(limit: int = 60):
    grouped = defaultdict(list)
    for case in load_case_records(require_profile=True):
        family = case.profile.fraud_family[0] if case.profile.fraud_family else "other"
        grouped[family].append(case)
    selected = []
    while len(selected) < limit and any(grouped.values()):
        for family in sorted(grouped):
            if grouped[family] and len(selected) < limit:
                selected.append(grouped[family].pop(0))
    return selected


def build() -> dict:
    scenarios = []
    catalog_cases = balanced_cases()
    for index, case in enumerate(catalog_cases, start=1):
        scenarios.append({
            "id": f"coverage_{index:02d}_{case.case_id}",
            "group": "representative_fraud",
            "description": f"공식 사례 요약 기반 카탈로그 커버리지: {case.title}",
            "source_case_id": case.case_id,
            "request": request(text=case.case_summary, channels=channels_for(case)),
            "retrieval_expectation": {"acceptable_case_ids": [case.case_id], "forbidden_case_ids": [], "expect_no_case": False},
        })

    integration = json.loads(INTEGRATION_FIXTURE.read_text(encoding="utf-8"))["scenarios"]
    all_cases = load_case_records(require_profile=True)
    all_ids = [case.case_id for case in all_cases]
    for index, scenario in enumerate([item for item in integration if item["kind"] == "fraud"], start=1):
        allowed = scenario["retrieval_expectation"]["acceptable_case_ids"]
        forbidden = next(case_id for case_id in all_ids if case_id not in allowed)
        scenarios.append({
            "id": f"boundary_{index:02d}_{scenario['id']}",
            "group": "hard_negative",
            "description": f"기존 검수 입력의 교차유형 오검색 방지: {scenario['description']}",
            "request": scenario["request"],
            "retrieval_expectation": {"acceptable_case_ids": allowed, "forbidden_case_ids": [forbidden], "expect_no_case": False},
        })

    scenarios.extend([
        {"id": "boundary_19_card_delivery_vs_delivery_smishing", "group": "hard_negative", "description": "카드 배송을 사칭한 전화와 일반 택배 스미싱을 구분", "request": request(text="카드가 배송된다는 전화 뒤 고객센터 앱 설치를 요구받았어요.", channels=["phone"]), "retrieval_expectation": {"acceptable_case_ids": ["kisa_card_delivery_remote_control_001", "kisa_ecommerce_delivery_fake_callcenter_001"], "forbidden_case_ids": ["kisa_smishing_delivery_001"], "expect_no_case": False}},
        {"id": "boundary_20_loan_repayment_vs_safe_account", "group": "hard_negative", "description": "대출 상환 사기와 수사기관 안전계좌 사칭을 구분", "request": request(text="기존 대출을 갚아야 저금리 대출이 가능하다며 다른 계좌 송금을 요구했어요.", channels=["phone"]), "retrieval_expectation": {"acceptable_case_ids": ["police_loan_impersonation_001", "police_contract_breach_cash_repayment_001"], "forbidden_case_ids": ["police_government_impersonation_001"], "expect_no_case": False}},
    ])

    normal_texts = [
        "택배 도착 예정 안내를 받았지만 링크도 금전 요구도 없었어요.",
        "은행 공식 앱에서 제가 직접 로그인한 알림을 확인했어요.",
        "중고거래 플랫폼 안의 안전결제로 물건값을 결제했어요.",
        "친구와 통화한 뒤 직접 계좌번호를 확인하고 소액을 보냈어요.",
        "카드사 공식 앱에서 제가 사용한 결제 내역을 확인했어요.",
        "회사에서 보낸 정상 회의 초대 이메일을 받았어요.",
        "공공기관 홈페이지를 직접 방문해 지원금 신청 안내를 읽었어요.",
        "가상자산 거래소 공식 앱에서 본인이 요청한 비밀번호 변경 알림을 받았어요.",
        "구매한 쇼핑몰에서 송장번호만 안내받았어요.",
        "거래 상대방과 직거래 장소와 시간을 정했지만 결제는 아직 하지 않았어요.",
        "모르는 번호의 부재중 전화만 있고 통화하거나 문자를 받지는 않았어요.",
        "뉴스 기사에서 보이스피싱 예방 방법을 읽었어요.",
        "지인이 보낸 사진을 받았지만 링크나 앱 설치 요청은 없었어요.",
        "금융기관 대표번호를 인터넷에서 찾아 문의했어요.",
        "상품권을 선물받았지만 핀번호를 누구에게도 전달하지 않았어요.",
    ]
    for index, text in enumerate(normal_texts, start=1):
        scenarios.append({"id": f"normal_{index:02d}", "group": "normal_or_sparse", "description": "위험 행동이 확인되지 않은 정상·정보 부족 입력", "request": request(text=text), "retrieval_expectation": {"acceptable_case_ids": [], "forbidden_case_ids": [], "expect_no_case": True}})

    catalog_miss_texts = [
        "AI 영상으로 만든 유명 의사가 희귀병 치료 후원금을 보내 달라고 라이브 방송에서 요구했어요.",
        "메타버스 토지 환불을 받으려면 NFT를 먼저 전송하라는 해외 고객센터 채팅을 받았어요.",
        "스마트워치 건강보험 환급을 받으려면 기기 인증용 블루투스 앱을 설치하라고 했어요.",
        "생성형 AI로 만든 학교 선생님 목소리가 학부모 단체방에서 긴급 회비를 요구했어요.",
        "무인점포 분실물 보상금을 준다며 얼굴 인식 영상과 계좌 인증을 요구하는 메시지를 받았어요.",
    ]
    for index, text in enumerate(catalog_miss_texts, start=1):
        scenarios.append({"id": f"catalog_miss_{index:02d}", "group": "catalog_miss", "description": "내부 사례 부족 시 외부 공식 검색 후보가 되는 신종·희소 입력", "request": request(text=text), "retrieval_expectation": {"acceptable_case_ids": [], "forbidden_case_ids": [], "expect_no_case": True}})

    assert len(scenarios) == 100
    return {"version": "2.0", "scenarios": scenarios}


if __name__ == "__main__":
    OUTPUT.write_text(json.dumps(build(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
