import pathlib
import sys
import tempfile
import time
import unittest

from ui import tools


class ProcessRunnerTests(unittest.TestCase):

    def test_what_the_process_prints_and_writes_as_errors_goes_to_its_output_file(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            output_path = folder / "harness.out"
            process = tools.ProcessRunner(
                command=[
                    sys.executable,
                    "-c",
                    "import sys\nprint('listening')\nprint('to the errors', file=sys.stderr)",
                ],
                working_folder=folder,
                own_environment={},
                output_path=output_path,
            )

            process.wait()

            output = output_path.read_text()
        self.assertEqual(output, "listening\nto the errors\n")

    def test_runs_the_process_in_its_working_folder_with_its_own_environment(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            # The folder as a process names it: on a Mac the temporary folder is behind a link.
            folder_as_given = pathlib.Path(temp_folder)
            folder = folder_as_given.resolve()
            working_folder = folder / "work"
            working_folder.mkdir()
            output_path = folder / "harness.out"
            process = tools.ProcessRunner(
                command=[
                    sys.executable,
                    "-c",
                    "import os\nprint(os.getcwd())\nprint(os.environ['PORT'])",
                ],
                working_folder=working_folder,
                own_environment={"PORT": "8765"},
                output_path=output_path,
            )

            process.wait()

            output = output_path.read_text()
        self.assertEqual(output, f"{working_folder}\n8765\n")

    def test_interrupt_ends_a_process_that_is_running(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            output_path = folder / "harness.out"
            process = tools.ProcessRunner(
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
                output_path=output_path,
            )
            for _ in range(1000):
                output = output_path.read_text()
                if output == "serving\n":
                    break
                time.sleep(0.01)

            process.interrupt()
            process.wait()

            output = output_path.read_text()
        self.assertEqual(output, "serving\ninterrupted\n")

    def test_interrupt_leaves_a_process_that_has_ended_alone(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            output_path = folder / "harness.out"
            process = tools.ProcessRunner(
                command=[sys.executable, "-c", "print('served')"],
                working_folder=folder,
                own_environment={},
                output_path=output_path,
            )
            process.wait()

            process.interrupt()

            output = output_path.read_text()
        self.assertEqual(output, "served\n")


if __name__ == "__main__":
    unittest.main()
