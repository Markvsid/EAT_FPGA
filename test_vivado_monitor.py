"""Exercise the Vivado watchdog without launching a process or allocating RAM."""

from pathlib import Path
import subprocess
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


if __name__ == "__main__":
    unittest.main()
