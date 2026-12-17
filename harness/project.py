import re
import shutil
from typing import Self

from harness import logger
from harness import tasks


# A name without folders, so a saved file cannot land outside the project's folder.
FILE_NAME = r"\w[\w .-]*"


class Project:

    def __init__(self, goal: str) -> None:
        self._goal = goal
        self._task_tree = tasks.TaskTree([])
        self._notes: list[str] = []
        self._summary: str | None = None
        self.iteration_index = 0
        self._files: dict[str, str] = {}

    @property
    def goal(self) -> str:
        return self._goal

    @property
    def task_tree(self) -> tasks.TaskTree:
        return self._task_tree

    @property
    def files(self) -> dict[str, str]:
        """The files created by the harness."""
        return self._files

    async def append_note(self, note: str) -> None:
        """Add a note to the end of the scratchpad, the memory all agents share.

        Args:
            note: the text to add
        """
        self._notes.append(note)

    async def scratchpad(self) -> str:
        """Read the scratchpad: the notes added so far, oldest first."""
        text = "\n\n".join(self._notes)
        return text

    async def tasks(self) -> list[tasks.Task]:
        """Read the task list: all tasks, each with its id and status."""
        all_tasks = list(self._task_tree.tasks)
        return all_tasks

    async def open_file(self, name: str, mode: str, content: str = "") -> str:
        """Open a file of the project, to read or to write it. The task container does not have these files.

        Args:
            name: the file's name, without folders
            mode: r to read the file, w to write it
            content: the text to write; it replaces the text the file had
        """
        valid_name = re.fullmatch(FILE_NAME, name)
        if valid_name is None:
            raise ValueError(f"{name} is not a file name; use letters, digits, spaces and . _ -")
        if mode == "w":
            self._files[name] = content
            return f"wrote {name}"
        if mode != "r":
            raise ValueError(f"the mode is r or w, not {mode}")
        if name not in self._files:
            known_names = ", ".join(self._files)
            raise LookupError(f"there is no file {name}; the files are: {known_names}")
        return self._files[name]

    async def del_file(self, name: str) -> None:
        """Delete a file of the project.

        Args:
            name: the file's name
        """
        if name not in self._files:
            raise LookupError(f"there is no file {name}")
        del self._files[name]

    async def finish(self, summary: str) -> None:
        """Declare the goal reached. 

        Args:
            summary: the final message: each deliverable, where it is, and the key results
        """
        self._summary = summary

    @property
    def finished(self) -> bool:
        return self._summary is not None

    @property
    def summary(self) -> str | None:
        """The summary the project was finished with; empty until then."""
        return self._summary

    def serialize(self, folder_name: str) -> None:
        """Saves the project in the log folder; does nothing without one."""
        log_dir = logger.root_dir()
        if log_dir is None:
            return
        folder = log_dir / folder_name
        folder.mkdir(parents=True, exist_ok=True)

        goal_path = folder / "goal.txt"
        goal_path.write_text(self.goal)

        tasks_text = self._task_tree.serialize()
        tasks_path = folder / "tasks.txt"
        tasks_path.write_text(tasks_text)

        scratchpad = "\n\n".join(self._notes)
        scratchpad_path = folder / "scratchpad.txt"
        scratchpad_path.write_text(scratchpad)

        summary_path = folder / "summary.txt"
        summary_path.unlink(missing_ok=True)
        if self._summary is not None:
            summary_path.write_text(self._summary)

        iteration_path = folder / "iteration.txt"
        iteration_path.write_text(f"{self.iteration_index}")

        files_folder = folder / "files"
        shutil.rmtree(files_folder, ignore_errors=True)
        files_folder.mkdir(exist_ok=True)
        for name, content in self._files.items():
            file_path = files_folder / name
            file_path.write_text(content)

    @classmethod
    def deserialize(cls, folder_name: str) -> Self:
        """Makes the project that serialize wrote into the folder."""
        log_dir = logger.root_dir()
        assert log_dir is not None
        folder = log_dir / folder_name
        goal_path = folder / "goal.txt"
        goal = goal_path.read_text()
        project = cls(goal=goal)

        tasks_path = folder / "tasks.txt"
        tasks_text = tasks_path.read_text()
        project._task_tree = tasks.TaskTree.deserialize(tasks_text)

        iteration_path = folder / "iteration.txt"
        iteration_text = iteration_path.read_text()
        project.iteration_index = int(iteration_text)

        # The iteration that worked on the open tasks was interrupted, so it starts over.
        open_tasks = [task for task in project._task_tree.tasks if task.status == tasks.TaskStatus.OPEN]
        if open_tasks:
            project.iteration_index -= 1
        for open_task in open_tasks:
            # The work on an open task was interrupted, so it starts over.
            open_task.status = tasks.TaskStatus.NEW

        scratchpad_path = folder / "scratchpad.txt"
        scratchpad = scratchpad_path.read_text()
        if scratchpad:
            project._notes.append(scratchpad)

        summary_path = folder / "summary.txt"
        if summary_path.exists():
            summary = summary_path.read_text()
            project._summary = summary

        files_folder = folder / "files"
        # The Finder adds hidden files of its own.
        for file_path in files_folder.glob("[!.]*"):
            project._files[file_path.name] = file_path.read_text()
        return project
