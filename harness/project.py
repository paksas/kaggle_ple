import re
import shutil
from typing import Self
import uuid

from harness import logger
from harness.tasks import GOAL_ID, Task, TaskStatus


# A name without folders, so a saved file cannot land outside the project's folder.
FILE_NAME = r"\w[\w .-]*"


class Project:

    def __init__(self, goal: str) -> None:
        self._root_task = Task(
            id=GOAL_ID,
            description=goal,
            assignee="planner",
            parent_id="",
            prerequisites=[],
            expected_outcomes=[],
        )
        self._notes: list[str] = []
        self._summary: str | None = None
        self.iteration_index = 0
        self._files: dict[str, str] = {}

    @property
    def goal(self) -> str:
        return self._root_task.description

    @property
    def root_task(self) -> Task:
        """The goal, whose parts are the tasks of the project."""
        return self._root_task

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

    async def tasks(self) -> list[Task]:
        """Read the task list: all tasks, each followed by its parts, each with its id and status."""
        all_tasks = list(self._root_task.walk())
        return all_tasks

    async def add_task(
        self,
        role: str,
        description: str,
        prerequisites: list[str],
        expected_outcomes: list[str],
        parent_id: str = GOAL_ID,
    ) -> None:
        """Add a task to the end of the task list.

        Args:
            role: who has to do it, one of the roles your instruction names
            description: what has to be done
            prerequisites: what has to exist before it can start
            expected_outcomes: what it produces
            parent_id: the id of the task this one is a part of, or goal for a part of the goal itself
        """
        parent_task = self.get_task(parent_id)
        if parent_task is None:
            raise LookupError(f"there is no task {parent_id}")
        task = Task(
            id=str(uuid.uuid4()),
            description=description,
            assignee=role,
            parent_id=parent_id,
            prerequisites=prerequisites,
            expected_outcomes=expected_outcomes,
        )
        parent_task.children.append(task)
        if parent_task.status == TaskStatus.FAILED:
            parent_task.status = TaskStatus.NEW

    async def close_task(self, task_id: str) -> None:
        """Close a task: nobody takes it any more, and it stays in the task list.

        Args:
            task_id: the task's id
        """
        task = self.get_task(task_id)
        if task is None:
            raise LookupError(f"there is no task {task_id}")
        task.status = TaskStatus.CLOSED

    async def fail_task(self, reason: str) -> None:
        """Declare that the task you are working on cannot be done: it fails, and the planner plans again around it.

        Args:
            reason: why the task cannot be done
        """
        for task in self._root_task.walk():
            if task.status == TaskStatus.OPEN:
                task.status = TaskStatus.FAILED
                self._notes.append(f"task {task.id} failed: {reason}")
                return
        raise LookupError("no task is being worked on")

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
        for task in self._root_task.walk():
            if task.status != TaskStatus.FAILED:
                task.status = TaskStatus.CLOSED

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

        tasks_text = self._root_task.serialize()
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
        tasks_path = folder / "tasks.txt"
        tasks_text = tasks_path.read_text()
        root_task = Task.deserialize(tasks_text)
        project = cls(goal=root_task.description)
        project._root_task = root_task

        iteration_path = folder / "iteration.txt"
        iteration_text = iteration_path.read_text()
        project.iteration_index = int(iteration_text)

        # The iteration that worked on the open tasks was interrupted, so it starts over.
        open_tasks = [task for task in project._root_task.walk() if task.status == TaskStatus.OPEN]
        if open_tasks:
            project.iteration_index -= 1
        for open_task in open_tasks:
            # The work on an open task was interrupted, so it starts over.
            open_task.status = TaskStatus.NEW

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

    def has_tasks(self) -> bool:
        task_count = len(self._root_task.children)
        return task_count > 0

    def get_task(self, task_id: str) -> Task | None:
        found_task = self._root_task.find(task_id)
        return found_task
