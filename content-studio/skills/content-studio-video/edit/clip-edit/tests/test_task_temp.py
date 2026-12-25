"""Regression tests for temporary media and cross-volume delivery."""

import errno
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "shared"))
import task_temp


class TaskTempTests(unittest.TestCase):
    def test_failed_work_cannot_delete_or_stage_inside_draft(self):
        with tempfile.TemporaryDirectory() as parent, patch.dict(os.environ, {"TEMP": parent}):
            draft = Path(parent) / "draft"
            draft.mkdir()
            source = draft / "original"
            source.write_bytes(b"original")
            with self.assertRaises(RuntimeError):
                with task_temp.scratch("join", parent=draft) as folder:
                    run = Path(folder)
                    self.assertFalse(run.is_relative_to(draft))
                    (run / "render").write_bytes(b"incomplete")
                    raise RuntimeError("failed")
            self.assertFalse(run.exists())
            self.assertEqual(source.read_bytes(), b"original")

    def test_cross_device_failure_preserves_existing_output(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, target = root / "source", root / "delivery"
            source.write_bytes(b"new")
            target.write_bytes(b"old")
            with patch("os.replace", side_effect=OSError(errno.EXDEV, "different volume")), \
                    patch("shutil.copy2", side_effect=OSError("full disk")), self.assertRaises(OSError):
                task_temp.promote(source, target)
            self.assertEqual(target.read_bytes(), b"old")
            self.assertEqual(set(root.iterdir()), {source, target})
