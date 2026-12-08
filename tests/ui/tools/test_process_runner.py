import pathlib
import sys
import tempfile
import time
import unittest

from ui import tools


class ProcessRunnerTests(unittest.TestCase):

    def test_runs_the_process_in_its_working_folder_with_its_own_environment(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            # The folder as a process names it: on a Mac the temporary folder is behind a link.
            folder_as_given = pathlib.Path(temp_folder)
            folder = folder_as_given.resolve()
            working_folder = folder / "work"
            working_folder.mkdir()
            process = tools.ProcessRunner(
                command=[
                    sys.executable,
                    "-c",
                    "import os\n"
                    "with open('ran.txt', 'w') as ran:\n"
                    "    ran.write(os.getcwd() + '\\n' + os.environ['PORT'] + '\\n')\n",
                ],
                working_folder=working_folder,
                own_environment={"PORT": "8765"},
            )

            process.wait()

            ran_path = working_folder / "ran.txt"
            ran = ran_path.read_text()
        self.assertEqual(ran, f"{working_folder}\n8765\n")

    def test_interrupt_ends_a_process_that_is_running(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            served_path = folder / "served.txt"
            served_path.write_text("")
            process = tools.ProcessRunner(
                command=[
                    sys.executable,
                    "-c",
                    "import time\n"
                    "try:\n"
                    "    with open('served.txt', 'a') as served:\n"
                    "        served.write('serving\\n')\n"
                    "    time.sleep(60)\n"
                    "except KeyboardInterrupt:\n"
                    "    with open('served.txt', 'a') as served:\n"
                    "        served.write('interrupted\\n')\n",
                ],
                working_folder=folder,
                own_environment={},
            )
            for _ in range(1000):
                served = served_path.read_text()
                if served == "serving\n":
                    break
                time.sleep(0.01)

            process.interrupt()
            process.wait()

            served = served_path.read_text()
        self.assertEqual(served, "serving\ninterrupted\n")

    def test_interrupt_leaves_a_process_that_has_ended_alone(self):
        with tempfile.TemporaryDirectory() as temp_folder:
            folder = pathlib.Path(temp_folder)
            process = tools.ProcessRunner(
                command=[
                    sys.executable,
                    "-c",
                    "with open('served.txt', 'w') as served:\n"
                    "    served.write('served\\n')\n",
                ],
                working_folder=folder,
                own_environment={},
            )
            process.wait()

            process.interrupt()

            served_path = folder / "served.txt"
            served = served_path.read_text()
        self.assertEqual(served, "served\n")


if __name__ == "__main__":
    unittest.main()
