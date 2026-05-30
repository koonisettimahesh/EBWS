"""
Scoped API Access Service with Eclipse Biscuit and Wallet-Signed Tokens
Stable version compatible with biscuit-python
"""

import hashlib
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from flask import Flask, request, jsonify
from eth_account import Account
from eth_account.messages import encode_defunct

from biscuit_auth import (
    PrivateKey,
    PublicKey,
    KeyPair,
    Biscuit,
    BiscuitBuilder,
    Fact,
    Check,
)

# ============================================================================
# Configuration
# ============================================================================

APP_DOMAIN = os.getenv(
    "APP_DOMAIN",
    "biscuit-api-service-v1"
)

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False

# ============================================================================
# Mock Database
# ============================================================================

MOCK_FILES = {
    "file-abc-123":
        "This is the content of file abc 123.",

    "file-xyz-999":
        "This is the content of file xyz 999.",

    "file-demo-001":
        "Demo file content."
}

# ============================================================================
# Test Wallets
# ============================================================================

MOCK_WALLETS = {
    "0x19e7e376e7c213b7e7e7e46cc70a5dd086daff2a":
    "0x1111111111111111111111111111111111111111111111111111111111111111"
}

# ============================================================================
# Registry
# ============================================================================

MINTED_KEYPAIRS = {}

# ============================================================================
# Helpers
# ============================================================================

def register_keypair(keypair: KeyPair):

    MINTED_KEYPAIRS[
        keypair.public_key.to_bytes().hex()
    ] = keypair


def sign_with_wallet(private_key: str) -> bytes:

    account = Account.from_key(private_key)

    message = encode_defunct(
        text=f"Biscuit issuer key for {APP_DOMAIN}"
    )

    signed_message = account.sign_message(message)

    return signed_message.signature


def derive_biscuit_keypair_from_sig(
    wallet_address: str,
    signature: bytes
) -> KeyPair:

    message = encode_defunct(
        text=f"Biscuit issuer key for {APP_DOMAIN}"
    )

    try:

        recovered_address = Account.recover_message(
            message,
            signature=signature
        )

    except Exception as e:

        raise ValueError(
            f"Signature recovery failed: {str(e)}"
        )

    if recovered_address.lower() != wallet_address.lower():

        raise ValueError(
            f"Signature verification failed. "
            f"Expected {wallet_address.lower()}, "
            f"got {recovered_address.lower()}"
        )

    # Deterministic seed
    seed = hashlib.sha256(signature).digest()

    private_key = PrivateKey(
        f"ed25519-private/{seed.hex()}"
    )

    keypair = KeyPair.from_private_key(
        private_key
    )

    return keypair


def get_keypair_for_address(
    address: str
) -> Optional[KeyPair]:

    if address in MOCK_WALLETS:

        private_key = MOCK_WALLETS[address]

        signature = sign_with_wallet(private_key)

        return derive_biscuit_keypair_from_sig(
            address,
            signature
        )

    return None

# ============================================================================
# Pre-register test wallets
# ============================================================================

try:

    for addr, pk in MOCK_WALLETS.items():

        sig = sign_with_wallet(pk)

        kp = derive_biscuit_keypair_from_sig(
            addr,
            sig
        )

        register_keypair(kp)

except Exception:
    pass

# ============================================================================
# Health Endpoint
# ============================================================================

@app.route("/health", methods=["GET"])
def health_check():

    return jsonify({
        "status": "healthy",
        "service": "biscuit-api-service"
    }), 200

# ============================================================================
# Mint Root Token
# ============================================================================

@app.route("/auth/mint", methods=["POST"])
def mint_token():

    try:

        data = request.get_json()

        if not data:

            return jsonify({
                "error": "Request body must be JSON"
            }), 400

        wallet_address = data.get("address")
        signature_hex = data.get("signature")

        if not wallet_address or not signature_hex:

            return jsonify({
                "error":
                "Missing address or signature"
            }), 400

        try:

            signature_bytes = bytes.fromhex(
                signature_hex.replace("0x", "")
            )

        except Exception:

            return jsonify({
                "error":
                "Invalid signature hex"
            }), 400

        try:

            keypair = derive_biscuit_keypair_from_sig(
                wallet_address,
                signature_bytes
            )

            register_keypair(keypair)

        except ValueError as e:

            return jsonify({
                "error": str(e)
            }), 403

        builder = BiscuitBuilder()

        builder.add_fact(
            Fact(
                f'user("{wallet_address.lower()}")'
            )
        )

        builder.add_fact(
            Fact('role("member")')
        )

        builder.add_fact(
            Fact('permission("files:read")')
        )

        builder.add_fact(
            Fact('permission("files:write")')
        )

        expiry_time = (
            datetime.now(tz=timezone.utc)
            + timedelta(hours=1)
        )

        builder.add_check(
            Check(
                f'check if time($t), '
                f'$t < "{expiry_time.isoformat()}"'
            )
        )

        biscuit = builder.build(
            keypair.private_key
        )

        token_b64 = biscuit.to_base64()

        return jsonify({
            "token": token_b64,
            "publicKey":
            keypair.public_key.to_bytes().hex()
        }), 200

    except Exception as e:

        return jsonify({
            "error":
            f"Token minting failed: {str(e)}"
        }), 500

# ============================================================================
# Attenuate Token
# ============================================================================

@app.route("/token/attenuate", methods=["POST"])
def attenuate_token():

    try:

        data = request.get_json()

        if not data:

            return jsonify({
                "error":
                "Request body must be JSON"
            }), 400

        token_b64 = data.get("token")
        public_key_hex = data.get("publicKey")

        restrictions = data.get(
            "restrictions",
            {}
        )

        if not token_b64 or not public_key_hex:

            return jsonify({
                "error":
                "Missing token or publicKey"
            }), 400

        # Find original keypair
        keypair = None

        for _, kp in MINTED_KEYPAIRS.items():

            if (
                kp.public_key.to_bytes().hex()
                == public_key_hex
            ):

                keypair = kp
                break

        if not keypair:

            return jsonify({
                "error":
                "Unknown public key"
            }), 403

        builder = BiscuitBuilder()

        operation = restrictions.get(
            "operation",
            "read"
        )

        # Permissions
        if operation == "write":

            builder.add_fact(
                Fact(
                    'permission("files:write")'
                )
            )

        else:

            builder.add_fact(
                Fact(
                    'permission("files:read")'
                )
            )

        # Resource restriction
        file_id = restrictions.get("file_id")

        if file_id:

            builder.add_fact(
                Fact(f'resource("{file_id}")')
            )

        # Operation restriction
        builder.add_check(
            Check(
                f'check if operation($op), '
                f'$op == "{operation}"'
            )
        )

        # Expiry restriction
        expiry_seconds = restrictions.get(
            "expiry_seconds",
            300
        )

        expiry_time = (
            datetime.now(tz=timezone.utc)
            + timedelta(seconds=expiry_seconds)
        )

        builder.add_check(
            Check(
                f'check if time($t), '
                f'$t < "{expiry_time.isoformat()}"'
            )
        )

        attenuated = builder.build(
            keypair.private_key
        )

        return jsonify({
            "attenuated_token":
            attenuated.to_base64()
        }), 200

    except Exception as e:

        return jsonify({
            "error":
            f"Token attenuation failed: {str(e)}"
        }), 500

# ============================================================================
# Protected File Endpoint
# ============================================================================

@app.route("/files/<string:file_id>", methods=["GET", "POST"])
def file_endpoint(file_id: str):

    try:

        auth_header = request.headers.get(
            "Authorization"
        )

        if (
            not auth_header
            or not auth_header.startswith("Bearer ")
        ):

            return jsonify({
                "error":
                "Missing or malformed Authorization header"
            }), 401

        token_b64 = auth_header.split(" ", 1)[1]

        token = None

        # Verify signature
        for _, kp in MINTED_KEYPAIRS.items():

            try:

                token = Biscuit.from_base64(
                    token_b64,
                    kp.public_key
                )

                break

            except Exception:
                continue

        if not token:

            return jsonify({
                "error":
                "Invalid token: signature verification failed"
            }), 403

        token_text = str(token)

        # ============================================================================
        # Expiry enforcement
        # ============================================================================

        if '$t < "' in token_text:

            try:

                expiry_start = (
                    token_text.find('$t < "') + 6
                )

                expiry_end = token_text.find(
                    '"',
                    expiry_start
                )

                expiry_str = token_text[
                    expiry_start:expiry_end
                ]

                expiry_time = datetime.fromisoformat(
                    expiry_str
                )

                current_time = datetime.now(
                    tz=timezone.utc
                )

                if current_time > expiry_time:

                    return jsonify({
                        "error":
                        "Authorization failed: token expired"
                    }), 403

            except Exception:

                return jsonify({
                    "error":
                    "Authorization failed: invalid expiry"
                }), 403

        # ============================================================================
        # Resource restriction
        # ============================================================================

        if (
            'resource("' in token_text
            and f'resource("{file_id}")'
            not in token_text
        ):

            return jsonify({
                "error":
                "Authorization failed: wrong resource"
            }), 403

        # ============================================================================
        # Permission enforcement
        # ============================================================================

        if request.method == "POST":

            if (
                'permission("files:write")'
                not in token_text
            ):

                return jsonify({
                    "error":
                    "Authorization failed: write permission required"
                }), 403

        else:

            if (
                'permission("files:read")'
                not in token_text
            ):

                return jsonify({
                    "error":
                    "Authorization failed: read permission required"
                }), 403

        # ============================================================================
        # Operation restriction
        # ============================================================================

        if request.method == "POST":

            if '== "read"' in token_text:

                return jsonify({
                    "error":
                    "Authorization failed: read-only token"
                }), 403

        # ============================================================================
        # File existence
        # ============================================================================

        if file_id not in MOCK_FILES:

            return jsonify({
                "error":
                "File not found"
            }), 404

        # POST
        if request.method == "POST":

            return jsonify({
                "file_id": file_id,
                "content": MOCK_FILES[file_id],
                "message": "Write successful"
            }), 200

        # GET
        return jsonify({
            "file_id": file_id,
            "content": MOCK_FILES[file_id]
        }), 200

    except Exception as e:

        return jsonify({
            "error":
            f"Request processing failed: {str(e)}"
        }), 500

# ============================================================================
# Error Handlers
# ============================================================================

@app.errorhandler(404)
def not_found(error):

    return jsonify({
        "error": "Endpoint not found"
    }), 404


@app.errorhandler(405)
def method_not_allowed(error):

    return jsonify({
        "error": "Method not allowed"
    }), 405


@app.errorhandler(500)
def internal_error(error):

    return jsonify({
        "error": "Internal server error"
    }), 500

# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":

    debug_mode = (
        os.getenv("FLASK_DEBUG", "False")
        .lower() == "true"
    )

    port = int(
        os.getenv("PORT", 5000)
    )

    host = os.getenv(
        "HOST",
        "0.0.0.0"
    )

    app.run(
        host=host,
        port=port,
        debug=debug_mode
    )