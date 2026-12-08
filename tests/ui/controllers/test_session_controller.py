import pathlib
import sys
import tempfile
import time
import unittest
from typing import Callable

from ui import controllers


class SessionControllerTests(unittest.TestCase):

    def test_offers_the_folders_of_debug_tasks_in_order_and_shows_the_session_ui(self):
        calls = []

        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                calls.append(("set_tasks", tasks))

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                calls.append(("set_on_task_selected",))

            def show(self, visible: bool) -> None:
                calls.append(("show", visible))

        with tempfile.TemporaryDirectory() as folder:
            repository = pathlib.Path(folder)
            tasks_folder = repository / "debug-tasks"
            later_task_folder = tasks_folder / "roof-deck-design"
            later_task_folder.mkdir(parents=True)
            earlier_task_folder = tasks_folder / "cooling-water-flush-plan"
            earlier_task_folder.mkdir()
            finder_file = tasks_folder / ".DS_Store"
            finder_file.write_text("")
            log_folder = repository / "logs" / "20261207-141500"
            session_ui = RecordingSessionUI()

            controllers.SessionController(session_ui, repository, log_folder)

        self.assertEqual(
            calls,
            [
                ("set_tasks", ["cooling-water-flush-plan", "roof-deck-design"]),
                ("set_on_task_selected",),
                ("show", True),
            ],
        )

    def test_a_task_selected_hides_the_session_ui_and_starts_the_harness_in_the_log_folder(self):
        shown = []
        on_task_selected = []

        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                pass

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                on_task_selected.append(callback)

            def show(self, visible: bool) -> None:
                shown.append(visible)

        with tempfile.TemporaryDirectory() as folder:
            temp_folder = pathlib.Path(folder)
            # The folder as a process names it: on a Mac the temporary folder is behind a link.
            real_folder = temp_folder.resolve()
            repository = real_folder / "repo"
            tasks_folder = repository / "debug-tasks"
            tasks_folder.mkdir(parents=True)
            serve_file = repository / "eval" / "serve.py"
            serve_file.parent.mkdir()
            serve_file.write_text(
                "import os\n"
                "import sys\n"
                "print(os.getcwd())\n"
                "print(' '.join(sys.argv[1:]))\n"
                "print(os.environ['PORT'])\n"
            )
            kit = real_folder / "ple-kit"
            kit_python = kit / ".venv" / "bin" / "python"
            kit_python.parent.mkdir(parents=True)
            kit_python.symlink_to(sys.executable)
            run_file = kit / "eval" / "run.py"
            run_file.parent.mkdir()
            run_file.write_text("")
            log_folder = repository / "logs" / "20261207-141500"
            session_ui = RecordingSessionUI()
            session_controller = controllers.SessionController(session_ui, repository, log_folder)

            on_task_selected[0]("roof-deck-design")
            harness_output_path = log_folder / "harness.out"
            for _ in range(1000):
                harness_output = harness_output_path.read_text()
                if harness_output.endswith("8765\n"):
                    break
                time.sleep(0.01)
            session_controller.stop()

        self.assertEqual(shown, [True, False])
        self.assertEqual(harness_output, f"{log_folder}\n--log_name roof-deck-design\n8765\n")

    def test_a_task_selected_starts_the_runner_of_the_kit_for_the_task(self):
        on_task_selected = []

        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                pass

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                on_task_selected.append(callback)

            def show(self, visible: bool) -> None:
                pass

        with tempfile.TemporaryDirectory() as folder:
            temp_folder = pathlib.Path(folder)
            # The folder as a process names it: on a Mac the temporary folder is behind a link.
            real_folder = temp_folder.resolve()
            repository = real_folder / "repo"
            tasks_folder = repository / "debug-tasks"
            tasks_folder.mkdir(parents=True)
            serve_file = repository / "eval" / "serve.py"
            serve_file.parent.mkdir()
            serve_file.write_text("")
            kit = real_folder / "ple-kit"
            kit_python = kit / ".venv" / "bin" / "python"
            kit_python.parent.mkdir(parents=True)
            kit_python.symlink_to(sys.executable)
            run_file = kit / "eval" / "run.py"
            run_file.parent.mkdir()
            run_file.write_text(
                "import os\n"
                "import sys\n"
                "print(os.getcwd())\n"
                "print(os.environ['DOCKER_DEFAULT_PLATFORM'])\n"
                "print(' '.join(sys.argv[1:]))\n"
            )
            log_folder = repository / "logs" / "20261207-141500"
            session_ui = RecordingSessionUI()
            session_controller = controllers.SessionController(session_ui, repository, log_folder)

            on_task_selected[0]("roof-deck-design")
            runner_output_path = log_folder / "runner.out"
            for _ in range(1000):
                runner_output = runner_output_path.read_text()
                if runner_output.endswith("--no-export\n"):
                    break
                time.sleep(0.01)
            session_controller.stop()

        self.assertEqual(
            runner_output,
            f"{kit}\n"
            "linux/amd64\n"
            "--url ws://127.0.0.1:8765 --name kaggle-pla --model anthropic/claude-opus-5-5 "
            f"--env-file {repository}/local.env --tasks-dir {repository}/debug-tasks "
            "--tasks roof-deck-design --no-export\n",
        )

    def test_stop_interrupts_the_session_and_waits_for_it_to_end(self):
        on_task_selected = []

        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                pass

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                on_task_selected.append(callback)

            def show(self, visible: bool) -> None:
                pass

        with tempfile.TemporaryDirectory() as folder:
            temp_folder = pathlib.Path(folder)
            real_folder = temp_folder.resolve()
            repository = real_folder / "repo"
            tasks_folder = repository / "debug-tasks"
            tasks_folder.mkdir(parents=True)
            serve_file = repository / "eval" / "serve.py"
            serve_file.parent.mkdir()
            # What follows the interrupt stands for the kit's runner removing the task's container.
            serve_file.write_text(
                "import time\n"
                "try:\n"
                "    print('serving')\n"
                "    time.sleep(60)\n"
                "except KeyboardInterrupt:\n"
                "    print('interrupted')\n"
                "    time.sleep(0.5)\n"
                "    print('cleaned up')\n"
            )
            kit = real_folder / "ple-kit"
            kit_python = kit / ".venv" / "bin" / "python"
            kit_python.parent.mkdir(parents=True)
            kit_python.symlink_to(sys.executable)
            run_file = kit / "eval" / "run.py"
            run_file.parent.mkdir()
            run_file.write_text("")
            log_folder = repository / "logs" / "20261207-141500"
            session_ui = RecordingSessionUI()
            session_controller = controllers.SessionController(session_ui, repository, log_folder)
            on_task_selected[0]("roof-deck-design")
            harness_output_path = log_folder / "harness.out"
            for _ in range(1000):
                harness_output = harness_output_path.read_text()
                if harness_output == "serving\n":
                    break
                time.sleep(0.01)

            session_controller.stop()

            harness_output = harness_output_path.read_text()
        self.assertEqual(harness_output, "serving\ninterrupted\ncleaned up\n")

    def test_tick_and_stop_before_a_task_was_selected_do_nothing(self):
        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                pass

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                pass

            def show(self, visible: bool) -> None:
                pass

        with tempfile.TemporaryDirectory() as folder:
            repository = pathlib.Path(folder)
            tasks_folder = repository / "debug-tasks"
            tasks_folder.mkdir()
            log_folder = repository / "logs" / "20261207-141500"
            session_ui = RecordingSessionUI()
            session_controller = controllers.SessionController(session_ui, repository, log_folder)

            session_controller.tick()
            session_controller.stop()

            self.assertFalse(log_folder.exists())


if __name__ == "__main__":
    unittest.main()
