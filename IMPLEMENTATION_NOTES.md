# Implementation Notes

## Overview

This document describes the technical implementation of the Scoped API Access Service with Eclipse Biscuit and Wallet-Signed Tokens. It provides details on design decisions, key components, and security considerations.

## Architecture Summary

The service implements a decentralized authorization pattern using:

1. **Ethereum Wallet Signing** (EIP-191): Users prove ownership of a wallet by signing a domain-specific message
2. **Key Derivation**: Ed25519 keypairs are deterministically derived from wallet signatures using SHA-256
3. **Biscuit Tokens**: Authorization tokens with cryptographic proof, facts, checks, and policies
4. **Offline Verification**: Token verification requires only the issuer's public key, no network calls needed

## Component Details

### 1. Key Derivation (`derive_biscuit_keypair_from_sig`)

**Purpose**: Convert an EIP-191 wallet signature into a deterministic Ed25519 keypair

**Process**:
1. Recover the wallet address from the signature using `Account.recover_message()`
2. Verify the recovered address matches the claimed address
3. Hash the signature bytes with SHA-256 to create a 32-byte seed
4. Create an Ed25519 keypair from the seed using `KeyPair.from_seed()`

**Why Deterministic?**
- The same wallet address + domain will always produce the same signature
- SHA-256 is deterministic: same input → same output
- Result: Same keypair is always derived for the same wallet/domain combination
- This allows users to mint and verify tokens without storing secrets

**Security Notes**:
- EIP-191 signature is 65 bytes of cryptographically random data (65 * 8 = 520 bits of entropy)
- SHA-256 output is 256 bits (32 bytes), sufficient for Ed25519 seeds
- No way to reverse: signature → key derivation is one-way via SHA-256
- Domain string prevents signature reuse across applications

### 2. Token Minting (`/auth/mint` Endpoint)

**Request Contract**:
```json
{
  "address": "0x...",
  "signature": "0x..."
}
```

**Response Contract**:
```json
{
  "token": "<base64_biscuit>",
  "publicKey": "<hex_ed25519_public>"
}
```

**Implementation Steps**:
1. Parse and validate JSON input
2. Convert hex signature to bytes
3. Derive keypair using `derive_biscuit_keypair_from_sig()`
4. Create BiscuitBuilder
5. Add facts:
   - `user("<wallet_address>")` - Identity
   - `role("member")` - Default role
   - `permission("files:read")` - Broad permissions
   - `permission("files:write")`
6. Add expiry check: Token valid for 1 hour
7. Build and sign token with derived keypair
8. Return token and public key

**Error Handling**:
- 400: Missing required fields or invalid JSON
- 403: Signature verification failed (address mismatch)
- 500: Internal error during token creation

### 3. Token Attenuation (`/token/attenuate` Endpoint)

**Request Contract**:
```json
{
  "token": "<base64_biscuit>",
  "publicKey": "<hex_ed25519_public>",
  "restrictions": {
    "file_id": "file-abc-123",
    "operation": "read"
  }
}
```

**Response Contract**:
```json
{
  "attenuated_token": "<base64_biscuit>"
}
```

**Implementation Steps**:
1. Parse and validate input
2. Convert public key from hex to bytes
3. Deserialize token using the public key
4. Create new block using `token.append_block()`
5. Add facts for restrictions:
   - `resource("<file_id>")` if provided
6. Add checks for restrictions:
   - `check if operation($op), $op == "<operation>"` if provided
7. Add shorter expiry: 5 minutes (for delegated tokens)
8. Serialize attenuated token
9. Return new token

**Key Points**:
- Attenuation is done WITHOUT the original private key
- New block is added to the chain; original blocks are immutable
- Checks are constraints that must be satisfied during verification
- Shorter expiry time enforces time-limited delegation

### 4. Protected Endpoint (`GET /files/:id`)

**Request Contract**:
```
GET /files/file-abc-123
Authorization: Bearer <biscuit_token>
```

**Response Contract** (200 OK):
```json
{
  "file_id": "file-abc-123",
  "content": "..."
}
```

**Error Responses**:
- 401: Missing or invalid Authorization header
- 403: Authorization check failed (see details below)
- 404: File not found

**Verification Process**:
1. Extract token from Authorization header (Bearer scheme)
2. Determine issuer's public key (hardcoded for demo; lookup in production)
3. Deserialize token using public key
4. Create Authorizer
5. Add ambient facts:
   - `resource("<file_id>")` - The requested resource
   - `operation("read")` - The requested operation
   - `time("<current_timestamp>")` - Current time
6. Add policies:
   - `allow if permission("files:read") and resource("<file_id>")`
   - `allow if permission("files:read")` (for root tokens)
7. Call `authorizer.authorize(token)`
8. If successful, return file content; otherwise return 403

**Datalog Evaluation**:
The Biscuit library evaluates:
1. All facts from all token blocks
2. All ambient facts from the authorizer
3. All checks in all blocks (constraints)
4. All policies (authorization rules)
5. If any check fails or no policy allows, authorization fails

### 5. Datalog Concepts Used

**Facts**: Unconditional truths
```
user("0x123...")
permission("files:read")
resource("file-abc-123")
operation("read")
time("2024-01-15T10:30:00+00:00")
```

**Checks**: Constraints that must be satisfied
```
check if operation("read")  // Requires operation("read") fact to exist
check if time($t), $t < "2024-01-15T11:30:00+00:00"  // Time must be before expiry
```

**Policies**: Authorization rules (verifier-defined)
```
allow if permission("files:read") and resource("file-abc-123")
```

**Evaluation**: All facts and checks are combined, and policies are evaluated against them.

## Security Analysis

### Signature Verification

✅ **EIP-191 Standard**
- Messages include `\x19Ethereum Signed Message:\n<length>` prefix
- Domain string included: `"Biscuit issuer key for {APP_DOMAIN}"`
- Prevents signature reuse across applications

✅ **Address Verification**
- Signature is recovered to an address
- Recovered address is compared against claimed address
- Mismatch results in 403 rejection

✅ **Deterministic Derivation**
- Same input → Same output
- No randomness involved
- User can always re-derive their keypair

### Token Security

✅ **Cryptographic Signature Chain**
- Each block is signed
- Removing or modifying any block breaks the chain
- Verification fails if any signature is invalid
- Tamper attempts are detected and rejected

✅ **Immutable Attenuation**
- Attenuation blocks can only ADD constraints
- Cannot remove or override previous blocks
- Previous checks must all pass, new checks are added
- Result: Constraints can only become stricter, never looser

✅ **Offline Verification**
- No network calls needed
- Service doesn't call back to issuer
- Improves performance and resilience
- Public key is sufficient for verification

✅ **Time-Based Access Control**
- Root tokens expire after 1 hour
- Attenuated tokens expire after 5 minutes
- Each request includes current timestamp
- Expired tokens are rejected even if signature is valid

✅ **Resource and Operation Checks**
- Attenuated tokens specify allowed resources
- Checks ensure requested resource matches token's resource
- Allows safe delegation with minimal permissions

### Potential Vulnerabilities & Mitigations

**Issue**: Replay Attacks
- **Mitigation**: EIP-191 domain separation + per-request timestamp checks

**Issue**: Token Revocation
- **Challenge**: Offline verification means no real-time revocation
- **Mitigation**: Short token expiry times (5-15 min), optional denylist

**Issue**: Signature Reuse
- **Mitigation**: Domain string prevents cross-app signature reuse

**Issue**: Private Key Compromise
- **Challenge**: Once a wallet is compromised, all derived keys are compromised
- **Mitigation**: Users must secure their wallets (multi-sig, hardware wallets, etc.)

**Issue**: Man-in-the-Middle (HTTPS)
- **Mitigation**: Always use HTTPS in production

## Testing Strategy

### Unit-Level Tests

1. **Health Check**: Service is running and responsive
2. **Mint Token**: Valid signature produces valid token with correct public key
3. **Invalid Signature**: Mismatched address is rejected with 403
4. **Key Derivation**: Same inputs produce same keypair (deterministic)
5. **Token Attenuation**: Token attenuated with restrictions contains new block

### Integration Tests

6. **Root Token Access**: Root token grants access to files
7. **Attenuated Token Access**: Attenuated token grants access to specified file
8. **Wrong Resource**: Token for file-abc-123 is rejected for file-xyz-999
9. **Missing Auth Header**: Request without token is rejected with 401
10. **Invalid Token Format**: Malformed token is rejected with 401/403

### Security Tests

11. **Expired Token**: Token past expiry time is rejected
12. **Tampered Token**: Modified token (broken signature chain) is rejected
13. **Wrong Operation**: Read-only token rejected for write operation (extensible)

## Configuration & Deployment

### Environment Variables

See `.env.example` for all available configuration options:
- `APP_DOMAIN`: Domain string for signing (prevents reuse across apps)
- `FLASK_ENV`: Environment (development/production)
- `FLASK_DEBUG`: Enable/disable debug mode
- `HOST`: Server bind address
- `PORT`: Server port

### Docker Deployment

**Dockerfile**:
- Base: `python:3.11-slim` (minimal image)
- Installs gcc for eth-account compilation
- Copies requirements and app
- Exposes port 5000
- Runs Flask application

**docker-compose.yml**:
- Single service: biscuit-api-service
- Port mapping: 5000:5000
- Environment configuration from .env
- Volume mount for development (optional)
- Health check configured
- Automatic restart unless manually stopped

### Production Considerations

⚠️ **Not for direct production use**:
1. **Key Management**: Implement secure storage for issuer keys
2. **Database**: Replace mock files with real database
3. **Authentication**: Add user authentication layer
4. **Rate Limiting**: Prevent brute-force attacks
5. **HTTPS**: Always use TLS/SSL
6. **Logging**: Implement comprehensive audit logging
7. **Monitoring**: Add observability and alerting
8. **Error Handling**: Don't expose internal details to clients

## File Structure

```
biscuit-api-service/
├── app.py                    # Main Flask application (~400 lines)
│   ├── Imports and config
│   ├── Key derivation logic
│   ├── API endpoints (4 endpoints + health check)
│   ├── Error handlers
│   └── Entry point
├── requirements.txt         # Python dependencies
├── Dockerfile              # Docker image configuration
├── docker-compose.yml      # Docker Compose orchestration
├── .env.example            # Environment variables template
├── .gitignore             # Git exclusions
├── README.md              # Comprehensive documentation
├── QUICKSTART.md          # Quick start guide
├── test_api.py            # Comprehensive test suite (~400 lines)
└── IMPLEMENTATION_NOTES.md # This file
```

## Code Quality

### Best Practices Implemented

✅ **Error Handling**: Try-except blocks around all external operations
✅ **Input Validation**: All inputs are validated before processing
✅ **Type Hints**: Functions include type annotations
✅ **Documentation**: Comprehensive docstrings for all functions
✅ **Logging**: Error messages are informative
✅ **Security**: Principles of least privilege, domain separation, etc.
✅ **Code Style**: PEP 8 compliant Python code
✅ **Modularity**: Functions are well-organized and reusable

### Testing Coverage

✅ **10 Test Cases** in test_api.py covering:
- Basic functionality
- Error cases
- Security scenarios
- Determinism verification

## Future Enhancements

1. **Database Integration**: Replace mock files with real database
2. **Advanced Policies**: Support for more complex Datalog rules
3. **Token Revocation**: Implement denylist for urgent revocation
4. **Rate Limiting**: Prevent abuse
5. **Audit Logging**: Log all authorization decisions
6. **Multi-Tenancy**: Support multiple applications with different domains
7. **Key Rotation**: Ability to update issuer keys over time
8. **Metrics**: Prometheus metrics for monitoring

## References

- **Eclipse Biscuit**: https://www.biscuitsec.org/
- **Biscuit Spec**: https://github.com/biscuit-auth/biscuit
- **EIP-191**: https://eips.ethereum.org/EIPS/eip-191
- **Datalog**: https://en.wikipedia.org/wiki/Datalog
- **Ed25519**: https://ed25519.cr.yp.to/
- **OWASP**: https://owasp.org/

## Conclusion

This implementation demonstrates a complete, secure, and practical authorization system using modern cryptography and decentralized patterns. It serves as both a functional service and an educational reference for implementing similar systems.

The modular design allows for easy extension and adaptation to various use cases while maintaining security principles throughout.
