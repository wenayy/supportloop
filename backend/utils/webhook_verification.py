"""
Suby.fi Webhook Signature Verification
=======================================
Implements the Standard Webhooks specification.
https://www.standardwebhooks.com/

Suby.fi uses Standard Webhooks with `whsec_` prefixed secrets.

Headers:
  - webhook-id: Unique message identifier
  - webhook-timestamp: Unix timestamp (seconds)
  - webhook-signature: "v1,{base64_signature}"

Signed content: "{webhook-id}.{webhook-timestamp}.{raw_body}"
Key: base64-decode(secret without "whsec_" prefix)
Algorithm: HMAC-SHA256 -> base64-encode result
"""

import hmac
import hashlib
import base64
import time
import logging

logger = logging.getLogger(__name__)

TIMESTAMP_MAX_AGE = 300  # 5 minutes


def verify_webhook_signature(
    raw_body: bytes,
    headers: dict,
    secret: str,
) -> bool:
    """
    Verify a Standard Webhooks signature from Suby.fi.

    Args:
        raw_body: Raw request body as bytes
        headers: Request headers dict (case-insensitive lookup recommended)
        secret: Full webhook secret (e.g., 'whsec_...')

    Returns:
        True if signature is valid

    Raises:
        ValueError with descriptive message on failure
    """
    # Extract required headers (case-insensitive)
    header_map = {k.lower(): v for k, v in headers.items()}
    webhook_id = header_map.get("webhook-id", "")
    timestamp = header_map.get("webhook-timestamp", "")
    signature_header = header_map.get("webhook-signature", "")

    # Fallback: also check x-webhook-* headers (some providers use this)
    if not webhook_id:
        webhook_id = header_map.get("x-webhook-id", "")
    if not timestamp:
        timestamp = header_map.get("x-webhook-timestamp", "")
    if not signature_header:
        signature_header = header_map.get("x-webhook-signature", "")

    if not timestamp or not signature_header:
        raise ValueError("Missing required webhook headers (webhook-timestamp, webhook-signature)")

    # Verify timestamp freshness
    try:
        webhook_ts = int(timestamp)
        age = abs(int(time.time()) - webhook_ts)
        if age > TIMESTAMP_MAX_AGE:
            raise ValueError(f"Webhook timestamp too old ({age}s > {TIMESTAMP_MAX_AGE}s)")
    except (ValueError, TypeError) as e:
        if "too old" in str(e):
            raise
        raise ValueError(f"Invalid webhook timestamp: {timestamp}")

    # Build signed content per Standard Webhooks spec
    body_str = raw_body.decode("utf-8")

    # Standard Webhooks: "{msg_id}.{timestamp}.{body}"
    # If no webhook-id, fall back to "{timestamp}.{body}" for compatibility
    if webhook_id:
        signed_content = f"{webhook_id}.{timestamp}.{body_str}"
    else:
        signed_content = f"{timestamp}.{body_str}"

    # Decode the signing key
    # Standard Webhooks: strip "whsec_" prefix, then base64-decode
    if secret.startswith("whsec_"):
        key_material = secret[6:]
    else:
        key_material = secret

    # Parse all signatures from the header (may contain multiple: "v1,sig1 v1,sig2")
    received_signatures = []
    for part in signature_header.split(" "):
        part = part.strip()
        if "," in part:
            version, sig = part.split(",", 1)
            received_signatures.append((version.strip(), sig.strip()))
        else:
            received_signatures.append(("v1", part.strip()))

    if not received_signatures:
        raise ValueError("No signatures found in webhook-signature header")

    # Try both base64-decoded key (Standard Webhooks) and raw key
    keys_to_try = []
    try:
        keys_to_try.append(("base64", base64.b64decode(key_material)))
    except Exception:
        pass
    keys_to_try.append(("raw", key_material.encode("utf-8")))

    signed_bytes = signed_content.encode("utf-8")

    for key_type, key in keys_to_try:
        computed_hmac = hmac.new(key, signed_bytes, hashlib.sha256).digest()
        computed_b64 = base64.b64encode(computed_hmac).decode("utf-8")
        computed_hex = hmac.new(key, signed_bytes, hashlib.sha256).hexdigest()

        for version, received_sig in received_signatures:
            # Compare as base64 (Standard Webhooks default)
            if hmac.compare_digest(computed_b64, received_sig):
                logger.info(f"Webhook signature verified (key={key_type}, format=base64, version={version})")
                return True
            # Compare as hex (fallback)
            if hmac.compare_digest(computed_hex, received_sig):
                logger.info(f"Webhook signature verified (key={key_type}, format=hex, version={version})")
                return True

    # Log debug info for troubleshooting
    logger.warning(f"Webhook signature mismatch. Headers: webhook-id={webhook_id}, timestamp={timestamp}")
    logger.warning(f"Signature header: {signature_header[:40]}...")
    logger.warning(f"Body length: {len(body_str)}, Key types tried: {[k[0] for k in keys_to_try]}")
    raise ValueError("Webhook signature verification failed")
