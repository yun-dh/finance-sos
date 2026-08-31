import json
from pathlib import Path

from app.services.case_profile import CASE_PROFILE_FIELDS
from app.schemas import AnalyzeRequest
from app.services.retrieval import case_profile_for, load_case_records


TAXONOMY_PATH = Path(__file__).parents[1] / "data" / "cases" / "fraud_taxonomy.json"
COVERAGE_PATH = Path(__file__).parent / "fixtures" / "case_catalog_coverage.json"


def test_official_cases_have_structured_profiles() -> None:
    cases = load_case_records()

    assert len(cases) >= 40
    assert all(
        set(CASE_PROFILE_FIELDS) == set(case.profile.as_dict())
        for case in cases
    )
    assert all(
        isinstance(value, tuple)
        for case in cases
        for value in case.profile.as_dict().values()
    )


def test_structured_profiles_capture_core_case_dimensions() -> None:
    cases = {case.case_id: case for case in load_case_records()}

    isolation_case = cases["fsc_safety_account_001"].profile
    assert "institution_impersonation" in isolation_case.fraud_family
    assert "law_enforcement" in isolation_case.impersonated_entity
    assert isolation_case.requested_actions == ()
    assert "criminal_involvement" in isolation_case.lure

    malicious_app = cases["police_malicious_app_001"].profile
    assert "malicious_app" in malicious_app.attack_techniques
    assert "mobile_device" in malicious_app.target_assets
    assert "install_app" in malicious_app.requested_actions


def test_official_profile_values_are_defined_in_taxonomy() -> None:
    taxonomy = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    allowed_values = {
        field: set(definition["values"])
        for field, definition in taxonomy["fields"].items()
    }

    assert tuple(allowed_values) == CASE_PROFILE_FIELDS
    for case in load_case_records(require_profile=True):
        for field, values in case.profile.as_dict().items():
            assert set(values).issubset(allowed_values[field]), (
                case.case_id,
                field,
                set(values).difference(allowed_values[field]),
            )


def test_case_catalog_meets_submission_coverage_contract() -> None:
    coverage = json.loads(COVERAGE_PATH.read_text(encoding="utf-8"))
    cases = load_case_records(require_profile=True)

    assert len(cases) >= coverage["minimum_total"]

    fraud_family_counts: dict[str, int] = {}
    contact_channels: set[str] = set()
    requested_actions: set[str] = set()
    for case in cases:
        primary_family = case.profile.fraud_family[0]
        fraud_family_counts[primary_family] = fraud_family_counts.get(primary_family, 0) + 1
        contact_channels.update(case.profile.contact_channels)
        requested_actions.update(case.profile.requested_actions)

    for fraud_family, minimum in coverage["minimum_by_fraud_family"].items():
        assert fraud_family_counts.get(fraud_family, 0) >= minimum, (
            fraud_family,
            fraud_family_counts.get(fraud_family, 0),
            minimum,
        )

    assert set(coverage["required_contact_channels"]).issubset(contact_channels)
    assert set(coverage["required_requested_actions"]).issubset(requested_actions)


def test_rule_profile_identifies_crypto_exchange_login_phishing() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["email"],
            ocr_text="가상자산 거래소에서 새 기기 로그인이 감지됐다며 OTP 인증번호를 입력하라는 이메일을 받았어요.",
        )
    )

    assert "crypto_asset_fraud" in profile.fraud_family
    assert "crypto_exchange" in profile.impersonated_entity
    assert "identity_verification" in profile.lure
    assert "credentials" in profile.target_assets


def test_rule_profile_identifies_public_support_app_install_scam() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            ocr_text="정부 지원금 대상 조회를 위해 링크를 누르고 전용 앱을 설치하라고 했어요.",
        )
    )

    assert "institution_impersonation" in profile.fraud_family
    assert "public_agency" in profile.impersonated_entity
    assert "government_policy" in profile.lure
    assert "install_app" in profile.requested_actions


def test_rule_profile_identifies_card_delivery_remote_control_scam() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["phone"],
            ocr_text="카드 배송 기사라며 고객센터 앱 설치와 원격제어를 요구했어요.",
        )
    )

    assert "payment_fraud" in profile.fraud_family
    assert "card_company" in profile.impersonated_entity
    assert "payment_alert" in profile.lure
    assert "remote_control" in profile.requested_actions


def test_rule_profile_does_not_classify_self_initiated_official_crypto_action() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["other"],
            ocr_text="가상자산 거래소 공식 앱에서 본인이 요청한 비밀번호 변경 알림을 받았어요.",
        )
    )

    assert "crypto_asset_fraud" not in profile.fraud_family


def test_rule_profile_identifies_high_pay_cash_collector_recruitment() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["phone"],
            ocr_text="고액 아르바이트를 하면 현금을 전달하는 일이라고 모집했어요.",
        )
    )

    assert "money_mule_recruitment" in profile.fraud_family
    assert "job_offer" in profile.lure
    assert "cash_delivery" in profile.requested_actions


def test_rule_profile_identifies_rental_fake_landlord_transfer() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["social_trade"],
            ocr_text="전세대출을 위해 가짜 임대인 계좌로 계약금을 송금하라고 했어요.",
        )
    )

    assert "rental_fraud" in profile.fraud_family
    assert "rental_listing" in profile.lure
    assert "transfer_money" in profile.requested_actions


def test_rule_profile_identifies_delivery_cancel_refund_account_phishing() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            ocr_text="배송취소 환불을 해준다며 계좌번호를 입력하라는 링크를 받았어요.",
        )
    )

    assert "delivery_scam" in profile.fraud_family
    assert "delivery_company" in profile.impersonated_entity
    assert "compensation" in profile.lure


def test_rule_profile_identifies_voucher_pin_family_impersonation() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            ocr_text="지인이라며 문화상품권을 구매하고 핀번호를 보내 달라고 했어요.",
        )
    )

    assert "family_impersonation" in profile.fraud_family
    assert "voucher_pin" in profile.requested_actions


def test_rule_profile_ignores_voucher_when_pin_was_not_shared() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["other"],
            ocr_text="상품권을 선물받았지만 핀번호를 누구에게도 전달하지 않았어요.",
        )
    )

    assert "family_impersonation" not in profile.fraud_family


def test_rule_profile_identifies_loss_recovery_crypto_fee() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["message"],
            ocr_text="가상자산 피해를 환급해준다며 지갑 개설 수수료를 먼저 내라고 했어요.",
        )
    )

    assert "crypto_asset_fraud" in profile.fraud_family
    assert "loss_recovery" in profile.lure
    assert "pay_fee" in profile.requested_actions


def test_rule_profile_identifies_off_platform_trade_payment() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["social_trade"],
            ocr_text="중고거래 안전결제 밖의 개인 계좌로 재입금하라고 판매자가 요구했어요.",
        )
    )

    assert "online_trade_fraud" in profile.fraud_family
    assert "off_platform_payment" in profile.requested_actions


def test_case_profile_uses_question_bank_answers_for_law_enforcement_loan_scam() -> None:
    profile = case_profile_for(
        AnalyzeRequest(
            situation="suspicious",
            channels=["phone"],
            answers={
                "caller_claim": "law_enforcement",
                "requested_action": ["loan_repayment", "info_or_code"],
            },
        )
    )

    assert "institution_impersonation" in profile.fraud_family
    assert "law_enforcement" in profile.impersonated_entity
    assert "repay_loan" in profile.requested_actions
