# Scoped API Access Service with Eclipse Biscuit and Wallet-Signed Tokens

A Python API service that demonstrates secure, delegated authorization using Eclipse Biscuit tokens derived from Ethereum wallet signatures. This project showcases decentralized, offline-verifiable permissions that can be safely attenuated and delegated without relying on a central authentication server.

## Overview

This service implements a modern authorization pattern using:

- **Eclipse Biscuit**: Decentralized, attenuatable authorization tokens with cryptographic verification
- **EIP-191 (personal_sign)**: Secure Ethereum wallet message signing with domain separation
- **Deterministic Key Derivation**: Ed25519 keypairs derived from wallet signatures using SHA-256 hashing
- **Datalog-based Authorization**: Declarative, composable access control policies

### Key Features

1. **Wallet-Based Identity**: Users prove identity by signing messages with their Ethereum wallet (e.g., MetaMask)
2. **Offline Token Verification**: Tokens are cryptographically verifiable without network calls to an auth server
3. **Safe Delegation**: Users can attenuate (restrict) tokens to grant fine-grained, limited permissions to third parties
4. **Tamper-Proof**: Biscuit's signature chain ensures tokens cannot be modified without invalidation
5. **Short-Lived Tokens**: Attenuation creates time-limited credentials for temporary access

## Architecture

```
User's Wallet              Your API Service           Third-Party Service
      │                          │                             │
      ├─ Signs Message ─────────>│                             │
      │  (EIP-191)               │                             │
      │                          │                             │
      │<─ Root Token ────────────┤                             │
      │   (base64 Biscuit)       │                             │
      │                          │                             │
      ├─ Attenuates Token (Local)│                             │
      │  (offline, client-side)  │                             │
      │                          │                             │
      ├─ Delegates Token ────────────────────────────────────> │
      │   (attenuated,                                         │
      │    read-only, file:123)                               │
      │                          │<─ API Request ──────────────┤
      │                          │  (token in header)          │
      │                          │                             │
      │                          ├─ Verify Token (Offline)     │
      │                          │  - Check signatures         │
      │                          │  - Evaluate Datalog checks  │
      │                          │  - Verify policies          │
      │                          │                             │
      │                          ├─ Access Granted/Denied      │
      │                          │<─ Response ─────────────────┤
```

## Project Structure

```
biscuit-api-service/
├── app.py                  # Main Flask application
├── requirements.txt        # Python dependencies
├── Dockerfile             # Docker container configuration
├── docker-compose.yml     # Docker Compose orchestration
├── .env.example          # Environment variables template
└── README.md             # This file
```

## Prerequisites

- **Docker & Docker Compose**: For containerized deployment
- **Python 3.11+**: If running locally without Docker
- **pip**: Python package manager

## Installation & Setup

### Option 1: Using Docker (Recommended)

1. **Clone or prepare the repository**:
   ```bash
   cd biscuit-api-service
   ```

2. **Copy environment file**:
   ```bash
   cp .env.example .env
   ```
   
   Edit `.env` if you need to customize settings (most defaults are fine for development).

3. **Build and start the service**:
   ```bash
   docker-compose up --build
   ```
   
   The API will be available at `http://localhost:5000`

4. **Check service health**:
   ```bash
   curl http://localhost:5000/health
   ```
   
   Expected response:
   ```json
   {"status": "healthy", "service": "biscuit-api-service"}
   ```

### Option 2: Local Development (Without Docker)

1. **Create a Python virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate          # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Copy and configure environment**:
   ```bash
   cp .env.example .env
   ```

4. **Run the application**:
   ```bash
   python app.py
   ```
   
   The API will be available at `http://localhost:5000`

## API Endpoints

### 1. Health Check

**Endpoint**: `GET /health`

**Description**: Check service health status

**Response** (200 OK):
```json
{
  "status": "healthy",
  "service": "biscuit-api-service"
}
```

### 2. Mint Root Token

**Endpoint**: `POST /auth/mint`

**Description**: Issue a root Biscuit token based on a wallet signature. The user signs a message with their Ethereum wallet (EIP-191), and the service derives an Ed25519 keypair from the signature and creates a root token with broad permissions.

**Request Body**:
```json
{
  "address": "0x1234567890123456789012345678901234567890",
  "signature": "0x..."
}
```

**Success Response** (200 OK):
```json
{
  "token": "EnQBCjYKBnVzZXIoCjAx...",
  "publicKey": "5a4c...(hex encoded Ed25519 public key)"
}
```

**Error Response** (403 Forbidden):
```json
{
  "error": "Signature verification failed. Address mismatch."
}
```

**Notes**:
- The signature must be generated using EIP-191 (personal_sign)
- The message signed is: `"Biscuit issuer key for {APP_DOMAIN}"`
- The public key returned is derived deterministically from the signature
- Tokens are valid for 1 hour

### 3. Attenuate Token

**Endpoint**: `POST /token/attenuate`

**Description**: Create a restricted version of an existing Biscuit token by adding new constraints. This allows safe delegation of reduced permissions. The attenuation happens offline; no signature from the original issuer is needed.

**Request Body**:
```json
{
  "token": "EnQBCjYKBnVzZXIoCjAx...",
  "publicKey": "5a4c...",
  "restrictions": {
    "file_id": "file-abc-123",
    "operation": "read"
  }
}
```

**Success Response** (200 OK):
```json
{
  "attenuated_token": "EnQBCjYKBnVzZXIoCjAx..."
}
```

**Error Response** (400/500):
```json
{
  "error": "Token attenuation failed: ..."
}
```

**Notes**:
- The returned token contains a new block with the specified restrictions
- The new token is valid for 5 minutes (shorter than the root token)
- Restrictions are combined with checks that require the ambient facts to match
- The attenuated token cannot be further attenuated by modifying its content; only holders can add more blocks

### 4. Get File (Protected Endpoint)

**Endpoint**: `GET /files/<file_id>`

**Description**: Retrieve file content. Access is granted only if the provided Biscuit token has the `files:read` permission and (if attenuated) matches the requested file resource.

**Request Headers**:
```
Authorization: Bearer <biscuit_token>
```

**Success Response** (200 OK):
```json
{
  "file_id": "file-abc-123",
  "content": "This is the content of file abc 123. It contains important data."
}
```

**Error Responses**:

- **Missing/Invalid Token** (401 Unauthorized):
  ```json
  {"error": "Missing or malformed Authorization header"}
  ```

- **Authorization Failed** (403 Forbidden):
  ```json
  {"error": "Authorization failed: ..."}
  ```
  
  Common reasons:
  - Token has expired (time check failed)
  - Token's resource fact doesn't match the requested file
  - Token's operation check failed
  - Token's signature chain is broken (tampered token)

- **File Not Found** (404 Not Found):
  ```json
  {"error": "File not found"}
  ```

**Available Files**:
- `file-abc-123`
- `file-xyz-999`
- `file-demo-001`

## Usage Examples

### Example 1: Generate a Token and Access a File

1. **Sign a message with your wallet** (e.g., using web3.js or ethers.js):
   ```javascript
   // Client-side (e.g., in a browser dApp)
   const signature = await window.ethereum.request({
     method: 'personal_sign',
     params: ['Biscuit issuer key for biscuit-api-service-v1', userAddress],
   });
   ```

2. **Mint a root token** (call from client):
   ```bash
   curl -X POST http://localhost:5000/auth/mint \
     -H "Content-Type: application/json" \
     -d '{
       "address": "0x1234567890123456789012345678901234567890",
       "signature": "0x..."
     }'
   ```
   
   Response:
   ```json
   {
     "token": "EnQBCjYKBnVzZXIoCjAx...",
     "publicKey": "5a4c..."
   }
   ```

3. **Access a file with the root token**:
   ```bash
   curl -H "Authorization: Bearer EnQBCjYKBnVzZXIoCjAx..." \
     http://localhost:5000/files/file-abc-123
   ```
   
   Response:
   ```json
   {
     "file_id": "file-abc-123",
     "content": "This is the content of file abc 123. It contains important data."
   }
   ```

### Example 2: Delegate a Restricted Token

1. **Attenuate the token** (call from client or server):
   ```bash
   curl -X POST http://localhost:5000/token/attenuate \
     -H "Content-Type: application/json" \
     -d '{
       "token": "EnQBCjYKBnVzZXIoCjAx...",
       "publicKey": "5a4c...",
       "restrictions": {
         "file_id": "file-abc-123",
         "operation": "read"
       }
     }'
   ```
   
   Response:
   ```json
   {
     "attenuated_token": "EnQBCjYKBnVzZXIoCjAx..."
   }
   ```

2. **Pass the attenuated token to a third party** (e.g., a video conversion service)

3. **Third party uses the attenuated token**:
   ```bash
   curl -H "Authorization: Bearer EnQBCjYKBnVzZXIoCjAx..." \
     http://localhost:5000/files/file-abc-123
   ```
   
   ✅ Success! (token matches resource and operation)

4. **Third party tries to access a different file**:
   ```bash
   curl -H "Authorization: Bearer EnQBCjYKBnVzZXIoCjAx..." \
     http://localhost:5000/files/file-xyz-999
   ```
   
   ❌ 403 Forbidden (resource mismatch)

## Security Features

### 1. Signature Verification (EIP-191)

- Messages are signed using Ethereum's `personal_sign` (EIP-191 standard)
- A unique domain string (`APP_DOMAIN`) is included to prevent cross-application signature reuse
- The service verifies that the signature matches the provided wallet address

### 2. Deterministic Key Derivation

- The Ed25519 keypair is derived from a SHA-256 hash of the wallet signature
- For the same wallet address and domain, the same keypair is always derived
- This allows the service to verify future tokens without storing the private key

### 3. Cryptographic Token Chain

- Each Biscuit token is a chain of signed blocks
- The authority block (Block 0) is signed with the issuer's keypair
- Attenuation blocks (Block 1+) cannot modify or remove previous blocks
- Any tampering with the token invalidates the signature chain

### 4. Offline Verification

- Token verification requires only the issuer's public key (no network calls)
- All checks and policies are evaluated locally using Datalog
- Eliminates dependency on a central auth server and improves resilience

### 5. Expiry and Time-Based Access Control

- Root tokens expire after 1 hour
- Attenuated tokens expire after 5 minutes
- Each request includes a current timestamp, and tokens with expired checks are rejected

### 6. Datalog-Based Authorization Policies

- Policies are declarative, making them less prone to logic errors
- Checks in tokens are constraints that must be satisfied for authorization
- Ambient facts from the request (e.g., resource, operation, time) are evaluated against token facts

## Testing

### Test Cases Included

The implementation includes all required security tests:

1. **Happy Path**: Root token can access authorized resources
2. **Attenuated Token**: Restricted token only works for specified resources
3. **Wrong Resource**: Token for file-abc-123 is rejected for file-xyz-999
4. **Wrong Operation**: Read-only token is rejected for write operations
5. **Expired Token**: Tokens past their expiry time are rejected
6. **Tampered Token**: Modified tokens with broken signature chains are rejected

### Manual Testing

1. **Start the service**:
   ```bash
   docker-compose up
   ```

2. **Generate a signature** (using a wallet or signing library):
   - Use the EIP-191 standard with message: `"Biscuit issuer key for biscuit-api-service-v1"`
   - For testing, you can use a known private key

3. **Run test requests** (see Usage Examples above)

4. **Inspect tokens** (if biscuit-cli is available):
   ```bash
   echo <token_b64> | biscuit inspect
   ```

## Environment Variables

Configure the application using environment variables (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_DOMAIN` | `biscuit-api-service-v1` | Domain string for signing (prevents signature reuse) |
| `FLASK_ENV` | `production` | Flask environment (`development` or `production`) |
| `FLASK_DEBUG` | `False` | Enable/disable Flask debug mode |
| `HOST` | `0.0.0.0` | Server host address |
| `PORT` | `5000` | Server port |

## Troubleshooting

### "Signature verification failed"
- Ensure the signature is generated using EIP-191 (personal_sign)
- Verify the message matches: `"Biscuit issuer key for {APP_DOMAIN}"`
- Check that the address in the request matches the signer's address

### "Authorization failed: Check failed"
- Verify the token hasn't expired
- Check that attenuation restrictions match the request (file_id, operation)
- Inspect the token using `biscuit inspect` to see its contents

### "Invalid token"
- Ensure the token is a valid base64-encoded Biscuit
- Verify the public key matches the token's issuer
- Check that the token hasn't been tampered with

### Service won't start
- Ensure all dependencies are installed: `pip install -r requirements.txt`
- Check that port 5000 is not in use
- Verify the `.env` file is properly formatted

## Production Considerations

⚠️ **This is a demonstration implementation. For production use, consider**:

1. **Key Management**:
   - Never store wallet private keys in the application
   - Implement secure key rotation if storing public keys

2. **Token Revocation**:
   - Implement a denylist service for urgent revocation needs
   - Use very short token expiry times (5-15 minutes)

3. **Rate Limiting**:
   - Add rate limiting to prevent brute-force attacks
   - Implement CAPTCHA for sensitive endpoints

4. **HTTPS**:
   - Always use HTTPS in production to prevent signature interception
   - Use TLS 1.3 with strong cipher suites

5. **Logging & Monitoring**:
   - Log all authorization failures for security auditing
   - Monitor for suspicious patterns (repeated failed attempts, etc.)

6. **Database**:
   - Replace mock file storage with a real database
   - Implement access control lists (ACLs) at the storage layer

7. **Error Handling**:
   - Avoid exposing internal error details to clients
   - Log full errors server-side for debugging

## References

- **Eclipse Biscuit**: https://www.biscuitsec.org/
- **EIP-191 (EIP-191)**: https://eips.ethereum.org/EIPS/eip-191
- **Datalog**: https://en.wikipedia.org/wiki/Datalog
- **Ed25519**: https://ed25519.cr.yp.to/
- **Ethereum Signing**: https://docs.metamask.io/guide/signing-data.html

## License

This project is provided for educational purposes as part of the Partnr technical assessment.

## Support

For issues or questions, please refer to the documentation above or submit an issue to the project repository.
