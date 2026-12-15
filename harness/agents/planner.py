import collections
import logging

from harness import agent
from harness import project
from harness import prompts
from harness import session_timer


def _linearize(tasks: list[project.Task], start_task: project.Task) -> list[project.Task]:
    def build_connectivity_matrix(nodes: list[project.Task]) -> dict[str, dict[str, bool]]:
        connectivity_matrix = {start_node.id: {end_node.id: False for end_node in nodes} for start_node in nodes}
        for start_node in nodes:
            for end_node in nodes:
                for edge in start_node.expected_outcomes:
                    if edge in end_node.prerequisites:
                        connectivity_matrix[start_node.id][end_node.id] = True
        return connectivity_matrix

    connectivity_matrix = build_connectivity_matrix(tasks)

    task_by_node_id = {task.id: task for task in tasks}

    closed_nodes: list[project.Task] = []
    def is_closed(node_id: str) -> bool:
        return any(node_id == node.id for node in closed_nodes)

    open_nodes = collections.deque([start_task])
    def is_open(node_id: str) -> bool:
        return any(node_id == node.id for node in open_nodes)

    def are_all_start_nodes_closed(node_id: str) -> bool:
        return all(
            is_closed(start_node_id)
            for start_node_id in connectivity_matrix
            if connectivity_matrix[start_node_id][node_id]
        )

    while open_nodes:
        current_node = open_nodes.popleft()
        closed_nodes.append(current_node)

        for end_node_id in connectivity_matrix[current_node.id]:
            if (
                connectivity_matrix[current_node.id][end_node_id]
                and not is_closed(end_node_id)
                and not is_open(end_node_id)
                and are_all_start_nodes_closed(end_node_id)
            ):
                open_nodes.append(task_by_node_id[end_node_id])
                
    return closed_nodes


def _check_errors(linearized_tasks: list[project.Task], all_tasks: list[project.Task]) -> list[str]:
    errors: list[str] = []

    produced_edges: set[str] = {edge for task in all_tasks for edge in task.expected_outcomes}
    needed_edges: set[str] = {edge for task in all_tasks for edge in task.prerequisites}

    for task in all_tasks:
        for edge in task.prerequisites:
            if edge not in produced_edges:
                errors.append(f"unconnected prerequisite: no task produces '{edge}', which task {task.id} needs")

    for task in all_tasks:
        is_end_task = not any(edge in needed_edges for edge in task.expected_outcomes)
        if not is_end_task:
            for edge in task.expected_outcomes:
                if edge not in needed_edges:
                    errors.append(f"obsolete outcome: no task needs task {task.id}'s '{edge}'")

    missing_tasks: list[project.Task] = [task for task in all_tasks if task not in linearized_tasks]
    if missing_tasks:
        start_task = linearized_tasks[0]
        missing_ids = ", ".join(task.id for task in missing_tasks)
        errors.append(f"unreachable tasks: the walk from task {start_task.id} never reaches tasks {missing_ids}")

    return errors


async def plan(
    planner: agent.Agent,
    planning: str,
    task_project: project.Project,
    timer: session_timer.Timer,
    log: logging.Logger,
) -> None:
    """Has the planner add tasks until each plan it adds holds together, and puts each plan in the order to do it."""
    planner_task = planning
    while timer.has_time_left():
        tasks_before = await task_project.tasks()
        await planner.step(task=planner_task, proj=task_project, timer=timer, log=log)
        all_tasks = await task_project.tasks()
        added_tasks = [task for task in all_tasks if task not in tasks_before]

        planned_parent_ids: list[str] = []
        for added_task in added_tasks:
            if added_task.parent_id not in planned_parent_ids:
                planned_parent_ids.append(added_task.parent_id)

        deleted_tasks: list[project.Task] = []
        errors: list[str] = []
        for parent_id in planned_parent_ids:
            plan_tasks = [
                task for task in all_tasks
                if task.parent_id == parent_id and task.status != project.TaskStatus.FAILED
            ]
            first_tasks = [task for task in plan_tasks if not task.prerequisites]
            start_task = first_tasks[0] if first_tasks else plan_tasks[0]
            linearized_tasks = _linearize(plan_tasks, start_task)
            plan_errors = _check_errors(linearized_tasks, plan_tasks)
            if plan_errors:
                new_tasks = [task for task in plan_tasks if task.status == project.TaskStatus.NEW]
                deleted_tasks.extend(new_tasks)
                errors.extend(plan_errors)
                task_project.drop_new_parts(parent_id)
            else:
                task_project.order_tasks(linearized_tasks)

        if not errors:
            return
        deleted_lines = [task.serialize() for task in deleted_tasks]
        error_lines = [f"- {error}" for error in errors]
        deleted_text = "\n".join(deleted_lines)
        errors_text = "\n".join(error_lines)
        planner_task = prompts.FIX_PLAN.format(tasks=deleted_text, errors=errors_text)

