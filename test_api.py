#!/usr/bin/env python3
"""
Test script for the Biscuit API Service
Tests all endpoints and security scenarios
"""

import requests
import json
import sys
from datetime import datetime, timedelta, timezone
from eth_account import Account
from eth_account.messages import encode_defunct

# Configuration
BASE_URL = "http://localhost:5000"
APP_DOMAIN = "biscuit-api-service-v1"

# Test wallet (for demo purposes only)
TEST_PRIVATE_KEY = "0x1111111111111111111111111111111111111111111111111111111111111111"
TEST_ADDRESS = "0x19e7e376e7c213b7e7e7e46cc70a5dd086daff2a"

# ANSI color codes for output
GREEN = '\033[92m'
RED = '\033[91m'
YELLOW = '\033[93m'
BLUE = '\033[94m'
RESET = '\033[0m'


def print_header(text):
    """Print a colored header"""
    print(f"\n{BLUE}{'='*60}{RESET}")
    print(f"{BLUE}{text:^60}{RESET}")
    print(f"{BLUE}{'='*60}{RESET}\n")


def print_test(text):
    """Print a test name"""
    print(f"{YELLOW}▶ {text}{RESET}")


def print_pass(text):
    """Print a passed test"""
    print(f"{GREEN}✓ {text}{RESET}")


def print_fail(text):
    """Print a failed test"""
    print(f"{RED}✗ {text}{RESET}")


def sign_message(private_key=TEST_PRIVATE_KEY, address=TEST_ADDRESS):
    """Sign a message with a wallet private key"""
    try:
        account = Account.from_key(private_key)
        message = encode_defunct(text=f"Biscuit issuer key for {APP_DOMAIN}")
        signed_message = account.sign_message(message)
        return signed_message.signature.hex()
    except Exception as e:
        print_fail(f"Failed to sign message: {str(e)}")
        return None


def test_health_check():
    """Test 1: Health check endpoint"""
    print_header("Test 1: Health Check")
    print_test("GET /health")
    
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        
        if response.status_code == 200:
            print_pass(f"Health check passed (Status: {response.status_code})")
            print(f"Response: {json.dumps(response.json(), indent=2)}")
            return True
        else:
            print_fail(f"Health check failed (Status: {response.status_code})")
            return False
    except requests.exceptions.ConnectionError:
        print_fail("Cannot connect to service. Is it running on localhost:5000?")
        return False
    except Exception as e:
        print_fail(f"Health check error: {str(e)}")
        return False


def test_mint_token():
    """Test 2: Mint a root Biscuit token"""
    print_header("Test 2: Mint Root Token")
    print_test("POST /auth/mint with valid signature")
    
    try:
        signature = sign_message()
        if not signature:
            print_fail("Could not generate signature")
            return None
        
        payload = {
            "address": TEST_ADDRESS,
            "signature": signature
        }
        
        response = requests.post(
            f"{BASE_URL}/auth/mint",
            json=payload,
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            token = data.get("token")
            public_key = data.get("publicKey")
            
            if token and public_key:
                print_pass("Token minted successfully")
                print(f"Token: {token[:50]}...")
                print(f"Public Key: {public_key[:40]}...")
                return {"token": token, "public_key": public_key, "address": TEST_ADDRESS}
            else:
                print_fail("Response missing token or publicKey")
                return None
        else:
            print_fail(f"Mint failed (Status: {response.status_code})")
            print(f"Response: {response.json()}")
            return None
    except Exception as e:
        print_fail(f"Mint error: {str(e)}")
        return None


def test_mint_invalid_signature():
    """Test 3: Mint fails with invalid signature"""
    print_header("Test 3: Mint with Invalid Signature")
    print_test("POST /auth/mint with mismatched address")
    
    try:
        signature = sign_message()
        payload = {
            "address": "0x9999999999999999999999999999999999999999",  # Wrong address
            "signature": signature
        }
        
        response = requests.post(
            f"{BASE_URL}/auth/mint",
            json=payload,
            timeout=5
        )
        
        if response.status_code == 403:
            print_pass(f"Correctly rejected invalid signature (Status: 403)")
            print(f"Error: {response.json().get('error')}")
            return True
        else:
            print_fail(f"Should have rejected (Status: {response.status_code})")
            return False
    except Exception as e:
        print_fail(f"Test error: {str(e)}")
        return False


def test_attenuate_token(token_data):
    """Test 4: Attenuate a token"""
    print_header("Test 4: Attenuate Token")
    print_test("POST /token/attenuate with file restrictions")
    
    if not token_data:
        print_fail("No token data provided")
        return None
    
    try:
        payload = {
            "token": token_data["token"],
            "publicKey": token_data["public_key"],
            "restrictions": {
                "file_id": "file-abc-123",
                "operation": "read"
            }
        }
        
        response = requests.post(
            f"{BASE_URL}/token/attenuate",
            json=payload,
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            attenuated_token = data.get("attenuated_token")
            
            if attenuated_token:
                print_pass("Token attenuated successfully")
                print(f"Attenuated Token: {attenuated_token[:50]}...")
                return {
                    "token": attenuated_token,
                    "public_key": token_data["public_key"],
                    "file_id": "file-abc-123"
                }
            else:
                print_fail("Response missing attenuated_token")
                return None
        else:
            print_fail(f"Attenuation failed (Status: {response.status_code})")
            print(f"Response: {response.json()}")
            return None
    except Exception as e:
        print_fail(f"Attenuation error: {str(e)}")
        return None


def test_access_file_with_root_token(token_data):
    """Test 5: Access file with root token"""
    print_header("Test 5: Access File with Root Token")
    print_test("GET /files/file-abc-123 with root token")
    
    if not token_data:
        print_fail("No token data provided")
        return False
    
    try:
        headers = {
            "Authorization": f"Bearer {token_data['token']}"
        }
        
        response = requests.get(
            f"{BASE_URL}/files/file-abc-123",
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 200:
            data = response.json()
            print_pass(f"File access granted (Status: 200)")
            print(f"File ID: {data.get('file_id')}")
            print(f"Content: {data.get('content')[:50]}...")
            return True
        else:
            print_fail(f"File access denied (Status: {response.status_code})")
            print(f"Response: {response.json()}")
            return False
    except Exception as e:
        print_fail(f"File access error: {str(e)}")
        return False


def test_access_file_with_attenuated_token(attenuated_data):
    """Test 6: Access file with attenuated token"""
    print_header("Test 6: Access File with Attenuated Token")
    print_test("GET /files/file-abc-123 with attenuated token")
    
    if not attenuated_data:
        print_fail("No attenuated token data provided")
        return False
    
    try:
        headers = {
            "Authorization": f"Bearer {attenuated_data['token']}"
        }
        
        response = requests.get(
            f"{BASE_URL}/files/{attenuated_data['file_id']}",
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 200:
            print_pass(f"File access granted with attenuated token (Status: 200)")
            return True
        else:
            print_fail(f"File access denied (Status: {response.status_code})")
            print(f"Response: {response.json()}")
            return False
    except Exception as e:
        print_fail(f"File access error: {str(e)}")
        return False


def test_wrong_resource(attenuated_data):
    """Test 7: Reject wrong resource"""
    print_header("Test 7: Wrong Resource (Security Test)")
    print_test("GET /files/file-xyz-999 with token attenuated for file-abc-123")
    
    if not attenuated_data:
        print_fail("No attenuated token data provided")
        return False
    
    try:
        headers = {
            "Authorization": f"Bearer {attenuated_data['token']}"
        }
        
        response = requests.get(
            f"{BASE_URL}/files/file-xyz-999",  # Different file
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 403:
            print_pass(f"Correctly rejected wrong resource (Status: 403)")
            print(f"Error: {response.json().get('error')[:60]}...")
            return True
        else:
            print_fail(f"Should have rejected (Status: {response.status_code})")
            return False
    except Exception as e:
        print_fail(f"Test error: {str(e)}")
        return False


def test_missing_auth_header():
    """Test 8: Missing authorization header"""
    print_header("Test 8: Missing Authorization Header (Security Test)")
    print_test("GET /files/file-abc-123 without token")
    
    try:
        response = requests.get(
            f"{BASE_URL}/files/file-abc-123",
            timeout=5
        )
        
        if response.status_code == 401:
            print_pass(f"Correctly rejected missing auth header (Status: 401)")
            print(f"Error: {response.json().get('error')}")
            return True
        else:
            print_fail(f"Should have rejected (Status: {response.status_code})")
            return False
    except Exception as e:
        print_fail(f"Test error: {str(e)}")
        return False


def test_invalid_token():
    """Test 9: Invalid token format"""
    print_header("Test 9: Invalid Token Format (Security Test)")
    print_test("GET /files/file-abc-123 with malformed token")
    
    try:
        headers = {
            "Authorization": "Bearer invalid_token_xyz"
        }
        
        response = requests.get(
            f"{BASE_URL}/files/file-abc-123",
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 401 or response.status_code == 403:
            print_pass(f"Correctly rejected invalid token (Status: {response.status_code})")
            return True
        else:
            print_fail(f"Should have rejected (Status: {response.status_code})")
            return False
    except Exception as e:
        print_fail(f"Test error: {str(e)}")
        return False


def test_deterministic_key_derivation():
    """Test 10: Verify deterministic key derivation"""
    print_header("Test 10: Deterministic Key Derivation")
    print_test("Mint token twice and verify same public key")
    
    try:
        # Mint first token
        signature = sign_message()
        payload1 = {
            "address": TEST_ADDRESS,
            "signature": signature
        }
        
        response1 = requests.post(
            f"{BASE_URL}/auth/mint",
            json=payload1,
            timeout=5
        )
        
        if response1.status_code != 200:
            print_fail("First mint failed")
            return False
        
        public_key1 = response1.json().get("publicKey")
        
        # Mint second token (same signature)
        response2 = requests.post(
            f"{BASE_URL}/auth/mint",
            json=payload1,
            timeout=5
        )
        
        if response2.status_code != 200:
            print_fail("Second mint failed")
            return False
        
        public_key2 = response2.json().get("publicKey")
        
        # Compare public keys
        if public_key1 == public_key2:
            print_pass("Key derivation is deterministic")
            print(f"Public Key: {public_key1}")
            return True
        else:
            print_fail("Keys do not match (not deterministic)")
            return False
    except Exception as e:
        print_fail(f"Test error: {str(e)}")
        return False


def run_all_tests():
    """Run all test cases"""
    print(f"\n{BLUE}{'*'*60}{RESET}")
    print(f"{BLUE}  Biscuit API Service - Comprehensive Test Suite{RESET}")
    print(f"{BLUE}{'*'*60}{RESET}")
    print(f"\nTarget URL: {BASE_URL}")
    print(f"App Domain: {APP_DOMAIN}")
    
    # Track results
    results = {
        "passed": 0,
        "failed": 0,
        "skipped": 0
    }
    
    # Test 1: Health check
    if test_health_check():
        results["passed"] += 1
    else:
        results["failed"] += 1
        print_fail("\n⚠ Service is not running. Skipping remaining tests.")
        return results
    
    # Test 2: Mint token
    token_data = test_mint_token()
    if token_data:
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    # Test 3: Invalid signature
    if test_mint_invalid_signature():
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    # Test 4: Attenuate token
    attenuated_data = test_attenuate_token(token_data)
    if attenuated_data:
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    # Test 5: Access with root token
    if token_data and test_access_file_with_root_token(token_data):
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    # Test 6: Access with attenuated token
    if attenuated_data and test_access_file_with_attenuated_token(attenuated_data):
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    # Test 7: Wrong resource
    if attenuated_data and test_wrong_resource(attenuated_data):
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    # Test 8: Missing auth header
    if test_missing_auth_header():
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    # Test 9: Invalid token
    if test_invalid_token():
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    # Test 10: Deterministic key derivation
    if test_deterministic_key_derivation():
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    # Test 11: Incorrect operation (write on read-only token)
    if test_incorrect_operation(token_data):
        results["passed"] += 1
    else:
        results["failed"] += 1

    # Test 12: Expired token
    if test_expired_token(token_data):
        results["passed"] += 1
    else:
        results["failed"] += 1

    # Test 13: Tampered token
    if attenuated_data and test_tampered_token(attenuated_data):
        results["passed"] += 1
    else:
        results["failed"] += 1
    
    return results


def test_incorrect_operation(token_data):
    """Test 11: Incorrect Operation (Security Test)"""
    print_header("Test 11: Incorrect Operation (Security Test)")
    print_test("POST /files/file-abc-123 with token restricted to 'read'")
    
    if not token_data:
        print_fail("No token data provided")
        return False
        
    try:
        # Attenuate token for read operation
        payload = {
            "token": token_data["token"],
            "publicKey": token_data["public_key"],
            "restrictions": {
                "file_id": "file-abc-123",
                "operation": "read"
            }
        }
        
        response_attenuate = requests.post(
            f"{BASE_URL}/token/attenuate",
            json=payload,
            timeout=5
        )
        
        if response_attenuate.status_code != 200:
            print_fail("Failed to attenuate token for operation test")
            return False
            
        attenuated_token = response_attenuate.json().get("attenuated_token")
        
        # Send the POST request (write operation)
        headers = {
            "Authorization": f"Bearer {attenuated_token}"
        }
        
        response = requests.post(
            f"{BASE_URL}/files/file-abc-123",
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 403:
            print_pass("Correctly rejected write operation for read-only token (Status: 403)")
            return True
        else:
            print_fail(f"Should have rejected with 403 (Status: {response.status_code})")
            return False
    except Exception as e:
        print_fail(f"Test error: {str(e)}")
        return False


def test_expired_token(token_data):
    """Test 12: Expired Token (Security Test)"""
    print_header("Test 12: Expired Token (Security Test)")
    print_test("GET /files/file-abc-123 with expired token (-10s expiry)")
    
    if not token_data:
        print_fail("No token data provided")
        return False
        
    try:
        # Attenuate token with -10 seconds expiry (already expired)
        payload = {
            "token": token_data["token"],
            "publicKey": token_data["public_key"],
            "restrictions": {
                "file_id": "file-abc-123",
                "operation": "read",
                "expiry_seconds": -10
            }
        }
        
        response_attenuate = requests.post(
            f"{BASE_URL}/token/attenuate",
            json=payload,
            timeout=5
        )
        
        if response_attenuate.status_code != 200:
            print_fail("Failed to attenuate token for expiry test")
            return False
            
        expired_token = response_attenuate.json().get("attenuated_token")
        
        headers = {
            "Authorization": f"Bearer {expired_token}"
        }
        
        response = requests.get(
            f"{BASE_URL}/files/file-abc-123",
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 403:
            print_pass("Correctly rejected expired token (Status: 403)")
            return True
        else:
            print_fail(f"Should have rejected with 403 (Status: {response.status_code})")
            return False
    except Exception as e:
        print_fail(f"Test error: {str(e)}")
        return False


def test_tampered_token(attenuated_data):
    """Test 13: Tampered Token (Security Test)"""
    print_header("Test 13: Tampered Token (Security Test)")
    print_test("GET /files/file-abc-123 with tampered/modified base64 token")
    
    if not attenuated_data:
        print_fail("No attenuated token data provided")
        return False
        
    try:
        # Tamper with the token by changing some characters in the base64 string
        original_token = attenuated_data["token"]
        # Replace some characters in the middle of the base64 string
        tampered_token = original_token[:-10] + "ABCDEFGHIJ"
        
        headers = {
            "Authorization": f"Bearer {tampered_token}"
        }
        
        response = requests.get(
            f"{BASE_URL}/files/{attenuated_data['file_id']}",
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 403:
            print_pass("Correctly rejected tampered token with 403 Forbidden")
            return True
        else:
            print_fail(f"Should have rejected with 403 (Status: {response.status_code})")
            return False
    except Exception as e:
        print_fail(f"Test error: {str(e)}")
        return False




def print_summary(results):
    """Print test summary"""
    total = results["passed"] + results["failed"] + results["skipped"]
    
    print_header("Test Summary")
    print(f"{GREEN}Passed: {results['passed']}{RESET}")
    print(f"{RED}Failed: {results['failed']}{RESET}")
    print(f"{YELLOW}Skipped: {results['skipped']}{RESET}")
    print(f"\nTotal: {total}")
    
    if results["failed"] == 0 and results["passed"] > 0:
        print(f"\n{GREEN}{'='*60}{RESET}")
        print(f"{GREEN}  All tests passed! ✓{RESET}")
        print(f"{GREEN}{'='*60}{RESET}\n")
        return 0
    else:
        print(f"\n{RED}{'='*60}{RESET}")
        print(f"{RED}  Some tests failed. See details above.{RESET}")
        print(f"{RED}{'='*60}{RESET}\n")
        return 1


if __name__ == "__main__":
    try:
        results = run_all_tests()
        exit_code = print_summary(results)
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print(f"\n{YELLOW}Tests interrupted by user{RESET}")
        sys.exit(1)
    except Exception as e:
        print(f"\n{RED}Unexpected error: {str(e)}{RESET}")
        sys.exit(1)
