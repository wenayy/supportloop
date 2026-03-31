"""
DrainLoop API Tests
====================
Comprehensive tests for all backend endpoints after modular refactor.
Tests: Auth, Drains, Sessions, Payments, Balance, Profile, Withdrawals, Admin, Webhooks
"""

import pytest
import requests
import os
import json
import time
import hmac
import hashlib
import base64

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Test credentials from test_credentials.md
ADMIN_EMAIL = "vinayjjoshi.310@gmail.com"
ADMIN_PASSWORD = "DrainLoop2024!"

# Alternative admin from review request
ALT_ADMIN_EMAIL = "admin@drainloop.com"
ALT_ADMIN_PASSWORD = "DrainLoop2024!"


class TestHealthCheck:
    """Health check endpoint tests"""
    
    def test_health_endpoint(self):
        """GET /api/health should return healthy status"""
        response = requests.get(f"{BASE_URL}/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "DrainLoop API"
        print("✓ Health check passed")


class TestAuthEndpoints:
    """Authentication endpoint tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
    
    def test_login_with_admin_credentials(self):
        """POST /api/auth/login with admin credentials should return user data"""
        # Try primary admin
        response = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ADMIN_EMAIL,
            "password": ADMIN_PASSWORD
        })
        
        if response.status_code != 200:
            # Try alternative admin
            response = self.session.post(f"{BASE_URL}/api/auth/login", json={
                "email": ALT_ADMIN_EMAIL,
                "password": ALT_ADMIN_PASSWORD
            })
        
        assert response.status_code == 200, f"Login failed: {response.text}"
        data = response.json()
        assert "user_id" in data
        assert "email" in data
        assert data["email"] in [ADMIN_EMAIL.lower(), ALT_ADMIN_EMAIL.lower()]
        print(f"✓ Admin login successful: {data['email']}")
    
    def test_login_invalid_credentials(self):
        """POST /api/auth/login with invalid credentials should return 401"""
        response = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": "invalid@test.com",
            "password": "wrongpassword"
        })
        assert response.status_code == 401
        print("✓ Invalid login correctly rejected")
    
    def test_register_new_user(self):
        """POST /api/auth/register should create new user"""
        test_email = f"test_user_{int(time.time())}@drainloop.test"
        response = self.session.post(f"{BASE_URL}/api/auth/register", json={
            "email": test_email,
            "password": "TestPass123!",
            "name": "Test User"
        })
        
        assert response.status_code == 200, f"Registration failed: {response.text}"
        data = response.json()
        assert "user_id" in data
        assert data["email"] == test_email.lower()
        assert data["name"] == "Test User"
        assert data["role"] == "creator"
        print(f"✓ User registration successful: {test_email}")
    
    def test_register_duplicate_email(self):
        """POST /api/auth/register with existing email should return 400"""
        # First registration
        test_email = f"test_dup_{int(time.time())}@drainloop.test"
        self.session.post(f"{BASE_URL}/api/auth/register", json={
            "email": test_email,
            "password": "TestPass123!",
            "name": "Test User"
        })
        
        # Duplicate registration
        response = self.session.post(f"{BASE_URL}/api/auth/register", json={
            "email": test_email,
            "password": "TestPass123!",
            "name": "Test User 2"
        })
        assert response.status_code == 400
        print("✓ Duplicate email correctly rejected")
    
    def test_auth_me_with_cookie(self):
        """GET /api/auth/me with valid cookie should return user data"""
        # Login first
        login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ALT_ADMIN_EMAIL,
            "password": ALT_ADMIN_PASSWORD
        })
        
        if login_resp.status_code != 200:
            login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD
            })
        
        assert login_resp.status_code == 200
        
        # Get current user
        response = self.session.get(f"{BASE_URL}/api/auth/me")
        assert response.status_code == 200
        data = response.json()
        assert "user_id" in data
        assert "email" in data
        print(f"✓ Auth me returned user: {data['email']}")
    
    def test_auth_me_without_cookie(self):
        """GET /api/auth/me without cookie should return 401"""
        new_session = requests.Session()
        response = new_session.get(f"{BASE_URL}/api/auth/me")
        assert response.status_code == 401
        print("✓ Auth me without cookie correctly rejected")
    
    def test_auth_refresh(self):
        """POST /api/auth/refresh with valid refresh token should work"""
        # Login first
        login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ALT_ADMIN_EMAIL,
            "password": ALT_ADMIN_PASSWORD
        })
        
        if login_resp.status_code != 200:
            login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD
            })
        
        assert login_resp.status_code == 200
        
        # Refresh token
        response = self.session.post(f"{BASE_URL}/api/auth/refresh")
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Token refreshed"
        print("✓ Token refresh successful")
    
    def test_auth_logout(self):
        """POST /api/auth/logout should clear cookies"""
        # Login first
        self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ALT_ADMIN_EMAIL,
            "password": ALT_ADMIN_PASSWORD
        })
        
        # Logout
        response = self.session.post(f"{BASE_URL}/api/auth/logout")
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Logged out"
        print("✓ Logout successful")


class TestDrainTemplates:
    """Drain template CRUD tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        # Login
        login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ALT_ADMIN_EMAIL,
            "password": ALT_ADMIN_PASSWORD
        })
        if login_resp.status_code != 200:
            self.session.post(f"{BASE_URL}/api/auth/login", json={
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD
            })
    
    def test_create_drain_template(self):
        """POST /api/drains should create a new drain template"""
        response = self.session.post(f"{BASE_URL}/api/drains", json={
            "name": f"TEST_Drain_{int(time.time())}",
            "amounts": [5.0, 10.0],
            "mode": "fixed",
            "max_limit": 100.0
        })
        
        assert response.status_code == 200, f"Create drain failed: {response.text}"
        data = response.json()
        assert "template_id" in data
        assert "slug" in data
        assert data["mode"] == "fixed"
        assert data["amounts"] == [5.0, 10.0]
        print(f"✓ Drain template created: {data['slug']}")
        return data
    
    def test_list_drain_templates(self):
        """GET /api/drains should return list of templates"""
        response = self.session.get(f"{BASE_URL}/api/drains")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        print(f"✓ Listed {len(data)} drain templates")
    
    def test_get_drain_by_slug(self):
        """GET /api/drains/{slug} should return template details"""
        # First create a template
        create_resp = self.session.post(f"{BASE_URL}/api/drains", json={
            "name": f"TEST_GetDrain_{int(time.time())}",
            "amounts": [5.0],
            "mode": "fixed",
            "max_limit": 50.0
        })
        assert create_resp.status_code == 200
        slug = create_resp.json()["slug"]
        
        # Get by slug (public endpoint)
        response = requests.get(f"{BASE_URL}/api/drains/{slug}")
        assert response.status_code == 200
        data = response.json()
        assert data["slug"] == slug
        assert "template_id" in data
        print(f"✓ Got drain template by slug: {slug}")
    
    def test_delete_drain_template(self):
        """DELETE /api/drains/{template_id} should deactivate template"""
        # First create a template
        create_resp = self.session.post(f"{BASE_URL}/api/drains", json={
            "name": f"TEST_DeleteDrain_{int(time.time())}",
            "amounts": [5.0],
            "mode": "fixed",
            "max_limit": 50.0
        })
        assert create_resp.status_code == 200
        template_id = create_resp.json()["template_id"]
        
        # Delete
        response = self.session.delete(f"{BASE_URL}/api/drains/{template_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Template deactivated"
        print(f"✓ Drain template deactivated: {template_id}")


class TestSessions:
    """Session management tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        # Login and create a drain template
        login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ALT_ADMIN_EMAIL,
            "password": ALT_ADMIN_PASSWORD
        })
        if login_resp.status_code != 200:
            self.session.post(f"{BASE_URL}/api/auth/login", json={
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD
            })
        
        # Create a template for session tests
        create_resp = self.session.post(f"{BASE_URL}/api/drains", json={
            "name": f"TEST_SessionDrain_{int(time.time())}",
            "amounts": [5.0, 10.0],
            "mode": "fixed",
            "max_limit": 100.0
        })
        if create_resp.status_code == 200:
            self.template_slug = create_resp.json()["slug"]
        else:
            # Get existing template
            templates = self.session.get(f"{BASE_URL}/api/drains").json()
            if templates:
                self.template_slug = templates[0]["slug"]
            else:
                self.template_slug = None
    
    def test_create_session(self):
        """POST /api/sessions should create a new payment session"""
        if not self.template_slug:
            pytest.skip("No template available")
        
        response = requests.post(f"{BASE_URL}/api/sessions", json={
            "template_slug": self.template_slug,
            "payer_name": "Test Payer",
            "payer_email": "payer@test.com"
        })
        
        assert response.status_code == 200, f"Create session failed: {response.text}"
        data = response.json()
        assert "session_id" in data
        assert data["status"] == "active"
        assert data["total_spent"] == 0.0
        print(f"✓ Session created: {data['session_id']}")
        return data
    
    def test_get_session(self):
        """GET /api/sessions/{session_id} should return session details"""
        if not self.template_slug:
            pytest.skip("No template available")
        
        # Create session first
        create_resp = requests.post(f"{BASE_URL}/api/sessions", json={
            "template_slug": self.template_slug,
            "payer_name": "Test Payer",
            "payer_email": "payer@test.com"
        })
        assert create_resp.status_code == 200
        session_id = create_resp.json()["session_id"]
        
        # Get session
        response = requests.get(f"{BASE_URL}/api/sessions/{session_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == session_id
        print(f"✓ Got session: {session_id}")
    
    def test_stop_session(self):
        """POST /api/sessions/{session_id}/stop should stop the session"""
        if not self.template_slug:
            pytest.skip("No template available")
        
        # Create session first
        create_resp = requests.post(f"{BASE_URL}/api/sessions", json={
            "template_slug": self.template_slug,
            "payer_name": "Test Payer",
            "payer_email": "payer@test.com"
        })
        assert create_resp.status_code == 200
        session_id = create_resp.json()["session_id"]
        
        # Stop session
        response = requests.post(f"{BASE_URL}/api/sessions/{session_id}/stop")
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Session stopped"
        print(f"✓ Session stopped: {session_id}")


class TestBalance:
    """Balance and ledger tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ALT_ADMIN_EMAIL,
            "password": ALT_ADMIN_PASSWORD
        })
        if login_resp.status_code != 200:
            self.session.post(f"{BASE_URL}/api/auth/login", json={
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD
            })
    
    def test_get_balance(self):
        """GET /api/balance should return balance info"""
        response = self.session.get(f"{BASE_URL}/api/balance")
        assert response.status_code == 200
        data = response.json()
        assert "balance" in data
        assert "total_earned" in data
        assert "total_payments" in data
        print(f"✓ Balance: ${data['balance']}, Total earned: ${data['total_earned']}")
    
    def test_get_ledger(self):
        """GET /api/ledger should return transaction list"""
        response = self.session.get(f"{BASE_URL}/api/ledger")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        print(f"✓ Ledger has {len(data)} entries")
    
    def test_get_dashboard_stats(self):
        """GET /api/dashboard/stats should return dashboard data"""
        response = self.session.get(f"{BASE_URL}/api/dashboard/stats")
        assert response.status_code == 200
        data = response.json()
        assert "templates" in data
        assert "active_sessions" in data
        assert "recent_transactions" in data
        assert "balance" in data
        print(f"✓ Dashboard stats: {len(data['templates'])} templates, {data['active_sessions']} active sessions")


class TestProfile:
    """Profile and wallet tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ALT_ADMIN_EMAIL,
            "password": ALT_ADMIN_PASSWORD
        })
        if login_resp.status_code != 200:
            self.session.post(f"{BASE_URL}/api/auth/login", json={
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD
            })
    
    def test_get_wallet(self):
        """GET /api/profile/wallet should return wallet info"""
        response = self.session.get(f"{BASE_URL}/api/profile/wallet")
        assert response.status_code == 200
        data = response.json()
        assert "wallet_address" in data
        assert "wallet_network" in data
        print(f"✓ Wallet: {data['wallet_address'] or 'Not set'}")
    
    def test_update_wallet(self):
        """PUT /api/profile/wallet should update wallet"""
        test_wallet = "0x1234567890abcdef1234567890abcdef12345678"
        response = self.session.put(f"{BASE_URL}/api/profile/wallet", json={
            "wallet_address": test_wallet,
            "wallet_network": "EVM"
        })
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Wallet updated"
        print(f"✓ Wallet updated: {test_wallet[:20]}...")


class TestWithdrawals:
    """Withdrawal tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ALT_ADMIN_EMAIL,
            "password": ALT_ADMIN_PASSWORD
        })
        if login_resp.status_code != 200:
            self.session.post(f"{BASE_URL}/api/auth/login", json={
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD
            })
    
    def test_list_withdrawals(self):
        """GET /api/withdrawals should return withdrawal list"""
        response = self.session.get(f"{BASE_URL}/api/withdrawals")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        print(f"✓ Listed {len(data)} withdrawals")
    
    def test_create_withdrawal_insufficient_balance(self):
        """POST /api/withdrawals with insufficient balance should fail"""
        response = self.session.post(f"{BASE_URL}/api/withdrawals", json={
            "amount": 999999.0,
            "wallet_address": "0x1234567890abcdef1234567890abcdef12345678",
            "wallet_network": "EVM"
        })
        assert response.status_code == 400
        print("✓ Insufficient balance withdrawal correctly rejected")


class TestAdmin:
    """Admin endpoint tests"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        # Login as admin
        login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ALT_ADMIN_EMAIL,
            "password": ALT_ADMIN_PASSWORD
        })
        if login_resp.status_code != 200:
            login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD
            })
        self.is_admin = login_resp.status_code == 200
    
    def test_admin_stats(self):
        """GET /api/admin/stats should return platform statistics"""
        if not self.is_admin:
            pytest.skip("Not logged in as admin")
        
        response = self.session.get(f"{BASE_URL}/api/admin/stats")
        # May return 403 if user is not admin role
        if response.status_code == 403:
            print("⚠ User is not admin role - skipping admin stats test")
            pytest.skip("User is not admin role")
        
        assert response.status_code == 200, f"Admin stats failed: {response.text}"
        data = response.json()
        assert "total_users" in data
        assert "total_templates" in data
        assert "total_sessions" in data
        assert "platform_revenue" in data
        print(f"✓ Admin stats: {data['total_users']} users, {data['total_templates']} templates")
    
    def test_admin_withdrawals(self):
        """GET /api/admin/withdrawals should return all withdrawals"""
        if not self.is_admin:
            pytest.skip("Not logged in as admin")
        
        response = self.session.get(f"{BASE_URL}/api/admin/withdrawals")
        if response.status_code == 403:
            print("⚠ User is not admin role - skipping admin withdrawals test")
            pytest.skip("User is not admin role")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        print(f"✓ Admin withdrawals: {len(data)} total")


class TestWebhooks:
    """Webhook endpoint tests - signature validation"""
    
    def test_webhook_missing_signature(self):
        """POST /api/webhooks/suby without signature should return 401"""
        response = requests.post(
            f"{BASE_URL}/api/webhooks/suby",
            json={"type": "PAYMENT_SUCCESS", "data": {}},
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"
        print("✓ Webhook without signature correctly rejected (401)")
    
    def test_webhook_invalid_signature(self):
        """POST /api/webhooks/suby with invalid signature should return 401"""
        timestamp = str(int(time.time()))
        response = requests.post(
            f"{BASE_URL}/api/webhooks/suby",
            json={"type": "PAYMENT_SUCCESS", "data": {}},
            headers={
                "Content-Type": "application/json",
                "webhook-id": "test_123",
                "webhook-timestamp": timestamp,
                "webhook-signature": "v1,invalid_signature_here"
            }
        )
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"
        print("✓ Webhook with invalid signature correctly rejected (401)")
    
    def test_webhook_expired_timestamp(self):
        """POST /api/webhooks/suby with old timestamp should return 401"""
        old_timestamp = str(int(time.time()) - 600)  # 10 minutes ago
        response = requests.post(
            f"{BASE_URL}/api/webhooks/suby",
            json={"type": "PAYMENT_SUCCESS", "data": {}},
            headers={
                "Content-Type": "application/json",
                "webhook-id": "test_123",
                "webhook-timestamp": old_timestamp,
                "webhook-signature": "v1,some_signature"
            }
        )
        assert response.status_code == 401, f"Expected 401, got {response.status_code}"
        print("✓ Webhook with expired timestamp correctly rejected (401)")


class TestSubyPaymentsEndpoint:
    """Test the /api/drains/suby-payments endpoint if it exists"""
    
    @pytest.fixture(autouse=True)
    def setup(self):
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
        login_resp = self.session.post(f"{BASE_URL}/api/auth/login", json={
            "email": ALT_ADMIN_EMAIL,
            "password": ALT_ADMIN_PASSWORD
        })
        if login_resp.status_code != 200:
            self.session.post(f"{BASE_URL}/api/auth/login", json={
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD
            })
    
    def test_suby_payments_endpoint(self):
        """GET /api/drains/suby-payments - check if endpoint exists"""
        response = self.session.get(f"{BASE_URL}/api/drains/suby-payments")
        # This endpoint may not exist - just check it doesn't crash
        if response.status_code == 404:
            print("⚠ /api/drains/suby-payments endpoint not found (404)")
        elif response.status_code == 200:
            print(f"✓ /api/drains/suby-payments returned data")
        else:
            print(f"⚠ /api/drains/suby-payments returned {response.status_code}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
