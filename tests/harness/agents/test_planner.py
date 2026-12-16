import unittest

from harness.agents import planner
from harness import project


class PlanTests(unittest.TestCase):

    def test_finds_no_errors_in_a_connected_plan(self):
        tasks = [
            project.Task(
                id="a", description="read", assignee="worker", parent_id="goal",
                prerequisites=[], expected_outcomes=["circuits"],
            ),
            project.Task(
                id="b", description="size", assignee="worker", parent_id="goal",
                prerequisites=["circuits"], expected_outcomes=["sizes"],
            ),
            project.Task(
                id="c", description="route", assignee="worker", parent_id="goal",
                prerequisites=["circuits", "sizes"], expected_outcomes=["route"],
            ),
        ]

        linearized_tasks = planner._linearize(tasks, tasks[0])
        errors = planner._check_errors(linearized_tasks, tasks)

        self.assertEqual(errors, [])

    def test_finds_a_prerequisite_no_task_produces(self):
        tasks = [
            project.Task(
                id="a", description="read", assignee="worker", parent_id="goal",
                prerequisites=[], expected_outcomes=["circuits"],
            ),
            project.Task(
                id="b", description="route", assignee="worker", parent_id="goal",
                prerequisites=["circuits", "loads"], expected_outcomes=["route"],
            ),
        ]

        linearized_tasks = planner._linearize(tasks, tasks[0])
        errors = planner._check_errors(linearized_tasks, tasks)

        self.assertEqual(errors, ["unconnected prerequisite: no task produces 'loads', which task b needs"])

    def test_finds_an_outcome_no_task_needs(self):
        tasks = [
            project.Task(
                id="a", description="read", assignee="worker", parent_id="goal",
                prerequisites=[], expected_outcomes=["circuits", "photos"],
            ),
            project.Task(
                id="b", description="route", assignee="worker", parent_id="goal",
                prerequisites=["circuits"], expected_outcomes=["route"],
            ),
        ]

        linearized_tasks = planner._linearize(tasks, tasks[0])
        errors = planner._check_errors(linearized_tasks, tasks)

        self.assertEqual(errors, ["obsolete outcome: no task needs task a's 'photos'"])

    def test_finds_islands_of_tasks(self):
        tasks = [
            project.Task(
                id="a", description="read", assignee="worker", parent_id="goal",
                prerequisites=[], expected_outcomes=["circuits"],
            ),
            project.Task(
                id="x", description="photograph", assignee="worker", parent_id="goal",
                prerequisites=[], expected_outcomes=["photos"],
            ),
            project.Task(
                id="b", description="route", assignee="worker", parent_id="goal",
                prerequisites=["circuits"], expected_outcomes=["route"],
            ),
            project.Task(
                id="y", description="label", assignee="worker", parent_id="goal",
                prerequisites=["photos"], expected_outcomes=["labels"],
            ),
        ]

        linearized_tasks = planner._linearize(tasks, tasks[0])
        errors = planner._check_errors(linearized_tasks, tasks)

        self.assertEqual(errors, ["unreachable tasks: the walk from task a never reaches tasks x, y"])

    def test_finds_tasks_that_need_each_others_outcomes(self):
        tasks = [
            project.Task(
                id="e", description="read", assignee="worker", parent_id="goal",
                prerequisites=[], expected_outcomes=["circuits"],
            ),
            project.Task(
                id="a", description="size", assignee="worker", parent_id="goal",
                prerequisites=["circuits", "route"], expected_outcomes=["sizes"],
            ),
            project.Task(
                id="b", description="route", assignee="worker", parent_id="goal",
                prerequisites=["sizes"], expected_outcomes=["route"],
            ),
        ]

        linearized_tasks = planner._linearize(tasks, tasks[0])
        errors = planner._check_errors(linearized_tasks, tasks)

        self.assertEqual(errors, ["unreachable tasks: the walk from task e never reaches tasks a, b"])

    def test_linearize_puts_each_task_after_the_tasks_whose_outcomes_it_needs(self):
        tasks = [
            project.Task(
                id="c", description="route", assignee="worker", parent_id="goal",
                prerequisites=["circuits", "sizes"], expected_outcomes=["route"],
            ),
            project.Task(
                id="b", description="size", assignee="worker", parent_id="goal",
                prerequisites=["circuits"], expected_outcomes=["sizes"],
            ),
            project.Task(
                id="a", description="read", assignee="worker", parent_id="goal",
                prerequisites=[], expected_outcomes=["circuits"],
            ),
        ]

        linear_order = planner._linearize(tasks, tasks[2])

        linear_ids = [task.id for task in linear_order]
        self.assertEqual(linear_ids, ["a", "b", "c"])


if __name__ == "__main__":
    unittest.main()
