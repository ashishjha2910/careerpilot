import pytest
from cryptography.fernet import Fernet

from app.core.security import (
    PasswordPolicyError,
    TokenCipher,
    generate_token,
    hash_password,
    hash_token,
    tokens_match,
    validate_password_policy,
    verify_password,
)


def test_password_hash_roundtrip_and_salting():
    h1 = hash_password("Correct-Horse-9")
    h2 = hash_password("Correct-Horse-9")
    assert h1 != h2, "each hash must use a fresh salt"
    assert h1.startswith("scrypt$")
    assert verify_password("Correct-Horse-9", h1)
    assert not verify_password("correct-horse-9", h1)


@pytest.mark.parametrize("bad", ["", "not-a-hash", "bcrypt$1$2$3$4$5", "scrypt$x$8$1$abc$def"])
def test_verify_password_rejects_malformed_hashes(bad):
    assert verify_password("anything", bad) is False


@pytest.mark.parametrize("pw", ["short1A!", "alllowercaseletters", "ALLUPPER12345", " Leading-space1"])
def test_password_policy_rejects_weak(pw):
    with pytest.raises(PasswordPolicyError):
        validate_password_policy(pw)


def test_password_policy_accepts_reasonable():
    validate_password_policy("Job-Pilot-2026")


def test_tokens_are_random_and_hash_compare():
    a, b = generate_token(), generate_token()
    assert a != b and len(a) >= 40
    assert len(hash_token(a)) == 64
    assert tokens_match(a, hash_token(a))
    assert not tokens_match(b, hash_token(a))


def test_token_cipher_roundtrip_and_tamper_detection():
    cipher = TokenCipher(Fernet.generate_key().decode())
    ct = cipher.encrypt("1//refresh-token-value")
    assert b"refresh-token-value" not in ct
    assert cipher.decrypt(ct) == "1//refresh-token-value"
    other = TokenCipher(Fernet.generate_key().decode())
    with pytest.raises(ValueError):
        other.decrypt(ct)


@pytest.mark.parametrize("key", ["", "not-a-valid-key"])
def test_token_cipher_requires_valid_key(key):
    with pytest.raises(ValueError):
        TokenCipher(key)
