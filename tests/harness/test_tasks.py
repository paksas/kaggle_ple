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


class TaskDiffTests(unittest.TestCase):

    def test_add_task_diff_connects_the_task_to_its_producers_and_consumers(self):
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=["circuits"],
        )
        task_c = tasks.Task(
            id="c", description="route", assignee="worker",
            prerequisites=["sizes"], expected_outcomes=["route"],
        )
        task_tree = tasks.TaskTree([task_a, task_c])
        task_b = tasks.Task(
            id="b", description="size", assignee="worker",
            prerequisites=["circuits"], expected_outcomes=["sizes"],
        )
        add_diff = tasks.AddTaskDiff(task_b)

        add_diff.apply(task_tree)

        self.assertEqual(task_tree.edges, [("a", "b"), ("b", "c")])

    def test_del_task_diff_removes_the_task_and_its_edges(self):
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
            prerequisites=["sizes"], expected_outcomes=["route"],
        )
        task_tree = tasks.TaskTree.build([task_a, task_b, task_c])
        del_diff = tasks.DelTaskDiff("b")

        del_diff.apply(task_tree)

        self.assertEqual(task_tree.tasks, [task_a, task_c])
        self.assertEqual(task_tree.edges, [])

    def test_change_task_diff_reconnects_the_task_by_its_new_prerequisites(self):
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=["circuits"],
        )
        task_x = tasks.Task(
            id="x", description="photograph", assignee="worker",
            prerequisites=[], expected_outcomes=["photos"],
        )
        task_b = tasks.Task(
            id="b", description="size", assignee="worker",
            prerequisites=["circuits"], expected_outcomes=["sizes"],
        )
        task_tree = tasks.TaskTree.build([task_a, task_x, task_b])
        changed_task_b = tasks.Task(
            id="b", description="label", assignee="worker",
            prerequisites=["photos"], expected_outcomes=["labels"],
        )
        change_diff = tasks.ChangeTaskDiff(changed_task_b)

        change_diff.apply(task_tree)

        self.assertEqual(task_tree.edges, [("x", "b")])


class TaskTreeSerializeTests(unittest.TestCase):

    def test_deserialize_makes_an_empty_tree_from_what_serialize_wrote_for_one(self):
        empty_tree = tasks.TaskTree([])
        tree_text = empty_tree.serialize()

        loaded_tree = tasks.TaskTree.deserialize(tree_text)

        self.assertEqual(loaded_tree.tasks, [])


if __name__ == "__main__":
    unittest.main()
