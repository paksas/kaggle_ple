import unittest

from harness import tasks


class TaskTreeCheckTests(unittest.TestCase):

    def test_finds_no_errors_in_a_connected_plan(self):
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=["circuits"],
        )
        task_b = tasks.Task(
            id="b", description="size", assignee="worker",
            prerequisites=["circuits"], expected_outcomes=["sizes"],
        )
        task_c = tasks.Task(
            id="c", description="route", assignee="worker",
            prerequisites=["circuits", "sizes"], expected_outcomes=["route"],
        )
        task_tree = tasks.TaskTree.build([task_a, task_b, task_c])

        errors = task_tree.check()

        self.assertEqual(errors, [])

    def test_finds_a_prerequisite_no_task_produces(self):
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=["circuits"],
        )
        task_b = tasks.Task(
            id="b", description="route", assignee="worker",
            prerequisites=["circuits", "loads"], expected_outcomes=["route"],
        )
        task_tree = tasks.TaskTree.build([task_a, task_b])

        errors = task_tree.check()

        self.assertEqual(errors, ["unconnected prerequisite: no task produces 'loads', which task b needs"])

    def test_finds_an_outcome_no_task_needs(self):
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=["circuits", "photos"],
        )
        task_b = tasks.Task(
            id="b", description="route", assignee="worker",
            prerequisites=["circuits"], expected_outcomes=["route"],
        )
        task_tree = tasks.TaskTree.build([task_a, task_b])

        errors = task_tree.check()

        self.assertEqual(errors, ["obsolete outcome: no task needs task a's 'photos'"])

    def test_finds_tasks_that_need_each_others_outcomes(self):
        task_e = tasks.Task(
            id="e", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=["circuits"],
        )
        task_a = tasks.Task(
            id="a", description="size", assignee="worker",
            prerequisites=["circuits", "route"], expected_outcomes=["sizes"],
        )
        task_b = tasks.Task(
            id="b", description="route", assignee="worker",
            prerequisites=["sizes"], expected_outcomes=["route"],
        )
        task_tree = tasks.TaskTree.build([task_e, task_a, task_b])

        errors = task_tree.check()

        self.assertEqual(errors, ["unreachable tasks: the walk from the tasks without prerequisites never reaches tasks a, b"])


class TaskTreeSerializeTests(unittest.TestCase):

    def test_deserialize_makes_an_empty_tree_from_what_serialize_wrote_for_one(self):
        empty_tree = tasks.TaskTree([])
        tree_text = empty_tree.serialize()

        loaded_tree = tasks.TaskTree.deserialize(tree_text)

        self.assertEqual(loaded_tree.tasks, [])


if __name__ == "__main__":
    unittest.main()
