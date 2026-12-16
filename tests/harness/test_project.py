import os
import pathlib
import tempfile
import unittest

from harness import logger
from harness import project


class ProjectTests(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        # The project is saved in the log folder, which is under the folder the test works in.
        self._folder_before = os.getcwd()
        self._working_folder = tempfile.TemporaryDirectory()
        os.chdir(self._working_folder.name)
        logger.set_log_folder("cable-tray")

    def tearDown(self):
        logger.set_log_folder(None)
        os.chdir(self._folder_before)
        self._working_folder.cleanup()

    def test_keeps_the_goal(self):
        task_project = project.Project(goal="Route the cable tray.")

        self.assertEqual(task_project.goal, "Route the cable tray.")

    async def test_scratchpad_starts_empty(self):
        task_project = project.Project(goal="Route the cable tray.")

        scratchpad = await task_project.scratchpad()

        self.assertEqual(scratchpad, "")

    async def test_append_note_puts_the_note_last_on_the_scratchpad(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.append_note("Rows run east to west.")

        await task_project.append_note("The tray enters through the north wall.")

        scratchpad = await task_project.scratchpad()
        self.assertEqual(scratchpad, "Rows run east to west.\n\nThe tray enters through the north wall.")

    def test_starts_without_tasks(self):
        task_project = project.Project(goal="Route the cable tray.")

        has_tasks = task_project.has_tasks()

        self.assertFalse(has_tasks)

    async def test_tasks_gives_all_tasks_oldest_first(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )
        await task_project.add_task(
            role="planner",
            description="Review the routing.",
            prerequisites=[],
            expected_outcomes=[],
        )
        await task_project.add_task(
            role="worker",
            description="Route the cable tray.",
            prerequisites=[],
            expected_outcomes=[],
        )
        task_project.try_take_task("worker")

        tasks = await task_project.tasks()

        descriptions = [task.description for task in tasks]
        self.assertEqual(
            descriptions,
            ["Read the drawing sheets.", "Review the routing.", "Route the cable tray."],
        )

    async def test_tasks_gives_a_list_the_caller_can_change_without_changing_the_project(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )
        tasks = await task_project.tasks()

        tasks.clear()

        has_tasks = task_project.has_tasks()
        self.assertTrue(has_tasks)

    async def test_add_task_adds_a_task_for_the_role(self):
        task_project = project.Project(goal="Route the cable tray.")

        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )

        has_tasks = task_project.has_tasks()
        task = task_project.try_take_task("worker")
        self.assertTrue(has_tasks)
        self.assertEqual(task.assignee, "worker")
        self.assertEqual(task.description, "Read the drawing sheets.")

    async def test_add_task_gives_every_task_an_id_of_its_own(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )

        await task_project.add_task(
            role="worker",
            description="Route the cable tray.",
            prerequisites=[],
            expected_outcomes=[],
        )

        first_task = task_project.try_take_task("worker")
        second_task = task_project.try_take_task("worker")
        self.assertNotEqual(first_task.id, second_task.id)

    async def test_close_task_raises_for_an_id_no_task_has(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )

        with self.assertRaises(LookupError):
            await task_project.close_task("an id no task has")

        tasks = await task_project.tasks()
        self.assertEqual(tasks[0].status, project.TaskStatus.NEW)

    async def test_try_take_task_removes_and_returns_the_oldest_task_of_the_role(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="planner", description="Plan the work.", prerequisites=[], expected_outcomes=[]
        )
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )
        await task_project.add_task(
            role="worker",
            description="Route the cable tray.",
            prerequisites=[],
            expected_outcomes=[],
        )

        first_taken = task_project.try_take_task("worker")
        second_taken = task_project.try_take_task("worker")

        has_tasks = task_project.has_tasks()
        self.assertEqual(first_taken.description, "Read the drawing sheets.")
        self.assertEqual(second_taken.description, "Route the cable tray.")
        self.assertTrue(has_tasks)

    async def test_try_take_task_returns_none_when_the_role_has_no_task(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )

        taken = task_project.try_take_task("planner")

        has_tasks = task_project.has_tasks()
        self.assertIsNone(taken)
        self.assertTrue(has_tasks)

    def test_serialize_creates_the_folder_and_writes_the_goal_into_it(self):
        task_project = project.Project(goal="Route the cable tray.")
        folder = pathlib.Path("runs/cable-tray/project")

        task_project.serialize("project")

        goal_path = folder / "goal.txt"
        goal = goal_path.read_text()
        self.assertEqual(goal, "Route the cable tray.")

    async def test_serialize_writes_the_tasks_nobody_has_taken_oldest_first(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )
        await task_project.add_task(
            role="planner",
            description="Review the routing.",
            prerequisites=[],
            expected_outcomes=[],
        )
        folder = pathlib.Path("runs/cable-tray/project")

        task_project.serialize("project")

        tasks_path = folder / "tasks.txt"
        tasks = tasks_path.read_text()
        self.assertRegex(
            tasks,
            r"^id: [0-9a-f-]{36}; parent: goal; assignee: worker; status: new; "
            r"description: Read the drawing sheets\.; "
            r"prerequisites: \[\]; expected_outcomes: \[\]\n"
            r"\n"
            r"id: [0-9a-f-]{36}; parent: goal; assignee: planner; status: new; "
            r"description: Review the routing\.; prerequisites: \[\]; expected_outcomes: \[\]$",
        )

    async def test_serialize_writes_the_scratchpad(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.append_note("Rows run east to west.")
        await task_project.append_note("The tray is 600 mm wide.")
        folder = pathlib.Path("runs/cable-tray/project")

        task_project.serialize("project")

        scratchpad_path = folder / "scratchpad.txt"
        scratchpad = scratchpad_path.read_text()
        self.assertEqual(scratchpad, "Rows run east to west.\n\nThe tray is 600 mm wide.")

    async def test_serialize_writes_the_summary_of_a_finished_project(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.finish("The model is at output/model.ifc.")
        folder = pathlib.Path("runs/cable-tray/project")

        task_project.serialize("project")

        summary_path = folder / "summary.txt"
        summary = summary_path.read_text()
        self.assertEqual(summary, "The model is at output/model.ifc.")

    def test_serialize_writes_no_summary_before_the_project_is_finished(self):
        task_project = project.Project(goal="Route the cable tray.")
        folder = pathlib.Path("runs/cable-tray/project")

        task_project.serialize("project")

        summary_path = folder / "summary.txt"
        summary_exists = summary_path.exists()
        self.assertFalse(summary_exists)

    async def test_serialize_again_replaces_what_it_wrote_before(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )
        folder = pathlib.Path("runs/cable-tray/project")
        task_project.serialize("project")
        task_project.try_take_task("worker")

        task_project.serialize("project")

        tasks_path = folder / "tasks.txt"
        tasks = tasks_path.read_text()
        self.assertRegex(
            tasks,
            r"^id: [0-9a-f-]{36}; parent: goal; assignee: worker; status: open; "
            r"description: Read the drawing sheets\.; "
            r"prerequisites: \[\]; expected_outcomes: \[\]$",
        )

    async def test_open_file_reads_what_was_written(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.open_file(name="tray sizes.md", mode="w", content="Row A: 600 mm")

        content = await task_project.open_file(name="tray sizes.md", mode="r")

        self.assertEqual(content, "Row A: 600 mm")

    async def test_open_file_raises_when_the_file_to_read_does_not_exist(self):
        task_project = project.Project(goal="Route the cable tray.")

        with self.assertRaises(LookupError):
            await task_project.open_file(name="tray sizes.md", mode="r")

    async def test_open_file_raises_on_a_name_with_folders(self):
        task_project = project.Project(goal="Route the cable tray.")

        with self.assertRaises(ValueError):
            await task_project.open_file(name="../tray sizes.md", mode="w", content="Row A: 600 mm")

    async def test_del_file_removes_the_file(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.open_file(name="tray sizes.md", mode="w", content="Row A: 600 mm")

        await task_project.del_file("tray sizes.md")

        self.assertEqual(task_project.files, {})

    async def test_deserialize_restores_what_serialize_saved(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )
        await task_project.append_note("Rows run east to west.")
        await task_project.open_file(name="tray sizes.md", mode="w", content="Row A: 600 mm")
        task_project.iteration_index = 3
        task_project.serialize("project")

        loaded = project.Project.deserialize("project")

        saved_tasks = await task_project.tasks()
        loaded_tasks = await loaded.tasks()
        scratchpad = await loaded.scratchpad()
        self.assertEqual(loaded.goal, "Route the cable tray.")
        self.assertEqual(loaded_tasks, saved_tasks)
        self.assertEqual(scratchpad, "Rows run east to west.")
        self.assertEqual(loaded.files, {"tray sizes.md": "Row A: 600 mm"})
        self.assertEqual(loaded.iteration_index, 3)

    async def test_deserialize_goes_back_to_the_start_of_an_interrupted_iteration(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )
        task_project.iteration_index = 2
        task_project.try_take_task("worker")
        task_project.serialize("project")

        loaded = project.Project.deserialize("project")

        tasks = await loaded.tasks()
        self.assertEqual(tasks[0].status, project.TaskStatus.NEW)
        self.assertEqual(loaded.iteration_index, 1)

    async def test_fail_task_fails_the_task_being_worked_on_and_notes_why(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )
        task_project.try_take_task("worker")

        await task_project.fail_task(reason="The sheets are scanned.")

        tasks = await task_project.tasks()
        scratchpad = await task_project.scratchpad()
        self.assertEqual(tasks[0].status, project.TaskStatus.FAILED)
        self.assertIn("The sheets are scanned.", scratchpad)

    async def test_a_failed_task_given_parts_is_planned_again(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker",
            description="Read the drawing sheets.",
            prerequisites=[],
            expected_outcomes=[],
        )
        failed_task = task_project.try_take_task("worker")
        await task_project.fail_task(reason="The sheets are scanned.")

        await task_project.add_task(
            role="worker",
            description="Read sheet M-101.",
            prerequisites=[],
            expected_outcomes=[],
            parent_id=failed_task.id,
        )

        taken = task_project.try_take_task("worker")
        self.assertEqual(failed_task.status, project.TaskStatus.NEW)
        self.assertEqual(taken.description, "Read sheet M-101.")

    def test_is_not_finished_at_first(self):
        task_project = project.Project(goal="Route the cable tray.")

        self.assertFalse(task_project.finished)
        self.assertIsNone(task_project.summary)

    async def test_finish_keeps_the_summary_and_closes_the_tasks(self):
        task_project = project.Project(goal="Route the cable tray.")
        await task_project.add_task(
            role="worker", description="Route the busway.", prerequisites=[], expected_outcomes=[]
        )

        await task_project.finish("The model is at output/model.ifc.")

        tasks = await task_project.tasks()
        self.assertTrue(task_project.finished)
        self.assertEqual(task_project.summary, "The model is at output/model.ifc.")
        self.assertEqual(tasks[0].status, project.TaskStatus.CLOSED)


if __name__ == "__main__":
    unittest.main()
