import pathlib
import tempfile
import unittest

from ui import controllers


class FolderChangeMonitorTests(unittest.TestCase):

    def test_tick_does_not_call_on_changed_before_a_folder_is_set(self):
        changes = []
        monitor = controllers.FolderChangeMonitor(on_changed=lambda: changes.append("changed"))

        monitor.tick()

        self.assertEqual(changes, [])

    def test_tick_calls_on_changed_for_a_file_that_is_there(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            task_folder = folder / "runs" / "7fc1406c-7312-4c5d-bab1-304065a20d7a"
            task_folder.mkdir(parents=True)
            log_path = task_folder / "worker.log"
            log_path.write_text("2026-12-05 16:38:53,471 INFO took the task\n")
            changes = []
            monitor = controllers.FolderChangeMonitor(on_changed=lambda: changes.append("changed"))
            monitor.set_folder(folder)

            monitor.tick()

        self.assertEqual(changes, ["changed"])

    def test_tick_does_not_call_on_changed_for_an_empty_folder(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            changes = []
            monitor = controllers.FolderChangeMonitor(on_changed=lambda: changes.append("changed"))
            monitor.set_folder(folder)

            monitor.tick()

        self.assertEqual(changes, [])

    def test_tick_does_not_call_on_changed_for_a_folder_that_is_not_there(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder) / "logs" / "20261207-141500"
            changes = []
            monitor = controllers.FolderChangeMonitor(on_changed=lambda: changes.append("changed"))
            monitor.set_folder(folder)

            monitor.tick()

        self.assertEqual(changes, [])

    def test_tick_does_not_call_on_changed_again_while_the_folder_stays_as_it_is(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            task_folder = folder / "runs" / "7fc1406c-7312-4c5d-bab1-304065a20d7a"
            task_folder.mkdir(parents=True)
            log_path = task_folder / "worker.log"
            log_path.write_text("2026-12-05 16:38:53,471 INFO took the task\n")
            changes = []
            monitor = controllers.FolderChangeMonitor(on_changed=lambda: changes.append("changed"))
            monitor.set_folder(folder)

            monitor.tick()
            monitor.tick()

        self.assertEqual(changes, ["changed"])

    def test_tick_calls_on_changed_when_a_file_was_written_to(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            task_folder = folder / "runs" / "7fc1406c-7312-4c5d-bab1-304065a20d7a"
            task_folder.mkdir(parents=True)
            log_path = task_folder / "worker.log"
            log_path.write_text("2026-12-05 16:38:53,471 INFO took the task\n")
            changes = []
            monitor = controllers.FolderChangeMonitor(on_changed=lambda: changes.append("changed"))
            monitor.set_folder(folder)

            monitor.tick()
            log_path.write_text(
                "2026-12-05 16:38:53,471 INFO took the task\n"
                "2026-12-05 16:39:10,002 INFO finished the task\n"
            )
            monitor.tick()

        self.assertEqual(changes, ["changed", "changed"])

    def test_tick_calls_on_changed_when_a_file_was_added(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            task_folder = folder / "runs" / "7fc1406c-7312-4c5d-bab1-304065a20d7a"
            task_folder.mkdir(parents=True)
            log_path = task_folder / "worker.log"
            log_path.write_text("2026-12-05 16:38:53,471 INFO took the task\n")
            changes = []
            monitor = controllers.FolderChangeMonitor(on_changed=lambda: changes.append("changed"))
            monitor.set_folder(folder)

            monitor.tick()
            added_log_path = task_folder / "validator.log"
            added_log_path.write_text("2026-12-05 16:40:00,000 INFO took the task\n")
            monitor.tick()

        self.assertEqual(changes, ["changed", "changed"])

    def test_tick_calls_on_changed_when_a_file_was_removed(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            task_folder = folder / "runs" / "7fc1406c-7312-4c5d-bab1-304065a20d7a"
            task_folder.mkdir(parents=True)
            log_path = task_folder / "worker.log"
            log_path.write_text("2026-12-05 16:38:53,471 INFO took the task\n")
            changes = []
            monitor = controllers.FolderChangeMonitor(on_changed=lambda: changes.append("changed"))
            monitor.set_folder(folder)

            monitor.tick()
            log_path.unlink()
            monitor.tick()

        self.assertEqual(changes, ["changed", "changed"])


if __name__ == "__main__":
    unittest.main()
