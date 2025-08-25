# app/services/google_auth.py
import os
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

# --- Configuration ---
# Updated the SCOPES list to include "openid"
SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/spreadsheets.readonly",
]
REDIRECT_URI = os.getenv("REDIRECT_URI")

def get_google_auth_flow():
    """Creates and configures the Google OAuth2 flow."""
    return Flow.from_client_config(
        client_config={
            "web": {
                "client_id": os.getenv("GOOGLE_CLIENT_ID"),
                "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [REDIRECT_URI],
            }
        },
        scopes=SCOPES,
        redirect_uri=REDIRECT_URI
    )

def get_google_service(credentials: Credentials, service_name: str, version: str):
    """Builds a Google API service object from credentials."""
    return build(service_name, version, credentials=credentials)

def credentials_from_refresh_token(refresh_token: str) -> Credentials:
    """
    Creates Google API credentials from a refresh token.
    The library handles automatic refreshing of the access token.
    """
    return Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.getenv("GOOGLE_CLIENT_ID"),
        client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
        scopes=SCOPES
    )
