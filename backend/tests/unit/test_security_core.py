import pytest
import jwt
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_token,
    encrypt_secret,
    decrypt_secret,
)


def test_argon2id_password_hashing():
    pwd = "SecureMasterPassword123!"
    hashed = hash_password(pwd)
    
    assert hashed != pwd
    assert hashed.startswith("$argon2id$")
    assert verify_password(pwd, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_aes_256_gcm_encryption_and_decryption():
    plaintext = "shpat_abc123_shopify_secret_token_val"
    encrypted = encrypt_secret(plaintext)
    
    assert encrypted != plaintext.encode()
    assert len(encrypted) > 12  # Must include 12-byte IV + ciphertext + tag
    
    decrypted = decrypt_secret(encrypted)
    assert decrypted == plaintext


def test_jwt_access_token_creation_and_validation():
    subject = "user-uuid-12345"
    tenant_id = "tenant-uuid-67890"
    role = "store_owner"
    
    token = create_access_token(subject=subject, tenant_id=tenant_id, role=role)
    payload = decode_token(token)
    
    assert payload["sub"] == subject
    assert payload["tenant_id"] == tenant_id
    assert payload["role"] == role
    assert "exp" in payload
    assert payload["iss"] == "nexus-ai-auth"


def test_jwt_invalid_signature_rejection():
    token = create_access_token(subject="user1", role="customer")
    # Tamper with the token
    tampered = token[:-4] + "fake"
    
    with pytest.raises(jwt.InvalidTokenError):
        decode_token(tampered)


def test_settings_database_url_normalization():
    from app.core.config import Settings

    assert Settings.normalize_database_url("postgres://u:p@host:5432/db") == "postgresql+asyncpg://u:p@host:5432/db"
    assert Settings.normalize_database_url("postgresql://u:p@host:5432/db") == "postgresql+asyncpg://u:p@host:5432/db"
    assert Settings.normalize_database_url("sqlite+aiosqlite:///./nexus_ai.db") == "sqlite+aiosqlite:///./nexus_ai.db"
