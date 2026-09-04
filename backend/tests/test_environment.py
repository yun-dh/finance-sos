import os

from app.environment import load_server_environment


def test_local_environment_loads_backend_first_and_root_as_fallback(monkeypatch, tmp_path) -> None:
    backend_env = tmp_path / "backend.env"
    repository_env = tmp_path / "repository.env"
    backend_env.write_text(
        "FINANCE_SOS_TEST_BACKEND=backend-value\nFINANCE_SOS_TEST_SHARED=backend\n",
        encoding="utf-8",
    )
    repository_env.write_text(
        "FINANCE_SOS_TEST_ROOT=root-value\nFINANCE_SOS_TEST_SHARED=root\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("FINANCE_SOS_TEST_BACKEND", raising=False)
    monkeypatch.delenv("FINANCE_SOS_TEST_ROOT", raising=False)
    monkeypatch.delenv("FINANCE_SOS_TEST_SHARED", raising=False)

    load_server_environment(backend_env, repository_env)

    assert os.environ["FINANCE_SOS_TEST_BACKEND"] == "backend-value"
    assert os.environ["FINANCE_SOS_TEST_ROOT"] == "root-value"
    assert os.environ["FINANCE_SOS_TEST_SHARED"] == "backend"
    os.environ.pop("FINANCE_SOS_TEST_BACKEND", None)
    os.environ.pop("FINANCE_SOS_TEST_ROOT", None)
    os.environ.pop("FINANCE_SOS_TEST_SHARED", None)


def test_exported_environment_keeps_highest_precedence(monkeypatch, tmp_path) -> None:
    backend_env = tmp_path / "backend.env"
    repository_env = tmp_path / "repository.env"
    backend_env.write_text("FINANCE_SOS_TEST_EXPORTED=backend-file\n", encoding="utf-8")
    repository_env.write_text("FINANCE_SOS_TEST_EXPORTED=root-file\n", encoding="utf-8")
    monkeypatch.setenv("FINANCE_SOS_TEST_EXPORTED", "exported-value")

    load_server_environment(backend_env, repository_env)

    assert os.environ["FINANCE_SOS_TEST_EXPORTED"] == "exported-value"
