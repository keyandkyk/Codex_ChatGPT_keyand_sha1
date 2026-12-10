"""Release diagnostics must work outside the source working directory."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from runtime_check import inspect_assets
from version import APP_VERSION


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class PackagingTests(unittest.TestCase):
    def test_source_smoke_writes_report_and_uses_real_qt_decoder(self):
        with tempfile.TemporaryDirectory() as temporary:
            report_path = Path(temporary) / "reports" / "smoke result.json"
            environment = dict(os.environ, QT_QPA_PLATFORM="offscreen")
            completed = subprocess.run(
                [sys.executable, str(PROJECT_ROOT / "main.py"),
                 "--smoke-test", str(report_path)],
                cwd=temporary, env=environment, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=15,
            )
            self.assertTrue(report_path.is_file(), completed.stderr)
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(completed.returncode, 0, report)
            self.assertTrue(report["success"], report["errors"])
            self.assertEqual(report["app_version"], APP_VERSION)
            self.assertFalse(report["frozen"])
            self.assertEqual(report["errors"], [])
            for name in ("bundled_assets", "event_loop", "start_hold", "drop_render",
                         "pause_resume", "credits_render", "restart", "shutdown",
                         "audio_decode"):
                self.assertIs(report["checks"][name], True, name)
            self.assertEqual(len(report["assets"]), 10)
            self.assertTrue(report["audio"]["decoding_verified"])
            self.assertEqual(len(report["audio"]["decoded_files"]), 8)
            self.assertTrue(all(size > 0 for size in report["audio"]["decoded_files"].values()))
            self.assertFalse(report["audio"]["audible_playback_verified"])
            if not report["audio"]["device_available"]:
                self.assertEqual(report["audio"]["status"], "unverified-no-output-device")
                self.assertFalse(report["audio"]["backend_playback_verified"])
            else:
                self.assertTrue(report["audio"]["backend_playback_verified"])
                self.assertGreater(report["audio"]["bgm_position_ms"], 0)
                self.assertEqual(len(report["audio"]["effects_ready"]), 7)

    def test_bundle_inspection_rejects_missing_truncated_and_wrong_license_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary)
            audio = bundle / "assets" / "audio"
            shutil.copytree(PROJECT_ROOT / "assets" / "audio", audio)
            shutil.copy2(PROJECT_ROOT / "LICENSE", bundle / "LICENSE")
            (audio / "hold.wav").unlink()
            hard_drop = audio / "hard_drop.wav"
            hard_drop.write_bytes(hard_drop.read_bytes()[:50])
            (bundle / "LICENSE").write_text("License file is incomplete.", encoding="utf-8")
            assets, errors = inspect_assets(bundle, audio)
            self.assertFalse(assets["hold.wav"]["valid"])
            self.assertFalse(assets["hard_drop.wav"]["valid"])
            self.assertFalse(assets["LICENSE"]["valid"])
            self.assertTrue(assets["bgm.wav"]["valid"])
            self.assertTrue(assets["CREDITS.txt"]["valid"])
            self.assertEqual(len(errors), 3, errors)


if __name__ == "__main__":
    unittest.main()
