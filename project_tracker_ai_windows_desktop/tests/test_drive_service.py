import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.services import drive_service


class DriveServiceTests(unittest.TestCase):
    def test_uses_existing_access_token_when_refresh_token_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            creds_path = Path(tmpdir) / "mycreds.json"
            creds_path.write_text(
                json.dumps(
                    {
                        "client_id": "client-id",
                        "client_secret": "client-secret",
                        "refresh_token": None,
                        "access_token": "existing-token",
                        "token_expiry": "2099-01-01T00:00:00Z",
                    }
                ),
                encoding="utf-8",
            )

            with patch.object(drive_service, "CREDS_FILE", str(creds_path)):
                with patch.object(drive_service.requests, "post", side_effect=AssertionError("refresh should not be attempted")):
                    with patch.object(drive_service.requests, "get") as mock_get:
                        mock_get.return_value.status_code = 200
                        mock_get.return_value.json.return_value = {"user": {"emailAddress": "test@example.com"}}

                        manager = drive_service.DriveManager()

                        self.assertEqual(manager.access_token, "existing-token")
                        self.assertEqual(manager.account_email, "test@example.com")


if __name__ == "__main__":
    unittest.main()
