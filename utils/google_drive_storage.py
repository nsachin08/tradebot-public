"""
Google Drive Storage Helper for TradeBot.
Persists JSON files (portfolio, trade history) to Google Drive
so data survives redeployments.

Files are stored in a private folder — only accessible via the
service account credentials. No one else can read or modify them.

Setup (free, ~5 minutes):
1. Go to https://console.cloud.google.com/ and create a project (free)
2. Search "Google Drive API" in the top bar → click Enable
3. Go to IAM & Admin → Service Accounts → Create Service Account
   - Give it any name (e.g. "tradebot")
   - Skip optional steps → Done
4. Click the service account → Keys tab → Add Key → JSON → Download
5. Go to your Google Drive folder:
   https://drive.google.com/drive/folders/19mYT7nKq3Zjep7CCamAioOEn537LFvBL
6. Click Share → paste the service account email
   (e.g. tradebot@yourproject.iam.gserviceaccount.com) → Editor access
7. IMPORTANT: Change folder access to "Restricted" (not "Anyone with link")
   so only you and the service account can access the files
8. Set the env var GOOGLE_DRIVE_CREDENTIALS to the entire JSON key file contents

Privacy:
- The folder is "Restricted" — only you and the service account can access it
- Files created by the service account inherit the folder's permissions
- No one else can read, list, or modify your portfolio data
"""

import json
import os
from typing import Optional

from utils.queueLogger import logger

# Google Drive folder ID (set via GOOGLE_DRIVE_FOLDER_ID env var)
DRIVE_FOLDER_ID = os.environ.get("GOOGLE_DRIVE_FOLDER_ID", "")

# Lazy-loaded globals
_drive_service = None
_enabled = None


def _is_enabled() -> bool:
    """Check if Google Drive storage is configured."""
    global _enabled
    if _enabled is not None:
        return _enabled
    creds = os.environ.get("GOOGLE_DRIVE_CREDENTIALS")
    _enabled = bool(creds and DRIVE_FOLDER_ID)
    if not _enabled:
        logger.info(
            "Google Drive storage disabled — "
            "set GOOGLE_DRIVE_CREDENTIALS and GOOGLE_DRIVE_FOLDER_ID to enable."
        )
    return _enabled


def _get_service():
    """Build and cache the Google Drive API service."""
    global _drive_service
    if _drive_service is not None:
        return _drive_service

    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    creds_json = os.environ.get("GOOGLE_DRIVE_CREDENTIALS", "")

    try:
        creds_info = json.loads(creds_json)
        credentials = service_account.Credentials.from_service_account_info(
            creds_info,
            scopes=["https://www.googleapis.com/auth/drive.file"],
        )
        _drive_service = build("drive", "v3", credentials=credentials)
        logger.info("Google Drive service initialized successfully.")
        return _drive_service
    except Exception as e:
        logger.error(f"Failed to initialize Google Drive service: {e}")
        return None


def _find_file(service, filename: str) -> Optional[str]:
    """Find a file by name in the configured Drive folder. Returns file ID or None."""
    try:
        query = (
            f"name = '{filename}' and '{DRIVE_FOLDER_ID}' in parents and trashed = false"
        )
        results = (
            service.files()
            .list(q=query, spaces="drive", fields="files(id, name)")
            .execute()
        )
        files = results.get("files", [])
        if files:
            return files[0]["id"]
    except Exception as e:
        logger.error(f"Google Drive find file error ({filename}): {e}")
    return None


def upload_json(filename: str, data: dict) -> bool:
    """
    Upload/update a JSON file to Google Drive.
    Creates the file if it doesn't exist, updates it otherwise.
    Returns True on success.
    """
    if not _is_enabled():
        return False

    service = _get_service()
    if not service:
        return False

    try:
        from googleapiclient.http import MediaInMemoryUpload

        content = json.dumps(data, indent=2).encode("utf-8")
        media = MediaInMemoryUpload(content, mimetype="application/json")

        file_id = _find_file(service, filename)

        if file_id:
            # Update existing file
            service.files().update(
                fileId=file_id, media_body=media
            ).execute()
            logger.debug(f"Google Drive: Updated {filename}")
        else:
            # Create new file
            file_metadata = {
                "name": filename,
                "parents": [DRIVE_FOLDER_ID],
                "mimeType": "application/json",
            }
            service.files().create(
                body=file_metadata, media_body=media, fields="id"
            ).execute()
            logger.info(f"Google Drive: Created {filename}")

        return True

    except Exception as e:
        logger.error(f"Google Drive upload error ({filename}): {e}")
        return False


def download_json(filename: str) -> Optional[dict]:
    """
    Download a JSON file from Google Drive.
    Returns the parsed dict or None if not found/error.
    """
    if not _is_enabled():
        return None

    service = _get_service()
    if not service:
        return None

    try:
        file_id = _find_file(service, filename)
        if not file_id:
            logger.info(f"Google Drive: {filename} not found, starting fresh.")
            return None

        from io import BytesIO

        from googleapiclient.http import MediaIoBaseDownload

        request = service.files().get_media(fileId=file_id)
        buffer = BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)

        done = False
        while not done:
            _, done = downloader.next_chunk()

        buffer.seek(0)
        data = json.loads(buffer.read().decode("utf-8"))
        logger.info(f"Google Drive: Downloaded {filename}")
        return data

    except Exception as e:
        logger.error(f"Google Drive download error ({filename}): {e}")
        return None
