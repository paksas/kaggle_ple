import pathlib
import sys
import tempfile
import time
import unittest

from eval.ui import controllers


class LoggedProcessTests(unittest.TestCase):

    def test_logs_its_description_each_line_it_prints_and_that_it_ended(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            log_path = folder / "runs" / "harness" / "harness.log"
            process = controllers.LoggedProcess(
                description="the harness, serving roof-deck-design",
                command=[sys.executable, "-c", "print('listening')\nprint('served')"],
                working_folder=folder,
                own_environment={},
                log_path=log_path,
            )

            for _ in range(1000):
                process.log_new_output()
                if process.ended:
                    break
                time.sleep(0.01)

            log_text = log_path.read_text()
        # A record is the day, the time, then the level and the message.
        messages = []
        for record in log_text.splitlines():
            day, at, message = record.split(" ", 2)
            messages.append(message)
        self.assertEqual(
            messages,
            [
                "INFO the harness, serving roof-deck-design",
                "INFO listening",
                "INFO served",
                "INFO ended",
            ],
        )

    def test_logs_a_last_line_that_was_not_ended(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            log_path = folder / "runs" / "harness" / "harness.log"
            process = controllers.LoggedProcess(
                description="the harness",
                command=[sys.executable, "-c", "print('cut off', end='')"],
                working_folder=folder,
                own_environment={},
                log_path=log_path,
            )

            for _ in range(1000):
                process.log_new_output()
                if process.ended:
                    break
                time.sleep(0.01)

            log_text = log_path.read_text()
        self.assertIn("INFO cut off\n", log_text)
        self.assertTrue(log_text.endswith("INFO ended\n"))

    def test_logs_what_the_process_writes_as_errors_too(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            log_path = folder / "runs" / "harness" / "harness.log"
            process = controllers.LoggedProcess(
                description="the harness",
                command=[
                    sys.executable, "-c", "import sys\nprint('to the errors', file=sys.stderr)",
                ],
                working_folder=folder,
                own_environment={},
                log_path=log_path,
            )

            for _ in range(1000):
                process.log_new_output()
                if process.ended:
                    break
                time.sleep(0.01)

            log_text = log_path.read_text()
        self.assertIn("INFO to the errors\n", log_text)

    def test_logs_the_exit_code_of_a_process_that_failed_as_an_error(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            log_path = folder / "runs" / "harness" / "harness.log"
            process = controllers.LoggedProcess(
                description="the harness",
                command=[sys.executable, "-c", "import sys\nsys.exit(3)"],
                working_folder=folder,
                own_environment={},
                log_path=log_path,
            )

            for _ in range(1000):
                process.log_new_output()
                if process.ended:
                    break
                time.sleep(0.01)

            log_text = log_path.read_text()
        self.assertTrue(log_text.endswith("ERROR ended with exit code 3\n"))

    def test_runs_the_process_in_its_working_folder_with_its_own_environment(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            # The folder as a process names it: on a Mac the temporary folder is behind a link.
            folder_as_given = pathlib.Path(temp_folder)
            folder = folder_as_given.resolve()
            working_folder = folder / "work"
            working_folder.mkdir()
            log_path = folder / "runs" / "harness" / "harness.log"
            process = controllers.LoggedProcess(
                description="the harness",
                command=[
                    sys.executable,
                    "-c",
                    "import os\nprint(os.getcwd())\nprint(os.environ['PORT'])",
                ],
                working_folder=working_folder,
                own_environment={"PORT": "8765"},
                log_path=log_path,
            )

            for _ in range(1000):
                process.log_new_output()
                if process.ended:
                    break
                time.sleep(0.01)

            log_text = log_path.read_text()
        self.assertIn(f"INFO {working_folder}\n", log_text)
        self.assertIn("INFO 8765\n", log_text)

    def test_interrupt_ends_a_process_that_is_running(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            log_path = folder / "runs" / "harness" / "harness.log"
            process = controllers.LoggedProcess(
                description="the harness",
                command=[
                    sys.executable,
                    "-c",
                    "import time\n"
                    "try:\n"
                    "    print('serving')\n"
                    "    time.sleep(60)\n"
                    "except KeyboardInterrupt:\n"
                    "    print('interrupted')\n",
                ],
                working_folder=folder,
                own_environment={},
                log_path=log_path,
            )
            for _ in range(1000):
                process.log_new_output()
                log_text = log_path.read_text()
                if "INFO serving\n" in log_text:
                    break
                time.sleep(0.01)

            process.interrupt()
            for _ in range(1000):
                process.log_new_output()
                if process.ended:
                    break
                time.sleep(0.01)

            log_text = log_path.read_text()
        self.assertIn("INFO interrupted\n", log_text)
        self.assertTrue(log_text.endswith("INFO ended\n"))

    def test_interrupt_leaves_a_process_that_has_ended_alone(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            log_path = folder / "runs" / "harness" / "harness.log"
            process = controllers.LoggedProcess(
                description="the harness",
                command=[sys.executable, "-c", "print('served')"],
                working_folder=folder,
                own_environment={},
                log_path=log_path,
            )
            for _ in range(1000):
                process.log_new_output()
                if process.ended:
                    break
                time.sleep(0.01)

            process.interrupt()
            process.log_new_output()

            log_text = log_path.read_text()
        self.assertTrue(log_text.endswith("INFO ended\n"))


if __name__ == "__main__":
    unittest.main()
