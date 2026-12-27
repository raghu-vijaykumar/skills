"""Windows workers must suppress consoles at the actual tool launch."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class BackgroundProcesses(unittest.TestCase):
    def test_probe_launches_hide_windows_and_keep_captured_output(self):
        workflow = runpy.run_path(str(SCRIPTS / "preflight.py"))
        response = json.dumps({"streams": [{"color_transfer": "arib-std-b67"}]})
        # Exercise the Windows branch on every platform, without opening a console.
        with patch.object(subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True), \
                patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
                    [], 0, response, "")) as launch:
            self.assertEqual(workflow["run_quiet"](["ffmpeg", "-version"]).stdout, response)
            self.assertTrue(workflow["HDR_POLICY"]["inspect"](Path(__file__))["hdr"])
            self.assertEqual(launch.call_count, 2)
            for call in launch.call_args_list:
                self.assertEqual(call.kwargs["creationflags"], 0x08000000)
                self.assertTrue(call.kwargs["capture_output"])

    @unittest.skipUnless(sys.platform == "win32", "Windows console visibility")
    def test_worker_has_no_visible_console(self):
        workflow = runpy.run_path(str(SCRIPTS / "preflight.py"))
        result = workflow["run_quiet"]([
            sys.executable, "-B", "-c",
            "import ctypes as c; k=c.windll.kernel32; k.GetConsoleWindow.restype=c.c_void_p; "
            "print(c.windll.user32.IsWindowVisible(c.c_void_p(k.GetConsoleWindow())))",
        ])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "0")
