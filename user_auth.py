# user_auth.py
class UserAuth:
    def __init__(self):
        # Hardcoded credentials for demo (username: password)
        self.users = {
            'admin': 'admin123',
            'teacher': 'teach123'
        }

    def login(self, username, password):
        return self.users.get(username) == password

    def register(self, username, password):
        """Register a new user. Returns True if created, False if user exists."""
        if not username or not password:
            return False
        if username in self.users:
            return False
        self.users[username] = password
        return True
