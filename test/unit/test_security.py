from app.core.security import create_session_token, digest_session_token, hash_password, verify_password


def test_password_hash_is_argon2id_and_never_plaintext() -> None:
    password = "a-private-password"
    password_hash = hash_password(password)

    assert password_hash.startswith("$argon2id$")
    assert password_hash != password
    assert verify_password(password, password_hash)
    assert not verify_password("incorrect", password_hash)


def test_session_tokens_are_high_entropy_and_only_digest_is_persisted() -> None:
    token = create_session_token()

    assert len(token) >= 40
    assert digest_session_token(token) != token
    assert len(digest_session_token(token)) == 64
    assert digest_session_token(token) == digest_session_token(token)
    assert digest_session_token(create_session_token()) != digest_session_token(token)
