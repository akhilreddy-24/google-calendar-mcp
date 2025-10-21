import requests
from datetime import datetime, timedelta
from typing import Dict, Any
from config.settings import Settings

class GoogleAuth:
    """Handle Google OAuth authentication and token management"""
    
    def __init__(self):
        self.client_id = Settings.GOOGLE_CLIENT_ID
        self.client_secret = Settings.GOOGLE_CLIENT_SECRET
        self.refresh_token = Settings.GOOGLE_REFRESH_TOKEN
        self.access_token = None
        self.token_expiry = None
        
    def _refresh_access_token(self):
        """Refresh the access token using refresh token"""
        token_url = "https://oauth2.googleapis.com/token"
        data = {
            'client_id': self.client_id,
            'client_secret': self.client_secret,
            'refresh_token': self.refresh_token,
            'grant_type': 'refresh_token'
        }
        
        response = requests.post(token_url, data=data)
        
        if response.status_code == 200:
            token_data = response.json()
            self.access_token = token_data['access_token']
            expires_in = token_data.get('expires_in', 3600)
            self.token_expiry = datetime.now() + timedelta(seconds=expires_in)
            return True
        else:
            raise Exception(f"Failed to refresh token: {response.status_code} - {response.text}")
    
    def get_access_token(self) -> str:
        """Get valid access token, refreshing if necessary"""
        if not self.access_token or (self.token_expiry and datetime.now() >= self.token_expiry):
            self._refresh_access_token()
        return self.access_token
    
    def make_api_request(self, method: str, endpoint: str, data: Dict = None) -> Dict[str, Any]:
        """Make authenticated request to Google Calendar API"""
        base_url = "https://www.googleapis.com/calendar/v3"
        url = f"{base_url}{endpoint}"
        
        headers = {
            'Authorization': f'Bearer {self.get_access_token()}',
            'Content-Type': 'application/json'
        }
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers)
            elif method == 'POST':
                response = requests.post(url, headers=headers, json=data)
            elif method == 'PUT':
                response = requests.put(url, headers=headers, json=data)
            elif method == 'PATCH':
                response = requests.patch(url, headers=headers, json=data)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            
            if response.status_code in [200, 201, 204]:
                return response.json() if response.content else {"success": True, "status": "deleted"}
            else:
                raise Exception(f"API Error: {response.status_code} - {response.text}")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Request failed: {str(e)}")