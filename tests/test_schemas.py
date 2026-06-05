import pytest
from pydantic import ValidationError

from app.schemas.extraction import Clause


def test_clause_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        Clause(
            clause_id=1,
            clause_type="confidentiality",
            text="The parties shall keep information confidential.",
            confidence=0.9,
        )


def test_clause_requires_non_empty_text() -> None:
    with pytest.raises(ValidationError):
        Clause(
            clause_id=1,
            clause_type="confidentiality",
            text="",
        )
