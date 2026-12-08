import os
import pathlib
import sys
import tempfile
import time
import unittest
from typing import Callable

from harness import logger
from ui import controllers


class SessionControllerTests(unittest.TestCase):

    def setUp(self):
        self._folder_before = os.getcwd()
        self._working_folder = tempfile.TemporaryDirectory()
        os.chdir(self._working_folder.name)

    def tearDown(self):
        logger.set_log_folder(None)
        os.chdir(self._folder_before)
        self._working_folder.cleanup()

    def test_offers_the_folders_of_debug_tasks_in_order_and_shows_the_session_ui(self):
        calls = []

        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                calls.append(("set_tasks", tasks))

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                calls.append(("set_on_task_selected",))

            def show(self, visible: bool) -> None:
                calls.append(("show", visible))

        working_folder = pathlib.Path.cwd()
        repository = working_folder / "repo"
        tasks_folder = repository / "debug-tasks"
        later_task_folder = tasks_folder / "roof-deck-design"
        later_task_folder.mkdir(parents=True)
        earlier_task_folder = tasks_folder / "cooling-water-flush-plan"
        earlier_task_folder.mkdir()
        finder_file = tasks_folder / ".DS_Store"
        finder_file.write_text("")
        session_ui = RecordingSessionUI()

        controllers.SessionController(session_ui, repository)

        self.assertEqual(
            calls,
            [
                ("set_tasks", ["cooling-water-flush-plan", "roof-deck-design"]),
                ("set_on_task_selected",),
                ("show", True),
            ],
        )

    def test_a_task_selected_hides_the_session_ui_and_starts_the_harness_in_the_working_folder(
        self,
    ):
        shown = []
        on_task_selected = []

        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                pass

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                on_task_selected.append(callback)

            def show(self, visible: bool) -> None:
                shown.append(visible)

        working_folder = pathlib.Path.cwd()
        repository = working_folder / "repo"
        tasks_folder = repository / "debug-tasks"
        tasks_folder.mkdir(parents=True)
        serve_file = repository / "eval" / "serve.py"
        serve_file.parent.mkdir()
        serve_file.write_text(
            "import os\n"
            "import sys\n"
            "with open('harness_ran.txt', 'w') as ran:\n"
            "    print(os.getcwd(), file=ran)\n"
            "    print(' '.join(sys.argv[1:]), file=ran)\n"
            "    print(os.environ['PORT'], file=ran)\n"
        )
        kit = working_folder / "ple-kit"
        kit_python = kit / ".venv" / "bin" / "python"
        kit_python.parent.mkdir(parents=True)
        kit_python.symlink_to(sys.executable)
        run_file = kit / "eval" / "run.py"
        run_file.parent.mkdir()
        run_file.write_text("")
        harness_ran_path = working_folder / "harness_ran.txt"
        harness_ran_path.write_text("")
        session_ui = RecordingSessionUI()
        session_controller = controllers.SessionController(session_ui, repository)

        on_task_selected[0]("roof-deck-design")
        for _ in range(1000):
            harness_ran = harness_ran_path.read_text()
            if harness_ran.endswith("8765\n"):
                break
            time.sleep(0.01)
        session_controller.stop()

        self.assertEqual(shown, [True, False])
        self.assertEqual(harness_ran, f"{working_folder}\n--log_name roof-deck-design\n8765\n")

    def test_a_task_selected_starts_the_runner_of_the_kit_for_the_task(self):
        on_task_selected = []

        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                pass

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                on_task_selected.append(callback)

            def show(self, visible: bool) -> None:
                pass

        working_folder = pathlib.Path.cwd()
        repository = working_folder / "repo"
        tasks_folder = repository / "debug-tasks"
        tasks_folder.mkdir(parents=True)
        serve_file = repository / "eval" / "serve.py"
        serve_file.parent.mkdir()
        serve_file.write_text("")
        kit = working_folder / "ple-kit"
        kit_python = kit / ".venv" / "bin" / "python"
        kit_python.parent.mkdir(parents=True)
        kit_python.symlink_to(sys.executable)
        run_file = kit / "eval" / "run.py"
        run_file.parent.mkdir()
        run_file.write_text(
            "import os\n"
            "import sys\n"
            "with open('runner_ran.txt', 'w') as ran:\n"
            "    print(os.getcwd(), file=ran)\n"
            "    print(os.environ['DOCKER_DEFAULT_PLATFORM'], file=ran)\n"
            "    print(' '.join(sys.argv[1:]), file=ran)\n"
        )
        runner_ran_path = kit / "runner_ran.txt"
        runner_ran_path.write_text("")
        session_ui = RecordingSessionUI()
        session_controller = controllers.SessionController(session_ui, repository)

        on_task_selected[0]("roof-deck-design")
        for _ in range(1000):
            runner_ran = runner_ran_path.read_text()
            if runner_ran.endswith("--no-export\n"):
                break
            time.sleep(0.01)
        session_controller.stop()

        self.assertEqual(
            runner_ran,
            f"{kit}\n"
            "linux/amd64\n"
            "--url ws://127.0.0.1:8765 --name kaggle-pla --model anthropic/claude-opus-5-5 "
            f"--env-file {repository}/local.env --tasks-dir {repository}/debug-tasks "
            "--tasks roof-deck-design --no-export\n",
        )

    def test_a_task_selected_names_the_log_folder_after_the_task_and_announces_it(self):
        on_task_selected = []
        log_folders = []

        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                pass

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                on_task_selected.append(callback)

            def show(self, visible: bool) -> None:
                pass

        working_folder = pathlib.Path.cwd()
        repository = working_folder / "repo"
        tasks_folder = repository / "debug-tasks"
        tasks_folder.mkdir(parents=True)
        serve_file = repository / "eval" / "serve.py"
        serve_file.parent.mkdir()
        serve_file.write_text("")
        kit = working_folder / "ple-kit"
        kit_python = kit / ".venv" / "bin" / "python"
        kit_python.parent.mkdir(parents=True)
        kit_python.symlink_to(sys.executable)
        run_file = kit / "eval" / "run.py"
        run_file.parent.mkdir()
        run_file.write_text("")
        session_ui = RecordingSessionUI()
        session_controller = controllers.SessionController(session_ui, repository)
        session_controller.add_on_log_folder_set(log_folders.append)

        on_task_selected[0]("roof-deck-design")
        session_controller.stop()

        log_folder = logger.root_dir()
        self.assertEqual(log_folder.name, "roof-deck-design")
        self.assertEqual(log_folders, [log_folder])

    def test_stop_interrupts_the_session_and_waits_for_it_to_end(self):
        on_task_selected = []

        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                pass

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                on_task_selected.append(callback)

            def show(self, visible: bool) -> None:
                pass

        working_folder = pathlib.Path.cwd()
        repository = working_folder / "repo"
        tasks_folder = repository / "debug-tasks"
        tasks_folder.mkdir(parents=True)
        serve_file = repository / "eval" / "serve.py"
        serve_file.parent.mkdir()
        # What follows the interrupt stands for the kit's runner removing the task's container.
        serve_file.write_text(
            "import time\n"
            "try:\n"
            "    with open('harness_ran.txt', 'a') as ran:\n"
            "        print('serving', file=ran)\n"
            "    time.sleep(60)\n"
            "except KeyboardInterrupt:\n"
            "    with open('harness_ran.txt', 'a') as ran:\n"
            "        print('interrupted', file=ran)\n"
            "    time.sleep(0.5)\n"
            "    with open('harness_ran.txt', 'a') as ran:\n"
            "        print('cleaned up', file=ran)\n"
        )
        kit = working_folder / "ple-kit"
        kit_python = kit / ".venv" / "bin" / "python"
        kit_python.parent.mkdir(parents=True)
        kit_python.symlink_to(sys.executable)
        run_file = kit / "eval" / "run.py"
        run_file.parent.mkdir()
        run_file.write_text("")
        harness_ran_path = working_folder / "harness_ran.txt"
        harness_ran_path.write_text("")
        session_ui = RecordingSessionUI()
        session_controller = controllers.SessionController(session_ui, repository)
        on_task_selected[0]("roof-deck-design")
        for _ in range(1000):
            harness_ran = harness_ran_path.read_text()
            if harness_ran == "serving\n":
                break
            time.sleep(0.01)

        session_controller.stop()

        harness_ran = harness_ran_path.read_text()
        self.assertEqual(harness_ran, "serving\ninterrupted\ncleaned up\n")

    def test_tick_and_stop_before_a_task_was_selected_do_nothing(self):
        shown = []

        class RecordingSessionUI:
            def set_tasks(self, tasks: list[str]) -> None:
                pass

            def set_on_task_selected(self, callback: Callable[[str], None]) -> None:
                pass

            def show(self, visible: bool) -> None:
                shown.append(visible)

        working_folder = pathlib.Path.cwd()
        repository = working_folder / "repo"
        tasks_folder = repository / "debug-tasks"
        tasks_folder.mkdir(parents=True)
        session_ui = RecordingSessionUI()
        session_controller = controllers.SessionController(session_ui, repository)

        session_controller.tick()
        session_controller.stop()

        self.assertEqual(shown, [True])


if __name__ == "__main__":
    unittest.main()
