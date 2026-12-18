import pathlib
import subprocess
import tomllib
from typing import Self


class TaskContainer:
    """The container the kit's runner starts for a dev task, with the task's files in its workdir."""

    def __init__(self, container_id: str, workdir: str) -> None:
        self._container_id = container_id
        self._workdir = workdir

    @classmethod
    def try_find(cls, task_folder: pathlib.Path) -> Self | None:
        """The running container of the dev task in the folder, if the runner has started it."""
        task_file = task_folder / "task.toml"
        task_text = task_file.read_text()
        task_settings = tomllib.loads(task_text)
        workdir = task_settings["environment"]["workdir"]
        # Harbor names the compose project of a trial's task container <task>__<trial>__env.
        project_prefix = f"{task_folder.name}__"
        listing = subprocess.run(
            [
                "docker", "ps",
                "--filter", "label=com.docker.compose.service=main",
                "--format", '{{.ID}} {{.Label "com.docker.compose.project"}}',
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        for line in listing.stdout.splitlines():
            container_id, project = line.split(" ")
            if project.startswith(project_prefix) and project.endswith("__env"):
                container = cls(container_id, workdir)
                return container
        return None

    def copy_workdir_to(self, folder: pathlib.Path) -> None:
        """Copies the workdir to the folder, which must not exist yet."""
        workdir_path = f"{self._container_id}:{self._workdir}"
        folder_path = str(folder)
        subprocess.run(["docker", "cp", workdir_path, folder_path], capture_output=True, check=True)

    def copy_workdir_from(self, folder: pathlib.Path) -> None:
        """Copies the files of the folder into the workdir, over its files of the same names."""
        folder_contents_path = f"{folder}/."
        workdir_path = f"{self._container_id}:{self._workdir}"
        subprocess.run(["docker", "cp", folder_contents_path, workdir_path], capture_output=True, check=True)
