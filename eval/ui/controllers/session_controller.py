import pathlib
import sys
import time

from eval.ui import app_core
from eval.ui import components
from eval.ui.controllers import logged_process


class SessionController(app_core.Controller):
    """Has a dev task picked in the session ui, then runs it: the harness and the kit's runner."""

    def __init__(
        self, session_ui: components.SessionUI, repository: pathlib.Path, log_folder: pathlib.Path
    ) -> None:
        self._session_ui = session_ui
        self._repository = repository
        self._log_folder = log_folder
        # The harness, then the kit's runner, once a task is picked.
        self._processes: list[logged_process.LoggedProcess] = []

        # The dev tasks that run on this machine are the folders of debug-tasks/ (make debug-tasks).
        tasks_folder = repository / "debug-tasks"
        paths = tasks_folder.iterdir()
        # The Finder adds files of its own.
        tasks = [path.name for path in paths if path.is_dir()]
        tasks.sort()
        self._session_ui.set_tasks(tasks)
        self._session_ui.set_on_task_selected(self._set_task_selected)
        self._session_ui.show(True)

    def _set_task_selected(self, task_id: str) -> None:
        # One task per app: its session keeps the port and the log folder.
        self._session_ui.show(False)
        self._start_task(task_id)

    def _start_task(self, task_id: str) -> None:
        # What `make task` has a container do: the entry's `serve` command (submission.yaml).
        serve_file = self._repository / "eval" / "serve.py"
        serve_file_argument = str(serve_file)
        harness = logged_process.LoggedProcess(
            description=f"the harness, serving {task_id} on port 8765",
            command=[sys.executable, serve_file_argument],
            # The harness writes its logs to runs/ under the folder it works in.
            working_folder=self._log_folder,
            own_environment={"PORT": "8765"},
            log_path=self._log_folder / "runs" / "harness" / "harness.log",
        )

        # The Makefile's `task` recipe, with --url in place of the entry.
        kit = self._repository.parent / "ple-kit"
        kit_python = kit / ".venv" / "bin" / "python"
        kit_python_argument = str(kit_python)
        env_file = self._repository / "local.env"
        env_file_argument = str(env_file)
        tasks_folder = self._repository / "debug-tasks"
        tasks_folder_argument = str(tasks_folder)
        runner = logged_process.LoggedProcess(
            description=f"the kit's runner, grading {task_id}",
            command=[
                # Through env, so a debugger attached to the ui leaves the runner and Harbor alone.
                "/usr/bin/env", kit_python_argument, "eval/run.py",
                "--url", "ws://127.0.0.1:8765",
                "--name", "kaggle-pla",
                "--model", "anthropic/claude-opus-5-5",
                "--env-file", env_file_argument,
                "--tasks-dir", tasks_folder_argument,
                "--tasks", task_id,
                "--no-export",
            ],
            working_folder=kit,
            # Harbor builds and runs everything as linux/amd64, but the kit builds the task's image
            # without saying so. On Apple silicon that gives an arm64 image the grading cannot find.
            own_environment={"DOCKER_DEFAULT_PLATFORM": "linux/amd64"},
            log_path=self._log_folder / "runs" / "runner" / "runner.log",
        )
        self._processes = [harness, runner]

    def tick(self) -> None:
        for process in self._processes:
            process.log_new_output()

    def stop(self) -> None:
        # The runner first, and once each: a second interrupt makes the kit's runner skip removing
        # the task's container.
        for process in reversed(self._processes):
            process.interrupt()
        # The app that ticked is closing, and what they still print is logged until they have ended.
        running = [process for process in self._processes if not process.ended]
        while running:
            time.sleep(0.05)
            self.tick()
            running = [process for process in self._processes if not process.ended]
