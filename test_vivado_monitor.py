"""Exercise the Vivado watchdog without launching a process or allocating RAM."""

from pathlib import Path
import subprocess
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import route_vivado_block as monitor


class MemoryGuardTests(unittest.TestCase):
    def run_guard(self, readings, ticks):
        record = {"timeout_minutes": 1}
        process = Mock(pid=123)
        process.poll.return_value = None
        process.wait.side_effect = subprocess.TimeoutExpired("test", 1)
        samples = [{"available_mib": value} for value in readings]
        with (
            TemporaryDirectory() as directory,
            patch.object(monitor, "sample_memory", side_effect=samples),
            patch.object(monitor.subprocess, "Popen", return_value=process) as launch,
            patch.object(monitor, "stop_tree") as stop,
            patch.object(monitor.time, "monotonic", side_effect=ticks),
        ):
            result = monitor.run_monitored(["test"], Path(directory), record, lambda: True)
        return record, result, launch, stop, process

    def test_first_below_limit_sample_stops_only_launched_tree(self):
        record, result, launch, stop, process = self.run_guard([6144, 6143], [0, 0])
        self.assertEqual((record["status"], result), ("stopped_for_low_memory", 1))
        self.assertEqual(record["memory_sample_interval_seconds"], 1)
        launch.assert_called_once()
        process.wait.assert_called_once_with(timeout=1)
        stop.assert_called_once_with(process)

    def test_low_initial_memory_prevents_launch(self):
        record, result, launch, stop, _ = self.run_guard([6143], [0])
        self.assertEqual((record["status"], result), ("insufficient_memory_to_start", 1))
        launch.assert_not_called()
        stop.assert_not_called()

    def test_timeout_stays_active_at_memory_limit(self):
        record, result, _, stop, process = self.run_guard([6144, 6144], [0, 0, 60])
        self.assertEqual((record["status"], result), ("timed_out", 124))
        stop.assert_called_once_with(process)


class MonitorPortabilityTests(unittest.TestCase):
    def test_linux_available_memory_includes_reclaimable_memory(self):
        with patch.object(monitor.sys, "platform", "linux"), patch.object(
            Path, "read_text", return_value="MemTotal: 16777216 kB\nMemFree: 1024 kB\nMemAvailable: 8388608 kB\n"
        ):
            self.assertEqual(monitor.sample_memory(), {
                "available_mib": 8192, "total_mib": 16384, "physical_load_percent": 50})

    def test_success_preserves_source_verification_and_platform_launch(self):
        for windows in (False, True):
            with self.subTest(windows=windows), TemporaryDirectory() as directory:
                process = Mock(pid=123)
                process.wait.return_value = 0
                process.poll.return_value = 0
                record = {"timeout_minutes": 1}
                output = Path(directory)
                with (patch.object(monitor, "sample_memory", return_value={"available_mib": 8192}),
                      patch.object(monitor.os, "name", "nt" if windows else "posix"),
                      patch.object(monitor.subprocess, "CREATE_NEW_PROCESS_GROUP", 512, create=True),
                      patch.object(monitor.subprocess, "Popen", return_value=process) as launch):
                    result = monitor.run_monitored(["test"], output, record, lambda: True)
                self.assertEqual(result, 0)
                self.assertTrue(record["sources_unchanged"])
                self.assertEqual(record["status"], "command_completed_review_reports")
                settings = launch.call_args.kwargs
                if windows:
                    self.assertEqual(settings["creationflags"], 512)
                    self.assertNotIn("start_new_session", settings)
                else:
                    self.assertTrue(settings["start_new_session"])
                    self.assertNotIn("creationflags", settings)

    def test_launch_failure_still_saves_provenance(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            record = {"timeout_minutes": 1}
            with (patch.object(monitor, "sample_memory", return_value={"available_mib": 8192}),
                  patch.object(monitor.subprocess, "Popen", side_effect=OSError("missing launcher"))):
                self.assertEqual(monitor.run_monitored(["missing"], output, record, lambda: True), 1)
            saved = json.loads((output / "provenance.json").read_text())
            self.assertEqual(saved["status"], "execution_error")
            self.assertIn("missing launcher", saved["error"])

    def test_source_drift_invalidates_successful_command(self):
        with TemporaryDirectory() as directory:
            record = {"timeout_minutes": 1}
            process = Mock(pid=123)
            process.wait.return_value = process.poll.return_value = 0
            with (patch.object(monitor, "sample_memory", return_value={"available_mib": 8192}),
                  patch.object(monitor.subprocess, "Popen", return_value=process)):
                self.assertEqual(monitor.run_monitored(["test"], Path(directory), record, lambda: False), 1)
            self.assertEqual(record["status"], "invalid_sources_changed")


if __name__ == "__main__":
    unittest.main()
