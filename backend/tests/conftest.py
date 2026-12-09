"""Provider tests use temporary configuration even when a developer has live keys."""
import pytest
from backend import settings

@pytest.fixture(autouse=True)
def isolated_provider_environment(monkeypatch, tmp_path):
    for name in ("OPENROUTER_API_KEY","OPENROUTER_API_KEYS","EKAYANTRA_VISION_MODELS","EKAYANTRA_FREE_ONLY",
                 "CLOUDFLARE_ACCOUNT_ID","CLOUDFLARE_API_TOKEN","NVIDIA_API_KEY","GROQ_API_KEY",
                 "GOOGLE_AI_STUDIO_API_KEY","EKAYANTRA_LOCAL_VISION","EKAYANTRA_SEED_DIR","EKAYANTRA_HOSTED_DEMO"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(settings, "LOCAL_FILE", tmp_path / "test.env")

