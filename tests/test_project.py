import unittest

from harness import project


class ProjectTests(unittest.IsolatedAsyncioTestCase):

    def test_keeps_the_goal(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])

        self.assertEqual(task_project.goal, "Route the cable tray.")

    async def test_scratchpad_starts_empty(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])

        scratchpad = await task_project.scratchpad()

        self.assertEqual(scratchpad, "")

    async def test_append_note_puts_the_note_last_on_the_scratchpad(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.append_note("Rows run east to west.")

        await task_project.append_note("The tray enters through the north wall.")

        scratchpad = await task_project.scratchpad()
        self.assertEqual(scratchpad, "Rows run east to west.\n\nThe tray enters through the north wall.")

    def test_starts_without_open_tasks(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])

        open_tasks = task_project.open_tasks()
        has_tasks = task_project.has_tasks()

        self.assertEqual(open_tasks, "(no open tasks)")
        self.assertFalse(has_tasks)

    async def test_add_task_puts_the_task_last_and_returns_the_open_tasks(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="planner", description="Plan the work.")

        returned = await task_project.add_task(role="worker", description="Read the drawing sheets.")

        open_tasks = task_project.open_tasks()
        has_tasks = task_project.has_tasks()
        self.assertEqual(open_tasks, "0. [planner] Plan the work.\n1. [worker] Read the drawing sheets.")
        self.assertEqual(returned, open_tasks)
        self.assertTrue(has_tasks)

    async def test_add_task_refuses_a_role_no_agent_has(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])

        returned = await task_project.add_task(role="electrician", description="Wire the busway.")

        has_tasks = task_project.has_tasks()
        self.assertEqual(returned, "error: no agent has the role electrician; the roles are: planner, worker")
        self.assertFalse(has_tasks)

    async def test_del_task_removes_the_task_with_that_number_and_returns_the_open_tasks(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")
        await task_project.add_task(role="worker", description="Route the cable tray.")
        await task_project.add_task(role="worker", description="Route the busway.")

        returned = await task_project.del_task(1)

        open_tasks = task_project.open_tasks()
        self.assertEqual(open_tasks, "0. [worker] Read the drawing sheets.\n1. [worker] Route the busway.")
        self.assertEqual(returned, open_tasks)

    async def test_del_task_refuses_a_number_no_task_has(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")

        returned = await task_project.del_task(1)

        open_tasks = task_project.open_tasks()
        self.assertEqual(returned, "error: there is no task 1")
        self.assertEqual(open_tasks, "0. [worker] Read the drawing sheets.")

    async def test_has_task_tells_whether_a_task_is_addressed_to_the_role(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")

        worker_has_task = task_project.has_task("worker")
        planner_has_task = task_project.has_task("planner")

        self.assertTrue(worker_has_task)
        self.assertFalse(planner_has_task)

    async def test_take_task_removes_and_returns_the_oldest_task_of_the_role(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="planner", description="Plan the work.")
        await task_project.add_task(role="worker", description="Read the drawing sheets.")
        await task_project.add_task(role="worker", description="Route the cable tray.")

        taken = task_project.take_task("worker")

        open_tasks = task_project.open_tasks()
        self.assertEqual(taken, "Read the drawing sheets.")
        self.assertEqual(open_tasks, "0. [planner] Plan the work.\n1. [worker] Route the cable tray.")

    def test_is_not_finished_at_first(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])

        self.assertFalse(task_project.finished)
        self.assertEqual(task_project.summary, "")

    async def test_finish_keeps_the_summary_and_closes_the_open_tasks(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Route the busway.")

        await task_project.finish("The model is at output/model.ifc.")

        has_tasks = task_project.has_tasks()
        self.assertTrue(task_project.finished)
        self.assertEqual(task_project.summary, "The model is at output/model.ifc.")
        self.assertFalse(has_tasks)


if __name__ == "__main__":
    unittest.main()
