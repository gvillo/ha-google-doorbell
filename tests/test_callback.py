"""Google Home callback parsing."""

import pytest

from conftest import auth


def test_extracts_authorization_code() -> None:
    pasted = f"{auth.REDIRECT_URI}?authorization_code=abc123&login=code"
    assert auth._callback_code(pasted) == "abc123"


def test_extracts_code_query_param() -> None:
    pasted = f"{auth.REDIRECT_URI}?code=xyz"
    assert auth._callback_code(pasted) == "xyz"


def test_rejects_unrelated_text() -> None:
    with pytest.raises(auth.FoyerAuthError):
        auth._callback_code("https://example.com")
