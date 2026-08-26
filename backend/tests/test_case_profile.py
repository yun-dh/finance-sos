import json
from pathlib import Path

from app.services.case_profile import CASE_PROFILE_FIELDS
from app.services.retrieval import load_case_records


TAXONOMY_PATH = Path(__file__).parents[1] / "data" / "cases" / "fraud_taxonomy.json"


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

    safety_account = cases["fsc_safety_account_001"].profile
    assert "institution_impersonation" in safety_account.fraud_family
    assert "law_enforcement" in safety_account.impersonated_entity
    assert "transfer_money" in safety_account.requested_actions
    assert "bank_transfer" in safety_account.payment_methods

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
