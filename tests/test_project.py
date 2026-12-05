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

    def test_starts_without_tasks(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])

        has_tasks = task_project.has_tasks()

        self.assertFalse(has_tasks)

    async def test_add_task_adds_a_task_for_the_role(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])

        await task_project.add_task(role="worker", description="Read the drawing sheets.")

        has_tasks = task_project.has_tasks()
        task = task_project.try_take_task("worker")
        self.assertTrue(has_tasks)
        self.assertEqual(task.assignee, "worker")
        self.assertEqual(task.description, "Read the drawing sheets.")

    async def test_add_task_gives_every_task_an_id_of_its_own(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")

        await task_project.add_task(role="worker", description="Route the cable tray.")

        first_task = task_project.try_take_task("worker")
        second_task = task_project.try_take_task("worker")
        self.assertNotEqual(first_task.id, second_task.id)

    async def test_add_task_raises_for_a_role_no_agent_has(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])

        with self.assertRaises(KeyError):
            await task_project.add_task(role="electrician", description="Wire the busway.")

        has_tasks = task_project.has_tasks()
        self.assertFalse(has_tasks)

    async def test_del_task_raises_for_an_id_no_task_has(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")

        with self.assertRaises(LookupError):
            await task_project.del_task("an id no task has")

        has_tasks = task_project.has_tasks()
        self.assertTrue(has_tasks)

    async def test_try_take_task_removes_and_returns_the_oldest_task_of_the_role(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="planner", description="Plan the work.")
        await task_project.add_task(role="worker", description="Read the drawing sheets.")
        await task_project.add_task(role="worker", description="Route the cable tray.")

        first_taken = task_project.try_take_task("worker")
        second_taken = task_project.try_take_task("worker")

        has_tasks = task_project.has_tasks()
        self.assertEqual(first_taken.description, "Read the drawing sheets.")
        self.assertEqual(second_taken.description, "Route the cable tray.")
        self.assertTrue(has_tasks)

    async def test_try_take_task_returns_none_when_the_role_has_no_task(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")

        taken = task_project.try_take_task("planner")

        has_tasks = task_project.has_tasks()
        self.assertIsNone(taken)
        self.assertTrue(has_tasks)

    async def test_serialize_gives_the_goal_how_it_ended_the_tasks_and_the_scratchpad(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.append_note("Rows run east to west.")
        await task_project.finish("The model is at output/model.ifc.")

        serialized = task_project.serialize()

        self.assertEqual(
            serialized,
            "The goal:\n"
            "Route the cable tray.\n"
            "\n"
            "Summary:\n"
            "The model is at output/model.ifc.\n"
            "\n"
            "Tasks:\n"
            "[]\n"
            "\n"
            "Scratchpad:\n"
            "Rows run east to west.\n",
        )

    async def test_serialize_lists_the_tasks_nobody_has_taken(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Route the busway.")

        serialized = task_project.serialize()

        self.assertIn("; assignee: worker; description: Route the busway.]\n", serialized)

    def test_is_not_finished_at_first(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])

        self.assertFalse(task_project.finished)
        self.assertIsNone(task_project.summary)

    async def test_finish_keeps_the_summary_and_drops_the_tasks(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Route the busway.")

        await task_project.finish("The model is at output/model.ifc.")

        has_tasks = task_project.has_tasks()
        self.assertTrue(task_project.finished)
        self.assertEqual(task_project.summary, "The model is at output/model.ifc.")
        self.assertFalse(has_tasks)


if __name__ == "__main__":
    unittest.main()
