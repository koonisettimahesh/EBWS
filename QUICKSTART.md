# Quick Start Guide

## 🚀 Get Started in 5 Minutes

### Prerequisites
- Docker and Docker Compose installed
- (Optional) Python 3.11+ and pip for local development

### Option 1: Using Docker (Recommended)

```bash
# Navigate to the project directory
cd biscuit-api-service

# Build and start the service
docker-compose up --build

# Wait for the service to start (you'll see Flask startup logs)
```

The API will be available at `http://localhost:5000`

### Option 2: Local Development

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the application
python app.py
```

## ✅ Verify Service is Running

```bash
curl http://localhost:5000/health
```

Expected response:
```json
{"status": "healthy", "service": "biscuit-api-service"}
```

## 🧪 Run Tests

```bash
# Make sure the service is running first

# Install test dependencies
pip install requests eth-account eth-keys eth-utils

# Run the test suite
python test_api.py
```

## 📝 Quick API Example

### 1. Mint a Token

```bash
curl -X POST http://localhost:5000/auth/mint \
  -H "Content-Type: application/json" \
  -d '{
    "address": "0x1234567890123456789012345678901234567890",
    "signature": "0x..."
  }'
```

### 2. Access a File

```bash
curl -H "Authorization: Bearer <token_from_mint>" \
  http://localhost:5000/files/file-abc-123
```

### 3. Attenuate Token

```bash
curl -X POST http://localhost:5000/token/attenuate \
  -H "Content-Type: application/json" \
  -d '{
    "token": "<token_from_mint>",
    "publicKey": "<public_key_from_mint>",
    "restrictions": {
      "file_id": "file-abc-123",
      "operation": "read"
    }
  }'
```

## 📚 For More Details

See `README.md` for comprehensive documentation covering:
- Architecture overview
- Complete API reference
- Security features
- Testing strategies
- Production considerations

## 🐛 Troubleshooting

**Service won't start?**
- Ensure Docker daemon is running: `docker ps`
- Check port 5000 is free: `lsof -i :5000` (macOS/Linux) or `netstat -ano | findstr :5000` (Windows)
- View logs: `docker-compose logs -f`

**Tests fail?**
- Ensure service is healthy: `curl http://localhost:5000/health`
- Check test script can connect: `python test_api.py`
- Review test output for specific error messages

**Issues with dependencies?**
- Rebuild image: `docker-compose down && docker-compose up --build`
- Clear pip cache: `pip cache purge`

## 🛑 Stopping the Service

```bash
# Docker
docker-compose down

# Local (press Ctrl+C in terminal running Flask)
```

---

**Next Steps**: Read `README.md` for full documentation and advanced usage.
