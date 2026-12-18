import datetime
import pathlib
import shutil
import sys
from typing import Callable

from harness import logger
from ui import app_core
from ui import components
from ui import tools


OnLogFolderSetCb = Callable[[pathlib.Path], None]
OnRunChangedCb = Callable[[datetime.datetime | None], None]


def _read_env_file(env_file: pathlib.Path) -> dict[str, str]:
    """The variables of an env file's NAME=value lines; quotes around a value are kept."""
    variables = {}
    env_text = env_file.read_text()
    for line in env_text.splitlines():
        stripped_line = line.strip()
        if not stripped_line or stripped_line.startswith("#"):
            continue
        name, _, value = stripped_line.partition("=")
        variables[name] = value
    return variables


class SessionController(app_core.Controller):
    """Has a dev task picked in the session ui, then runs it: the harness and the kit's runner."""

    def __init__(
        self, session_ui: components.SessionUI, repository: pathlib.Path) -> None:
        self._session_ui = session_ui
        self._repository = repository
        self._on_log_folder_set_cbs: list[OnLogFolderSetCb] = []
        self._on_run_changed_cbs: list[OnRunChangedCb] = []
        # When the harness started, while it runs.
        self._run_started: datetime.datetime | None = None
        self._harness: tools.ProcessRunner | None = None
        # The harness, then the kit's runner, once a task is picked.
        self._processes: list[tools.ProcessRunner] = []
        self._task_folder: pathlib.Path | None = None
        self._resumed = False
        self._awaiting_container = False

        # The dev tasks that run on this machine are the folders of debug-tasks/ (make debug-tasks).
        tasks_folder = repository / "debug-tasks"
        paths = tasks_folder.iterdir()
        # The Finder adds files of its own.
        tasks = [path.name for path in paths if path.is_dir()]
        tasks.sort()
        self._session_ui.set_tasks(tasks)
        self._session_ui.set_on_task_selected(self._set_task_selected)
        self._session_ui.show(True)

    def add_on_log_folder_set(self, callback: OnLogFolderSetCb) -> None:
        self._on_log_folder_set_cbs.append(callback)

    def add_on_run_changed(self, callback: OnRunChangedCb) -> None:
        """The callback is given when the harness started once it starts, and None once it ends."""
        self._on_run_changed_cbs.append(callback)

    def resume_task(self, task_id: str) -> None:
        """Runs the dev task again, going on with its interrupted run in the log folder of its name."""
        self._run_task(task_id, resumed=True)

    def _set_task_selected(self, task_id: str) -> None:
        self._run_task(task_id, resumed=False)

    def _run_task(self, task_id: str, resumed: bool) -> None:
        self._session_ui.show(False)
        logger.set_log_folder(task_id)
        log_folder = logger.root_dir()
        for on_log_folder_set_cb in self._on_log_folder_set_cbs:
            on_log_folder_set_cb(log_folder)
        self._start_task(task_id, resumed)

    def _start_task(self, task_id: str, resumed: bool) -> None:
        self._task_folder = self._repository / "debug-tasks" / task_id
        self._resumed = resumed
        if not resumed:
            saved_workdir = self._saved_workdir_folder()
            # A new run starts from the task's own files, never from an earlier run's.
            shutil.rmtree(saved_workdir, ignore_errors=True)

        # The Makefile's `task` recipe, with --url in place of the entry.
        kit = self._repository.parent / "ple-kit"
        kit_python = kit / ".venv" / "bin" / "python"
        kit_python_argument = str(kit_python)
        env_file = self._repository / "local.env"
        env_file_argument = str(env_file)
        tasks_folder = self._repository / "debug-tasks"
        tasks_folder_argument = str(tasks_folder)
        runner = tools.ProcessRunner(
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
        )
        self._processes = [runner]
        self._awaiting_container = True

    def _start_harness_once_container_is_up(self) -> None:
        """Puts the run's saved files into the task's container, then starts the harness on them."""
        container = tools.TaskContainer.try_find(self._task_folder)
        if container is None:
            return
        saved_workdir = self._saved_workdir_folder()
        if saved_workdir.exists():
            container.copy_workdir_from(saved_workdir)
        self._awaiting_container = False
        self._start_harness()

    def _start_harness(self) -> None:
        task_id = self._task_folder.name
        serve_file = self._repository / "eval" / "serve.py"
        serve_file_argument = str(serve_file)
        serve_command = [sys.executable, serve_file_argument, "--log_name", task_id]
        if self._resumed:
            serve_command.append("--resumed")
        # The harness takes the model's key from its environment; the runner reads the file itself.
        env_file = self._repository / "local.env"
        env_file_variables = _read_env_file(env_file)
        # Taken before the harness starts, so all it logs comes after it.
        self._run_started = datetime.datetime.now()
        harness = tools.ProcessRunner(
            command=serve_command,
            # The harness writes its logs to runs/ under the folder it works in.
            working_folder=".",
            own_environment={"PORT": "8765", **env_file_variables},
        )
        self._processes.insert(0, harness)
        self._harness = harness
        for on_run_changed_cb in self._on_run_changed_cbs:
            on_run_changed_cb(self._run_started)

    def _save_workdir(self) -> None:
        """Keeps the files of the task's container in the run's folder, for a resumed run."""
        container = tools.TaskContainer.try_find(self._task_folder)
        if container is None:
            return
        saved_workdir = self._saved_workdir_folder()
        shutil.rmtree(saved_workdir, ignore_errors=True)
        container.copy_workdir_to(saved_workdir)

    def _saved_workdir_folder(self) -> pathlib.Path:
        log_folder = logger.root_dir()
        assert log_folder is not None
        saved_workdir = log_folder / "workdir"
        return saved_workdir

    def tick(self) -> None:
        """Tells once the harness it runs has ended."""
        if self._awaiting_container:
            self._start_harness_once_container_is_up()
        if self._harness is None or self._harness.is_running():
            return
        self._harness = None
        self._run_started = None
        for on_run_changed_cb in self._on_run_changed_cbs:
            on_run_changed_cb(None)

    def stop(self) -> None:
        # Before any interrupt: once interrupted, the runner removes the task's container.
        harness_started = self._task_folder is not None and not self._awaiting_container
        if harness_started:
            self._save_workdir()
        # The runner first, and once each: a second interrupt makes the kit's runner skip removing
        # the task's container.
        for process in reversed(self._processes):
            process.interrupt()
        # Once interrupted, the runner still removes the task's container.
        for process in self._processes:
            process.wait()
