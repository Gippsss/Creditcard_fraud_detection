"""
A simple script to test whether Flask routes are accessible.
"""
import requests

def test_flask_app():
    try:
        response = requests.get('http://localhost:5000/')
        print(f"Status Code: {response.status_code}")
        print(f"Content: {response.text[:100]}...")  # Show just first 100 chars
        return True
    except Exception as e:
        print(f"Error accessing Flask app: {e}")
        return False

if __name__ == "__main__":
    print("Testing Flask application...")
    success = test_flask_app()
    print(f"Test {'successful' if success else 'failed'}")