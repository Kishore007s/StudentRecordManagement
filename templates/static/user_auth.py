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
