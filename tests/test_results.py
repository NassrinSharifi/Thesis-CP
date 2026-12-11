"""Verify that transient file sharing preserves complete benchmark summaries."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.results import write_json


class ResultWrites(TestCase):
    """Exercise JSON publication while a Windows reader holds the old file."""

    def test_write_retries_windows_sharing_error(self) -> None:
        """Leave the previous summary readable until replacement succeeds."""
        with TemporaryDirectory() as folder:
            path = Path(folder) / "summary.json"
            write_json(path, {"state": "old"})
            replace = Path.replace
            blocked = PermissionError(13, "Access is denied")
            blocked.winerror = 5
            attempts = 0

            def replace_after_release(pending: Path, target: Path) -> Path:
                nonlocal attempts
                attempts += 1
                if attempts == 1:
                    self.assertEqual(json.loads(target.read_text()), {"state": "old"})
                    raise blocked
                return replace(pending, target)

            with patch.object(Path, "replace", replace_after_release):
                write_json(path, {"state": "new"})

            self.assertEqual(attempts, 2)
            self.assertEqual(json.loads(path.read_text()), {"state": "new"})
            self.assertFalse(path.with_suffix(".json.tmp").exists())
