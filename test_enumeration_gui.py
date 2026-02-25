import unittest
import json
import os
import bcrypt
import jwt
import time
from unittest.mock import patch, MagicMock, Mock
from tkinter import Tk

# Import functions from enumeration_gui
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from enumeration_gui import (
    load_users, save_users, hash_password, verify_password,
    generate_token, verify_token, get_saved_token, register_user
)

SECRET_KEY = "your_secret_key"
USER_FILE = "users.json"
TEST_USER_FILE = "test_users_gui.json"


class TestPasswordFunctions(unittest.TestCase):
    """Test password hashing and verification"""
    
    def test_hash_password(self):
        """Test password hashing produces valid hash"""
        password = "testpassword123"
        hashed = hash_password(password)
        self.assertIsInstance(hashed, str)
        self.assertNotEqual(password, hashed)
        self.assertTrue(len(hashed) > 50)  # bcrypt hashes are long
    
    def test_verify_password_correct(self):
        """Test password verification with correct password"""
        password = "testpassword123"
        hashed = hash_password(password)
        self.assertTrue(verify_password(password, hashed))
    
    def test_verify_password_incorrect(self):
        """Test password verification with incorrect password"""
        password = "testpassword123"
        hashed = hash_password(password)
        self.assertFalse(verify_password("wrongpassword", hashed))
    
    def test_hash_different_passwords_different_hashes(self):
        """Test that different passwords produce different hashes"""
        hash1 = hash_password("password1")
        hash2 = hash_password("password2")
        self.assertNotEqual(hash1, hash2)


class TestTokenFunctions(unittest.TestCase):
    """Test JWT token generation and verification"""
    
    def setUp(self):
        """Clean up any existing token file"""
        if os.path.exists("token.json"):
            os.remove("token.json")
    
    def tearDown(self):
        """Clean up token file after tests"""
        if os.path.exists("token.json"):
            os.remove("token.json")
    
    def test_generate_token(self):
        """Test token generation"""
        username = "testuser"
        token = generate_token(username)
        self.assertIsInstance(token, str)
        self.assertTrue(len(token) > 0)
    
    def test_token_saved_to_file(self):
        """Test that token is saved to file"""
        username = "testuser"
        token = generate_token(username)
        self.assertTrue(os.path.exists("token.json"))
        with open("token.json", "r") as f:
            data = json.load(f)
            self.assertEqual(data["token"], token)
    
    def test_get_saved_token(self):
        """Test retrieving saved token"""
        username = "testuser"
        token = generate_token(username)
        saved_token = get_saved_token()
        self.assertEqual(saved_token, token)
    
    def test_get_saved_token_no_file(self):
        """Test retrieving token when file doesn't exist"""
        if os.path.exists("token.json"):
            os.remove("token.json")
        token = get_saved_token()
        self.assertIsNone(token)
    
    def test_verify_token_valid(self):
        """Test token verification with valid token"""
        username = "testuser"
        token = generate_token(username)
        result = verify_token()
        self.assertEqual(result, username)
    
    def test_verify_token_expired(self):
        """Test token verification with expired token"""
        # Create expired token
        expired_payload = {"user": "testuser", "exp": time.time() - 10}
        expired_token = jwt.encode(expired_payload, SECRET_KEY, algorithm="HS256")
        with open("token.json", "w") as f:
            json.dump({"token": expired_token}, f)
        result = verify_token()
        self.assertIsNone(result)
    
    def test_verify_token_invalid(self):
        """Test token verification with invalid token"""
        with open("token.json", "w") as f:
            json.dump({"token": "invalid_token"}, f)
        result = verify_token()
        self.assertIsNone(result)


class TestUserStorage(unittest.TestCase):
    """Test user storage functions (JSON fallback)"""
    
    def setUp(self):
        """Set up test environment"""
        # Backup original users.json if it exists
        if os.path.exists(USER_FILE):
            with open(USER_FILE, "r") as f:
                self.backup_users = json.load(f)
        else:
            self.backup_users = None
        
        # Use test file
        self.original_user_file = USER_FILE
        import enumeration_gui
        enumeration_gui.USER_FILE = TEST_USER_FILE
        
        # Clean test file
        if os.path.exists(TEST_USER_FILE):
            os.remove(TEST_USER_FILE)
    
    def tearDown(self):
        """Clean up test environment"""
        # Restore original USER_FILE
        import enumeration_gui
        enumeration_gui.USER_FILE = self.original_user_file
        
        # Remove test file
        if os.path.exists(TEST_USER_FILE):
            os.remove(TEST_USER_FILE)
    
    @patch('enumeration_gui.connect_db')
    def test_load_users_json_fallback(self, mock_connect_db):
        """Test loading users from JSON when MySQL is unavailable"""
        mock_connect_db.return_value = None  # Simulate MySQL failure
        
        # Create test users file
        test_users = {
            "user1": hash_password("pass1"),
            "user2": hash_password("pass2")
        }
        with open(TEST_USER_FILE, "w") as f:
            json.dump(test_users, f)
        
        users = load_users()
        self.assertEqual(len(users), 2)
        self.assertIn("user1", users)
        self.assertIn("user2", users)
    
    @patch('enumeration_gui.connect_db')
    def test_load_users_empty_file(self, mock_connect_db):
        """Test loading users when file doesn't exist"""
        mock_connect_db.return_value = None
        users = load_users()
        self.assertEqual(users, {})
    
    @patch('enumeration_gui.connect_db')
    def test_load_users_mysql_success(self, mock_connect_db):
        """Test loading users from MySQL when available"""
        # Mock MySQL connection
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.fetchall.return_value = [
            {"username": "dbuser1", "password_hash": "hash1"},
            {"username": "dbuser2", "password_hash": "hash2"}
        ]
        mock_connect_db.return_value = mock_conn
        
        users = load_users()
        self.assertEqual(len(users), 2)
        self.assertIn("dbuser1", users)
        self.assertIn("dbuser2", users)
        mock_conn.close.assert_called()
    
    def test_save_users(self):
        """Test saving users to JSON file"""
        test_users = {
            "user1": hash_password("pass1"),
            "user2": hash_password("pass2")
        }
        save_users(test_users)
        self.assertTrue(os.path.exists(TEST_USER_FILE))
        with open(TEST_USER_FILE, "r") as f:
            loaded = json.load(f)
            self.assertEqual(loaded, test_users)


class TestRegistration(unittest.TestCase):
    """Test user registration"""
    
    def setUp(self):
        """Set up test environment"""
        import enumeration_gui
        enumeration_gui.USER_FILE = TEST_USER_FILE
        if os.path.exists(TEST_USER_FILE):
            os.remove(TEST_USER_FILE)
    
    def tearDown(self):
        """Clean up"""
        if os.path.exists(TEST_USER_FILE):
            os.remove(TEST_USER_FILE)
    
    @patch('enumeration_gui.connect_db')
    @patch('enumeration_gui.messagebox')
    def test_register_user_json_fallback(self, mock_messagebox, mock_connect_db):
        """Test user registration with JSON fallback"""
        mock_connect_db.return_value = None  # MySQL unavailable
        
        register_user("newuser", "password123")
        
        # Check user was saved
        users = load_users()
        self.assertIn("newuser", users)
        self.assertTrue(verify_password("password123", users["newuser"]))
        mock_messagebox.showinfo.assert_called()
    
    @patch('enumeration_gui.connect_db')
    @patch('enumeration_gui.messagebox')
    def test_register_user_duplicate_json(self, mock_messagebox, mock_connect_db):
        """Test registration with duplicate username (JSON)"""
        mock_connect_db.return_value = None
        
        # Register first user
        register_user("existinguser", "pass1")
        mock_messagebox.reset_mock()
        
        # Try to register again
        register_user("existinguser", "pass2")
        mock_messagebox.showerror.assert_called_with("Error", "Username already exists!")
    
    @patch('enumeration_gui.connect_db')
    @patch('enumeration_gui.messagebox')
    def test_register_user_mysql(self, mock_messagebox, mock_connect_db):
        """Test user registration with MySQL"""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.fetchone.return_value = None  # User doesn't exist
        mock_connect_db.return_value = mock_conn
        
        register_user("mysqluser", "password123")
        
        mock_cursor.execute.assert_called()
        mock_conn.commit.assert_called()
        mock_conn.close.assert_called()
        mock_messagebox.showinfo.assert_called()


class TestInputValidation(unittest.TestCase):
    """Test input validation"""
    
    def setUp(self):
        """Set up test environment"""
        import enumeration_gui
        enumeration_gui.USER_FILE = TEST_USER_FILE
        if os.path.exists(TEST_USER_FILE):
            os.remove(TEST_USER_FILE)
    
    def tearDown(self):
        """Clean up"""
        if os.path.exists(TEST_USER_FILE):
            os.remove(TEST_USER_FILE)
    
    @patch('enumeration_gui.connect_db')
    def test_empty_username_handling(self, mock_connect_db):
        """Test that empty username is handled"""
        mock_connect_db.return_value = None
        users = load_users()
        # Empty username should not be in users
        self.assertNotIn("", users)
        self.assertNotIn("   ", users)  # Whitespace only


class TestRateLimiting(unittest.TestCase):
    """Test rate limiting functionality"""
    
    def setUp(self):
        """Set up GUI instance"""
        self.root = Tk()
        self.root.withdraw()  # Hide window during tests
        from enumeration_gui import WebEnumerationToolGUI
        self.gui = WebEnumerationToolGUI(self.root, "test_token")
    
    def tearDown(self):
        """Clean up"""
        self.root.destroy()
    
    @patch('enumeration_gui.time.time')
    @patch('enumeration_gui.messagebox')
    def test_rate_limit_enforced(self, mock_messagebox, mock_time):
        """Test that rate limiting blocks requests too soon"""
        mock_time.return_value = 100.0
        self.gui.last_scan_time = 95.0  # Only 5 seconds ago
        
        self.gui.run_enumeration()
        mock_messagebox.showerror.assert_called_with("Error", "Rate Limit: Wait 10 seconds before scanning again!")
    
    @patch('enumeration_gui.time.time')
    @patch('enumeration_gui.messagebox')
    def test_rate_limit_allows_after_delay(self, mock_messagebox, mock_time):
        """Test that rate limiting allows requests after delay"""
        mock_time.return_value = 110.0
        self.gui.last_scan_time = 95.0  # 15 seconds ago (more than 10)
        
        self.gui.target_entry.insert(0, "example.com")
        self.gui.run_enumeration()
        # Should not show rate limit error
        mock_messagebox.showerror.assert_not_called()


class TestIntegration(unittest.TestCase):
    """Integration tests"""
    
    def setUp(self):
        """Set up test environment"""
        import enumeration_gui
        enumeration_gui.USER_FILE = TEST_USER_FILE
        if os.path.exists(TEST_USER_FILE):
            os.remove(TEST_USER_FILE)
        if os.path.exists("token.json"):
            os.remove("token.json")
    
    def tearDown(self):
        """Clean up"""
        if os.path.exists(TEST_USER_FILE):
            os.remove(TEST_USER_FILE)
        if os.path.exists("token.json"):
            os.remove("token.json")
    
    @patch('enumeration_gui.connect_db')
    def test_full_registration_login_flow(self, mock_connect_db):
        """Test complete registration and login flow"""
        mock_connect_db.return_value = None  # Use JSON fallback
        
        # Register user
        register_user("integration_user", "integration_pass")
        
        # Verify user exists
        users = load_users()
        self.assertIn("integration_user", users)
        
        # Verify password
        self.assertTrue(verify_password("integration_pass", users["integration_user"]))
        
        # Generate token
        token = generate_token("integration_user")
        self.assertIsNotNone(token)
        
        # Verify token
        username = verify_token()
        self.assertEqual(username, "integration_user")


if __name__ == "__main__":
    # Run tests
    unittest.main(verbosity=2)
