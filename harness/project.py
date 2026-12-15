import ast
import dataclasses
import enum
import re
import shutil
from typing import Self
import uuid

from harness import logger


# A name without folders, so a saved file cannot land outside the project's folder.
FILE_NAME = r"\w[\w .-]*"

GOAL_ID = "goal"


class TaskStatus(enum.Enum):
    NEW = "new"
    OPEN = "open"
    CLOSED = "closed"
    FAILED = "failed"


@dataclasses.dataclass
class Task:
    id: str
    description: str
    assignee: str
    parent_id: str
    prerequisites: list[str]
    expected_outcomes: list[str]
    status: TaskStatus = TaskStatus.NEW

    def serialize(self) -> str:
        return (
            f"id: {self.id}; parent: {self.parent_id}; assignee: {self.assignee}; "
            f"status: {self.status.value}; description: {self.description}"
            f"; prerequisites: {self.prerequisites}; expected_outcomes: {self.expected_outcomes}"
        )

    @classmethod
    def deserialize(cls, tasks_text: str) -> 'Task':
        task_format = (
            r"id: ([^;]+); parent: ([^;]+); assignee: ([^;]+); status: ([^;]+); description: (.*)"
            r"; prerequisites: (\[.*\]); expected_outcomes: (\[.*\])"
        )
        fields = re.fullmatch(task_format, tasks_text, flags=re.DOTALL)
        if fields is None:
            raise ValueError(f"this is not a task that serialize wrote: {tasks_text}")
        task_id, parent_id, assignee, status_text, description, prerequisites_text, outcomes_text = fields.groups()
        # serialize writes the lists as Python writes them.
        prerequisites = ast.literal_eval(prerequisites_text)
        expected_outcomes = ast.literal_eval(outcomes_text)
        status = TaskStatus(status_text)
        task = cls(
            id=task_id,
            description=description,
            assignee=assignee,
            parent_id=parent_id,
            prerequisites=prerequisites,
            expected_outcomes=expected_outcomes,
            status=status,
        )
        return task



class Project:

    def __init__(self, goal: str, roles: list[str]) -> None:
        self._goal = goal
        self._roles = roles
        self._tasks: list[Task] = []
        self._notes: list[str] = []
        self._summary: str | None = None
        self.iteration_index = 0
        self._files: dict[str, str] = {}

    @property
    def goal(self) -> str:
        return self._goal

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
        """Read the task list: all tasks, oldest first, each with its id and status."""
        tasks = list(self._tasks)
        return tasks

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
        if role not in self._roles:
            known_roles = ", ".join(self._roles)
            raise KeyError(f"error: no agent has the role {role}; the roles are: {known_roles}")
        task_ids = [task.id for task in self._tasks]
        if parent_id != GOAL_ID and parent_id not in task_ids:
            raise LookupError(f"there is no task {parent_id}")
        task = Task(
            id=str(uuid.uuid4()),
            description=description,
            assignee=role,
            parent_id=parent_id,
            prerequisites=prerequisites,
            expected_outcomes=expected_outcomes,
        )
        self._tasks.append(task)
        for parent in self._tasks:
            is_replanned = parent.id == parent_id and parent.status == TaskStatus.FAILED
            if is_replanned:
                parent.status = TaskStatus.NEW

    async def close_task(self, task_id: str) -> None:
        """Close a task: nobody takes it any more, and it stays in the task list.

        Args:
            task_id: the task's id
        """
        for task in self._tasks:
            if task.id == task_id:
                task.status = TaskStatus.CLOSED
                return
        raise LookupError(f"there is no task {task_id}")

    async def fail_task(self, reason: str) -> None:
        """Declare that the task you are working on cannot be done: it fails, and the planner plans again around it.

        Args:
            reason: why the task cannot be done
        """
        for task in self._tasks:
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
        for task in self._tasks:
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
        goal_path.write_text(self._goal)

        task_texts = [task.serialize() for task in self._tasks]
        tasks_text = "\n\n".join(task_texts)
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
    def deserialize(cls, folder_name: str, roles: list[str]) -> Self:
        """Makes the project that serialize wrote into the folder; its roles are not written there."""
        log_dir = logger.root_dir()
        assert log_dir is not None
        folder = log_dir / folder_name
        goal_path = folder / "goal.txt"
        goal = goal_path.read_text()
        project = cls(goal=goal, roles=roles)

        iteration_path = folder / "iteration.txt"
        iteration_text = iteration_path.read_text()
        project.iteration_index = int(iteration_text)

        tasks_path = folder / "tasks.txt"
        tasks_text = tasks_path.read_text()
        # A task's text starts a line with its id; its description can hold empty lines.
        task_texts = re.split(r"\n\n(?=id: [^;]+; parent: )", tasks_text)
        written_tasks = [Task.deserialize(task_text) for task_text in task_texts if task_text]
        # The iteration that worked on the open tasks was interrupted, so it starts over.
        open_tasks = [task for task in written_tasks if task.status == TaskStatus.OPEN]
        if open_tasks:
            project.iteration_index -= 1
        for task in written_tasks:
            # The work on an open task was interrupted, so it starts over.
            if task.status == TaskStatus.OPEN:
                task.status = TaskStatus.NEW
            project._tasks.append(task)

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
        task_count = len(self._tasks)
        return task_count > 0

    def try_take_task(self, role: str) -> Task | None:
        """Opens the next new task of the plan addressed to the role and returns it; None if there is none."""
        task = self._next_new_task(GOAL_ID, role)
        if task is not None:
            task.status = TaskStatus.OPEN
        return task

    def _next_new_task(self, parent_id: str, role: str) -> Task | None:
        """The first new task for the role among the parts of the parent; a task with parts is done through them."""
        parts = [task for task in self._tasks if task.parent_id == parent_id]
        for part in parts:
            next_subpart = self._next_new_task(part.id, role)
            if next_subpart is not None:
                return next_subpart
            has_parts = any(task.parent_id == part.id for task in self._tasks)
            if part.status == TaskStatus.NEW and part.assignee == role and not has_parts:
                return part
        return None

    def close_completed_tasks(self) -> None:
        """Closes each new task that has parts once none of them is new or open."""
        # A part is added after the task it is a part of, so it closes before that task.
        for task in reversed(self._tasks):
            parts = [part for part in self._tasks if part.parent_id == task.id]
            unfinished_parts = [part for part in parts if part.status in (TaskStatus.NEW, TaskStatus.OPEN)]
            if task.status == TaskStatus.NEW and parts and not unfinished_parts:
                task.status = TaskStatus.CLOSED

    def drop_new_parts(self, task_id: str) -> None:
        """Deletes the new tasks that are parts of the task, or of the goal, with their own new parts."""
        new_parts = [task for task in self._tasks if task.parent_id == task_id and task.status == TaskStatus.NEW]
        for part in new_parts:
            self._tasks.remove(part)
            self.drop_new_parts(part.id)

    def order_tasks(self, ordered_tasks: list[Task]) -> None:
        """Moves the tasks to the end of the task list, in the given order."""
        for task in ordered_tasks:
            self._tasks.remove(task)
        self._tasks.extend(ordered_tasks)

    def try_fail_unplanned_task(self, task_id: str) -> Task | None:
        """Fails the task if none of its parts is new and returns it; None for the goal and for a task with a new part."""
        if task_id == GOAL_ID:
            return None
        new_parts = [task for task in self._tasks if task.parent_id == task_id and task.status == TaskStatus.NEW]
        if new_parts:
            return None
        for task in self._tasks:
            if task.id == task_id:
                task.status = TaskStatus.FAILED
                return task
        raise LookupError(f"there is no task {task_id}")
