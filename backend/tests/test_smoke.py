from backend.domain.models import Base
from backend.main import app


def test_backend_app_and_models_load() -> None:
    assert app.title == "German Anki Helper API"
    assert "generated_cards" in Base.metadata.tables
    assert "delivery_records" in Base.metadata.tables
