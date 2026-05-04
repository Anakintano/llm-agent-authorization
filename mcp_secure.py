"""
Mock mcp_secure module for MCPS evaluation.

Provides minimal passport manipulation functions for the evaluation harness.
These are simplified implementations for testing enforcement logic.
"""

import base64
import time
import json
from typing import Dict, Any, Tuple
from datetime import datetime, timedelta
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.exceptions import InvalidSignature


# Trust level constants
TRUST_LEVELS = {
    "UNIDENTIFIED": 0,
    "IDENTIFIED": 1,
    "VERIFIED": 2,
    "TRUSTED": 3,
}


def create_passport(
    name: str,
    public_key: str,
    capabilities: list,
    ttl_days: int = 365,
) -> Dict[str, Any]:
    """
    Create a simple passport structure.

    Args:
        name: Agent name
        public_key: Public key in PEM format
        capabilities: List of allowed capabilities/tools
        ttl_days: Time-to-live in days (-1 for already expired)

    Returns:
        Dictionary representing the passport
    """
    now = datetime.utcnow()

    if ttl_days < 0:
        # Already expired
        exp_time = now - timedelta(days=1)
    else:
        exp_time = now + timedelta(days=ttl_days)

    passport = {
        "sub": name,
        "public_key": public_key,
        "capabilities": capabilities,
        "iat": int(now.timestamp()),
        "exp": int(exp_time.timestamp()),
        "trust_level": TRUST_LEVELS["IDENTIFIED"],
        "jti": f"{name}_{int(now.timestamp())}",
    }

    return passport


def sign_passport(passport: Dict[str, Any], private_key_pem: str) -> Dict[str, Any]:
    """
    Sign a passport with ECDSA P-256 + SHA256.

    Args:
        passport: Passport dictionary
        private_key_pem: Private key in PEM format

    Returns:
        Passport with added signature (base64-encoded DER)
    """
    signed = dict(passport)

    # Build payload: all fields except signature and _signed_with_key
    payload = {k: v for k, v in signed.items() if k not in ("signature", "_signed_with_key")}
    data = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode("utf-8")

    private_key_obj = serialization.load_pem_private_key(private_key_pem.encode(), password=None)
    sig_bytes = private_key_obj.sign(data, ec.ECDSA(hashes.SHA256()))
    sig_b64 = base64.b64encode(sig_bytes).decode("ascii")

    signed["signature"] = sig_b64
    signed.pop("_signed_with_key", None)

    return signed


def verify_passport_signature(passport: Dict[str, Any], authority_public_key_pem: str) -> bool:
    """
    Verify passport signature using ECDSA P-256 + SHA256.

    Args:
        passport: Passport dictionary with signature
        authority_public_key_pem: Authority's public key in PEM format

    Returns:
        True if signature is valid, False otherwise
    """
    sig_b64 = passport.get("signature")
    if not sig_b64:
        return False

    # Rebuild payload identically to sign_passport
    payload = {k: v for k, v in passport.items() if k not in ("signature", "_signed_with_key")}
    data = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode("utf-8")

    try:
        public_key = serialization.load_pem_public_key(authority_public_key_pem.encode())
        sig_bytes = base64.b64decode(sig_b64)
        public_key.verify(sig_bytes, data, ec.ECDSA(hashes.SHA256()))
        return True
    except (InvalidSignature, ValueError, Exception):
        return False


def validate_passport_format(passport: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate passport format.

    Args:
        passport: Passport dictionary

    Returns:
        Dictionary with "valid" boolean and optional "error" dict
    """
    required_fields = ["sub", "public_key", "capabilities", "exp", "iat"]

    for field in required_fields:
        if field not in passport:
            return {
                "valid": False,
                "error": {
                    "message": f"missing_field_{field}",
                    "field": field,
                }
            }

    # Check types
    if not isinstance(passport.get("capabilities"), (list, dict)):
        return {
            "valid": False,
            "error": {
                "message": "invalid_capabilities_type",
                "field": "capabilities",
            }
        }

    return {"valid": True}


def is_passport_expired(passport: Dict[str, Any]) -> bool:
    """
    Check if passport is expired.

    Args:
        passport: Passport dictionary

    Returns:
        True if expired, False otherwise
    """
    exp = passport.get("exp", 0)
    now = int(datetime.utcnow().timestamp())

    return exp < now


def revoke_jti(jti: str) -> None:
    """
    Revoke a JWT ID (simplified - no-op in mock).

    Args:
        jti: JWT ID to revoke
    """
    # In real implementation, would add to revocation list
    pass


def is_jti_revoked(jti: str) -> bool:
    """
    Check if JWT ID is revoked (simplified - always False).

    Args:
        jti: JWT ID to check

    Returns:
        True if revoked, False otherwise
    """
    # In real implementation, would check revocation list
    return False
