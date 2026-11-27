import pytest
from datetime import timedelta
from fastapi import HTTPException
from app.auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
    require_role
)
from app.models.sql_models import User

def test_password_hashing():
    pw = "SecretClinical123"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False

def test_jwt_generation_and_validation():
    payload = {"sub": "dr_mitchell", "role": "DOCTOR", "name": "Dr. Sarah Mitchell"}
    token = create_access_token(payload, expires_delta=timedelta(minutes=30))
    decoded = decode_access_token(token)
    assert decoded is not None
    assert decoded["sub"] == "dr_mitchell"
    assert decoded["role"] == "DOCTOR"

def test_jwt_invalid_token():
    assert decode_access_token("invalid.token.structure") is None

def test_rbac_role_enforcement():
    doctor_checker = require_role(["DOCTOR", "ADMINISTRATOR"])

    doc_user = User(username="dr_mitchell", role="DOCTOR", full_name="Dr. Sarah Mitchell")
    nurse_user = User(username="nurse_sarah", role="NURSE", full_name="Nurse Sarah Jenkins")

    # Doctor should be permitted
    allowed = doctor_checker(current_user=doc_user)
    assert allowed.username == "dr_mitchell"

    # Nurse should receive HTTP 403 Forbidden
    with pytest.raises(HTTPException) as excinfo:
        doctor_checker(current_user=nurse_user)
    assert excinfo.value.status_code == 403
    assert "Access forbidden" in excinfo.value.detail
