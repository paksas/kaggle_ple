import abc
import ast
import collections
import dataclasses
import enum
import re


class TaskStatus(enum.Enum):
    NEW = "new"
    OPEN = "open"
    CLOSED = "closed"
    FAILED = "failed"
    DROPPED = "dropped"


@dataclasses.dataclass
class Task:
    id: str
    description: str
    assignee: str
    prerequisites: list[str]
    expected_outcomes: list[str]
    status: TaskStatus = TaskStatus.NEW
    error: str = ""

    def copy_from(self, lhs: 'Task') -> None:
        self.description = lhs.description
        self.assignee = lhs.assignee
        self.prerequisites = list(lhs.prerequisites)
        self.expected_outcomes = list(lhs.expected_outcomes)
        self.status = lhs.status
        self.error = lhs.error
  
    @property
    def is_finished(self) -> bool:
        return self.status in (TaskStatus.CLOSED, TaskStatus.FAILED)

    def serialize(self) -> str:
        """This task's text."""
        task_text = (
            f"id: {self.id}; assignee: {self.assignee}; "
            f"status: {self.status.value}; description: {self.description}"
            f"; prerequisites: {self.prerequisites}; expected_outcomes: {self.expected_outcomes}"
        )
        return task_text

    @classmethod
    def deserialize(cls, task_text: str) -> 'Task':
        """Makes the task that serialize wrote."""
        task_format = (
            r"id: ([^;]+); assignee: ([^;]+); status: ([^;]+); description: (.*)"
            r"; prerequisites: (\[.*\]); expected_outcomes: (\[.*\])"
        )
        fields = re.fullmatch(task_format, task_text, flags=re.DOTALL)
        if fields is None:
            raise ValueError(f"this is not a task that serialize wrote: {task_text}")
        task_id, assignee, status_text, description, prerequisites_text, outcomes_text = fields.groups()
        # serialize writes the lists as Python writes them.
        prerequisites = ast.literal_eval(prerequisites_text)
        expected_outcomes = ast.literal_eval(outcomes_text)
        status = TaskStatus(status_text)
        task = cls(
            id=task_id,
            description=description,
            assignee=assignee,
            prerequisites=prerequisites,
            expected_outcomes=expected_outcomes,
            status=status,
        )
        return task


def match_outcome_prerequisite(outcome: str, prereq: str) -> bool:
    # TODO: maybe we need somethign more sophisticated
    return outcome == prereq


class TaskTree:

    def __init__(self, tasks: list[Task]) -> None:
        self._tasks: list[Task] = tasks
        self._task_id_to_task: dict[str, Task] = {t.id: t for t in tasks}
        self._edges: dict[str, list[str]] = collections.defaultdict(list)

    @property
    def tasks(self) -> list[Task]:
        return self._tasks

    @property
    def edges(self) -> list[tuple[str, str]]:
        edge_pairs: list[tuple[str, str]] = [
            (source_id, target_id)
            for source_id, target_ids in self._edges.items()
            for target_id in target_ids
        ]
        return edge_pairs

    def find_by_id(self, task_id: str) -> Task | None:
        return self._task_id_to_task.get(task_id, None)

    def add_node(self, task: Task) -> None:
        if task.id in self._task_id_to_task:
            raise KeyError(f"Task id={task.id} already exists")
    
        self._tasks.append(task)
        self._task_id_to_task[task.id] = task

    def del_node(self, task_id: str) -> None:
        if task_id not in self._task_id_to_task:
            return
    
        for task_idx, task in enumerate(self._tasks):
            if task.id == task_id:
                self._tasks.pop(task_idx)
                break
        self._task_id_to_task.pop(task_id)
        self.disconnect_node(task_id)

    def disconnect_node(self, task_id: str) -> None:
        self._edges.pop(task_id, None)
        for target_ids in self._edges.values():
            if task_id in target_ids:
                target_ids.remove(task_id)

    def connect_nodes(self, source: Task, target: Task) -> None:
        if source.id not in self._task_id_to_task:
            raise KeyError(f"Task id={source.id} doesn't exist")
        if target.id not in self._task_id_to_task:
            raise KeyError(f"Task id={target.id} doesn't exist")
        if source.id in self._edges and target.id in self._edges[source.id]:
            return

        self._edges[source.id].append(target.id)

    def find_matching_outcomes(self, task_with_prerequisites: Task) -> list[Task]:
        unique_task_ids: set[str] = set()
        for prereq in task_with_prerequisites.prerequisites:
            for outcome_task in self._tasks:
                for outcome in outcome_task.expected_outcomes:
                    if match_outcome_prerequisite(outcome, prereq):
                        unique_task_ids.add(outcome_task.id)

        return [self._task_id_to_task[tid] for tid in unique_task_ids]

    def find_matching_prerequisites(self, task_with_outcomes: Task) -> list[Task]:
        unique_task_ids: set[str] = set()
        for outcome in task_with_outcomes.expected_outcomes:
            for prerequisite_task in self._tasks:
                for prereq in prerequisite_task.prerequisites:
                    if match_outcome_prerequisite(outcome, prereq):
                        unique_task_ids.add(prerequisite_task.id)

        return [self._task_id_to_task[tid] for tid in unique_task_ids]

    @classmethod
    def build(cls, tasks: list[Task]) -> 'TaskTree':
        task_tree = cls(tasks)
        for task in tasks:
            producer_tasks = task_tree.find_matching_outcomes(task)
            for producer_task in producer_tasks:
                task_tree.connect_nodes(producer_task, task)
        return task_tree

    def check(self) -> list[str]:
        errors: list[str] = []

        produced_edges: set[str] = {edge for task in self._tasks for edge in task.expected_outcomes}
        needed_edges: set[str] = {edge for task in self._tasks for edge in task.prerequisites}

        for task in self._tasks:
            for edge in task.prerequisites:
                if edge not in produced_edges:
                    errors.append(f"unconnected prerequisite: no task produces '{edge}', which task {task.id} needs")

        for task in self._tasks:
            is_end_task = not any(edge in needed_edges for edge in task.expected_outcomes)
            if not is_end_task:
                for edge in task.expected_outcomes:
                    if edge not in needed_edges:
                        errors.append(f"obsolete outcome: no task needs task {task.id}'s '{edge}'")

        closed_nodes: list[Task] = []
        def is_closed(node_id: str) -> bool:
            return any(node_id == node.id for node in closed_nodes)

        first_nodes: list[Task] = [task for task in self._tasks if not task.prerequisites]
        open_nodes: collections.deque[Task] = collections.deque(first_nodes)
        def is_open(node_id: str) -> bool:
            return any(node_id == node.id for node in open_nodes)

        def are_all_start_nodes_closed(node_id: str) -> bool:
            return all(
                is_closed(start_node_id)
                for start_node_id in self._edges
                if node_id in self._edges[start_node_id]
            )

        while open_nodes:
            current_node = open_nodes.popleft()
            closed_nodes.append(current_node)

            # Indexing the defaultdict would add an entry, and a check leaves the tree as it is.
            end_node_ids: list[str] = self._edges.get(current_node.id, [])
            for end_node_id in end_node_ids:
                if (
                    not is_closed(end_node_id)
                    and not is_open(end_node_id)
                    and are_all_start_nodes_closed(end_node_id)
                ):
                    end_node = self._task_id_to_task[end_node_id]
                    open_nodes.append(end_node)

        missing_tasks: list[Task] = [task for task in self._tasks if not is_closed(task.id)]
        if missing_tasks:
            missing_ids = ", ".join(task.id for task in missing_tasks)
            errors.append(f"unreachable tasks: the walk from the tasks without prerequisites never reaches tasks {missing_ids}")

        return errors

    def serialize(self) -> str:
        """The texts of this tree's tasks followed by the texts of its edges."""
        task_texts = [task.serialize() for task in self._tasks]
        edge_texts = [
            f"edge: {start_node_id} -> {end_node_id}"
            for start_node_id, end_node_ids in self._edges.items()
            for end_node_id in end_node_ids
        ]
        tree_item_texts = [*task_texts, *edge_texts]
        tree_text = "\n\n".join(tree_item_texts)
        return tree_text

    @classmethod
    def deserialize(cls, tree_text: str) -> 'TaskTree':
        """Makes the tree that serialize wrote."""
        if not tree_text:
            empty_tree = cls([])
            return empty_tree
        tasks_text, *edge_texts = re.split(r"\n\n(?=edge: )", tree_text)
        # A task's text starts a line with its id; its description can hold empty lines.
        task_texts = re.split(r"\n\n(?=id: [^;]+; assignee: )", tasks_text)
        tasks = [Task.deserialize(task_text) for task_text in task_texts]
        task_tree = cls(tasks)
        for edge_text in edge_texts:
            edge_fields = re.fullmatch(r"edge: (.+) -> (.+)", edge_text)
            if edge_fields is None:
                raise ValueError(f"this is not an edge that serialize wrote: {edge_text}")
            start_node_id, end_node_id = edge_fields.groups()
            start_node = task_tree._task_id_to_task[start_node_id]
            end_node = task_tree._task_id_to_task[end_node_id]
            task_tree.connect_nodes(start_node, end_node)
        return task_tree



def _connect_with_matching_tasks(tree: TaskTree, task: Task) -> None:
    producer_tasks = tree.find_matching_outcomes(task)
    for producer_task in producer_tasks:
        tree.connect_nodes(producer_task, task)

    consumer_tasks = tree.find_matching_prerequisites(task)
    for consumer_task in consumer_tasks:
        tree.connect_nodes(task, consumer_task)


class TaskDiff(abc.ABC):

    @abc.abstractmethod
    def apply(self, tree: TaskTree) -> None:
        pass


class AddTaskDiff(TaskDiff):

    def __init__(self, task_to_add: Task) -> None:
        self._task_to_add = task_to_add

    def apply(self, tree: TaskTree) -> None:
        tree.add_node(self._task_to_add)
        _connect_with_matching_tasks(tree, self._task_to_add)


class DelTaskDiff(TaskDiff):

    def __init__(self, task_id_to_remove: str) -> None:
        self._task_id_to_remove = task_id_to_remove

    def apply(self, tree: TaskTree) -> None:
        tree.del_node(self._task_id_to_remove)
        

class ChangeTaskDiff(TaskDiff):

    def __init__(self, changed_task: Task) -> None:
        # the id has to match the ID of one of the existing tasks
        self._changed_task = changed_task

    def apply(self, tree: TaskTree) -> None:
        existing_task = tree.find_by_id(self._changed_task.id)
        if existing_task is None:
            raise KeyError(f"Task id={self._changed_task.id} doesn't exist")

        tree.disconnect_node(existing_task.id)
        existing_task.copy_from(self._changed_task)
        _connect_with_matching_tasks(tree, existing_task)