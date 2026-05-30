# API Curl Examples

This file contains curl command examples for testing the Biscuit API Service.

## Prerequisites

- Service running on `http://localhost:5000`
- `curl` installed
- `jq` (optional, for pretty JSON output)

## 1. Health Check

**Check if the service is running**:

```bash
curl http://localhost:5000/health
```

**Expected Output**:
```json
{
  "status": "healthy",
  "service": "biscuit-api-service"
}
```

---

## 2. Mint a Root Token

First, you need a wallet signature. For testing, you can:

### Option A: Use a Known Wallet

If using the test wallet hardcoded in the service:

```bash
# Generate signature (requires Python with eth-account)
SIGNATURE=$(python3 << 'EOF'
from eth_account import Account
from eth_account.messages import encode_defunct

private_key = "0x1111111111111111111111111111111111111111111111111111111111111111"
account = Account.from_key(private_key)
message = encode_defunct(text="Biscuit issuer key for biscuit-api-service-v1")
signed = account.sign_message(message)
print(signed.signature.hex())
EOF
)

# Mint token
curl -X POST http://localhost:5000/auth/mint \
  -H "Content-Type: application/json" \
  -d "{
    \"address\": \"0x1234567890123456789012345678901234567890\",
    \"signature\": \"$SIGNATURE\"
  }" | jq .
```

### Option B: Manual Signature

If you have a signature from your wallet:

```bash
curl -X POST http://localhost:5000/auth/mint \
  -H "Content-Type: application/json" \
  -d '{
    "address": "0x1234567890123456789012345678901234567890",
    "signature": "0x1234567890abcdef..."
  }' | jq .
```

**Expected Output**:
```json
{
  "token": "EnQBCjYKBnVzZXIoCjAx...",
  "publicKey": "5a4c3c2a1e0f..."
}
```

**Save for later use**:
```bash
TOKEN=$(curl -s -X POST http://localhost:5000/auth/mint \
  -H "Content-Type: application/json" \
  -d '{"address":"0x...", "signature":"0x..."}' | jq -r '.token')

PUBLIC_KEY=$(curl -s -X POST http://localhost:5000/auth/mint \
  -H "Content-Type: application/json" \
  -d '{"address":"0x...", "signature":"0x..."}' | jq -r '.publicKey')

echo "Token: $TOKEN"
echo "Public Key: $PUBLIC_KEY"
```

---

## 3. Access File with Root Token

**Using the token from Step 2**:

```bash
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:5000/files/file-abc-123 | jq .
```

**Expected Output**:
```json
{
  "file_id": "file-abc-123",
  "content": "This is the content of file abc 123. It contains important data."
}
```

**Without jq** (plain curl):
```bash
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:5000/files/file-abc-123
```

---

## 4. Attenuate Token with Restrictions

**Create a restricted token for a specific file and operation**:

```bash
ATTENUATED=$(curl -s -X POST http://localhost:5000/token/attenuate \
  -H "Content-Type: application/json" \
  -d "{
    \"token\": \"$TOKEN\",
    \"publicKey\": \"$PUBLIC_KEY\",
    \"restrictions\": {
      \"file_id\": \"file-abc-123\",
      \"operation\": \"read\"
    }
  }" | jq -r '.attenuated_token')

echo "Attenuated Token: $ATTENUATED"
```

**Or save to variable directly**:
```bash
curl -X POST http://localhost:5000/token/attenuate \
  -H "Content-Type: application/json" \
  -d '{
    "token": "EnQBCjYKBnVzZXIoCjAx...",
    "publicKey": "5a4c3c2a1e0f...",
    "restrictions": {
      "file_id": "file-abc-123",
      "operation": "read"
    }
  }' | jq .
```

**Expected Output**:
```json
{
  "attenuated_token": "EnQBCjYKBnVzZXIoCjAx..."
}
```

---

## 5. Access File with Attenuated Token

**Use the attenuated token from Step 4**:

```bash
curl -H "Authorization: Bearer $ATTENUATED" \
  http://localhost:5000/files/file-abc-123 | jq .
```

**Expected Output**: Same as Step 3 (successful access)

---

## 6. Test Wrong Resource (Security Test)

**Try to access a different file with token attenuated for file-abc-123**:

```bash
curl -H "Authorization: Bearer $ATTENUATED" \
  http://localhost:5000/files/file-xyz-999
```

**Expected Output** (403 Forbidden):
```json
{
  "error": "Authorization failed: check..."
}
```

**HTTP Status Code**: 403

---

## 7. Test Missing Authorization Header

**Try to access file without token**:

```bash
curl http://localhost:5000/files/file-abc-123
```

**Expected Output** (401 Unauthorized):
```json
{
  "error": "Missing or malformed Authorization header"
}
```

**HTTP Status Code**: 401

---

## 8. Test Invalid Token Format

**Try with malformed token**:

```bash
curl -H "Authorization: Bearer invalid_token_xyz" \
  http://localhost:5000/files/file-abc-123
```

**Expected Output** (401 or 403):
```json
{
  "error": "Invalid token: ..."
}
```

---

## 9. Test Invalid Signature

**Try to mint with mismatched address**:

```bash
curl -X POST http://localhost:5000/auth/mint \
  -H "Content-Type: application/json" \
  -d '{
    "address": "0x9999999999999999999999999999999999999999",
    "signature": "0x1234567890abcdef..."
  }'
```

**Expected Output** (403 Forbidden):
```json
{
  "error": "Signature verification failed. Address mismatch."
}
```

**HTTP Status Code**: 403

---

## 10. Test File Not Found

**Try to access non-existent file**:

```bash
curl -H "Authorization: Bearer $TOKEN" \
  http://localhost:5000/files/non-existent-file
```

**Expected Output** (404 Not Found):
```json
{
  "error": "File not found"
}
```

**HTTP Status Code**: 404

---

## Available Test Files

The service includes these mock files:
- `file-abc-123`: "This is the content of file abc 123. It contains important data."
- `file-xyz-999`: "This is the content of file xyz 999. Another important file."
- `file-demo-001`: "Demo file for testing purposes."

---

## Complete Workflow Example

**Execute this complete workflow**:

```bash
#!/bin/bash

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}1. Health Check${NC}"
curl http://localhost:5000/health | jq .

echo -e "\n${BLUE}2. Generating signature and minting token...${NC}"

# Generate signature using Python
SIGNATURE=$(python3 << 'EOF'
from eth_account import Account
from eth_account.messages import encode_defunct

private_key = "0x1111111111111111111111111111111111111111111111111111111111111111"
account = Account.from_key(private_key)
message = encode_defunct(text="Biscuit issuer key for biscuit-api-service-v1")
signed = account.sign_message(message)
print(signed.signature.hex())
EOF
)

# Mint token
RESPONSE=$(curl -s -X POST http://localhost:5000/auth/mint \
  -H "Content-Type: application/json" \
  -d "{
    \"address\": \"0x1234567890123456789012345678901234567890\",
    \"signature\": \"$SIGNATURE\"
  }")

TOKEN=$(echo $RESPONSE | jq -r '.token')
PUBLIC_KEY=$(echo $RESPONSE | jq -r '.publicKey')

echo -e "${GREEN}Token minted!${NC}"
echo "Token: ${TOKEN:0:50}..."
echo "Public Key: ${PUBLIC_KEY:0:40}..."

echo -e "\n${BLUE}3. Accessing file with root token${NC}"
curl -s -H "Authorization: Bearer $TOKEN" \
  http://localhost:5000/files/file-abc-123 | jq .

echo -e "\n${BLUE}4. Attenuating token...${NC}"
ATTENUATED=$(curl -s -X POST http://localhost:5000/token/attenuate \
  -H "Content-Type: application/json" \
  -d "{
    \"token\": \"$TOKEN\",
    \"publicKey\": \"$PUBLIC_KEY\",
    \"restrictions\": {
      \"file_id\": \"file-abc-123\",
      \"operation\": \"read\"
    }
  }" | jq -r '.attenuated_token')

echo -e "${GREEN}Token attenuated!${NC}"
echo "Attenuated Token: ${ATTENUATED:0:50}..."

echo -e "\n${BLUE}5. Accessing file with attenuated token${NC}"
curl -s -H "Authorization: Bearer $ATTENUATED" \
  http://localhost:5000/files/file-abc-123 | jq .

echo -e "\n${BLUE}6. Attempting to access wrong resource (should fail)${NC}"
curl -s -H "Authorization: Bearer $ATTENUATED" \
  http://localhost:5000/files/file-xyz-999 | jq .

echo -e "\n${GREEN}Workflow complete!${NC}"
```

Save this as `test_workflow.sh` and run:
```bash
chmod +x test_workflow.sh
./test_workflow.sh
```

---

## Using with Different Tools

### HTTPie

```bash
# More user-friendly than curl
http POST localhost:5000/auth/mint \
  address="0x..." \
  signature="0x..."
```

### Postman

1. Create a new POST request
2. URL: `http://localhost:5000/auth/mint`
3. Body (raw JSON):
   ```json
   {
     "address": "0x1234567890123456789012345678901234567890",
     "signature": "0x..."
   }
   ```
4. Click Send

### Python Requests

```python
import requests

BASE_URL = "http://localhost:5000"

# Mint token
response = requests.post(
    f"{BASE_URL}/auth/mint",
    json={
        "address": "0x1234567890123456789012345678901234567890",
        "signature": "0x..."
    }
)
data = response.json()
token = data["token"]

# Access file
headers = {"Authorization": f"Bearer {token}"}
response = requests.get(f"{BASE_URL}/files/file-abc-123", headers=headers)
print(response.json())
```

### JavaScript/Node.js

```javascript
const BASE_URL = 'http://localhost:5000';

// Mint token
const mintResponse = await fetch(`${BASE_URL}/auth/mint`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    address: '0x1234567890123456789012345678901234567890',
    signature: '0x...'
  })
});

const { token } = await mintResponse.json();

// Access file
const fileResponse = await fetch(`${BASE_URL}/files/file-abc-123`, {
  headers: { 'Authorization': `Bearer ${token}` }
});

const fileData = await fileResponse.json();
console.log(fileData);
```

---

## Debugging Tips

### Check HTTP Status Code

```bash
# Show HTTP status code
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5000/health

# Expected: 200 for /health, 403 for bad signature, 401 for missing token, etc.
```

### See Response Headers

```bash
curl -i http://localhost:5000/health
```

### Enable Verbose Output

```bash
curl -v http://localhost:5000/health
```

### Pretty Print JSON

```bash
curl http://localhost:5000/health | jq '.'

# Or with Python
curl http://localhost:5000/health | python -m json.tool
```

### Save Response to File

```bash
curl http://localhost:5000/health > response.json
```

---

## Useful Bash Functions

Add these to your `.bashrc` or `.zshrc`:

```bash
# Pretty-print JSON
json() {
  python3 -m json.tool
}

# Make a GET request with auth
get_file() {
  local file_id=$1
  local token=$2
  curl -s -H "Authorization: Bearer $token" \
    "http://localhost:5000/files/$file_id" | jq .
}

# Mint a token
mint_token() {
  local address=$1
  local signature=$2
  curl -s -X POST http://localhost:5000/auth/mint \
    -H "Content-Type: application/json" \
    -d "{\"address\": \"$address\", \"signature\": \"$signature\"}" | jq .
}

# Usage:
# get_file file-abc-123 $TOKEN
# mint_token 0x1234... 0xabcd...
```

---

## Performance Testing

**Load test the service** (requires `ab` or `vegeta`):

```bash
# Using Apache Bench (hit health endpoint 1000 times)
ab -n 1000 -c 100 http://localhost:5000/health

# Using vegeta (more advanced)
echo "GET http://localhost:5000/health" | vegeta attack -duration=30s -rate=100 | vegeta report
```

---

## Conclusion

These examples cover all major API operations and security scenarios. Start with basic health checks and health checks before moving on to token minting and authorization flows.

For more information, see the main README.md and test_api.py for automated testing.
