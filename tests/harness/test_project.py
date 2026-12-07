import pathlib
import tempfile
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

    async def test_tasks_gives_the_tasks_nobody_has_taken_oldest_first(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")
        await task_project.add_task(role="planner", description="Review the routing.")
        await task_project.add_task(role="worker", description="Route the cable tray.")
        task_project.try_take_task("worker")

        tasks = await task_project.tasks()

        descriptions = [task.description for task in tasks]
        self.assertEqual(descriptions, ["Review the routing.", "Route the cable tray."])

    async def test_tasks_gives_a_list_the_caller_can_change_without_changing_the_project(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")
        tasks = await task_project.tasks()

        tasks.clear()

        has_tasks = task_project.has_tasks()
        self.assertTrue(has_tasks)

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

    def test_serialize_creates_the_folder_and_writes_the_goal_into_it(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        with tempfile.TemporaryDirectory() as temporary_folder:
            temporary_path = pathlib.Path(temporary_folder)
            folder = temporary_path / "runs" / "project"

            task_project.serialize(folder)

            goal_path = folder / "goal.txt"
            goal = goal_path.read_text()
        self.assertEqual(goal, "Route the cable tray.")

    async def test_serialize_writes_the_tasks_nobody_has_taken_oldest_first(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")
        await task_project.add_task(role="planner", description="Review the routing.")
        with tempfile.TemporaryDirectory() as temporary_folder:
            folder = pathlib.Path(temporary_folder)

            task_project.serialize(folder)

            tasks_path = folder / "tasks.txt"
            tasks = tasks_path.read_text()
        self.assertRegex(
            tasks,
            r"^id: [0-9a-f-]{36}; assignee: worker; description: Read the drawing sheets\.\n"
            r"\n"
            r"id: [0-9a-f-]{36}; assignee: planner; description: Review the routing\.$",
        )

    async def test_serialize_writes_the_scratchpad(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.append_note("Rows run east to west.")
        await task_project.append_note("The tray is 600 mm wide.")
        with tempfile.TemporaryDirectory() as temporary_folder:
            folder = pathlib.Path(temporary_folder)

            task_project.serialize(folder)

            scratchpad_path = folder / "scratchpad.txt"
            scratchpad = scratchpad_path.read_text()
        self.assertEqual(scratchpad, "Rows run east to west.\n\nThe tray is 600 mm wide.")

    async def test_serialize_writes_the_summary_of_a_finished_project(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.finish("The model is at output/model.ifc.")
        with tempfile.TemporaryDirectory() as temporary_folder:
            folder = pathlib.Path(temporary_folder)

            task_project.serialize(folder)

            summary_path = folder / "summary.txt"
            summary = summary_path.read_text()
        self.assertEqual(summary, "The model is at output/model.ifc.")

    def test_serialize_writes_no_summary_before_the_project_is_finished(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        with tempfile.TemporaryDirectory() as temporary_folder:
            folder = pathlib.Path(temporary_folder)

            task_project.serialize(folder)

            summary_path = folder / "summary.txt"
            summary_exists = summary_path.exists()
        self.assertFalse(summary_exists)

    async def test_serialize_again_replaces_what_it_wrote_before(self):
        task_project = project.Project(goal="Route the cable tray.", roles=["planner", "worker"])
        await task_project.add_task(role="worker", description="Read the drawing sheets.")
        with tempfile.TemporaryDirectory() as temporary_folder:
            folder = pathlib.Path(temporary_folder)
            task_project.serialize(folder)
            task_project.try_take_task("worker")

            task_project.serialize(folder)

            tasks_path = folder / "tasks.txt"
            tasks = tasks_path.read_text()
        self.assertEqual(tasks, "")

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
