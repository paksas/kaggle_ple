import os
import pathlib
import tempfile
import unittest

from harness import logger
from harness import project
from harness import tasks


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

    def test_serialize_creates_the_folder_and_writes_the_goal_into_it(self):
        task_project = project.Project(goal="Route the cable tray.")
        folder = pathlib.Path("runs/cable-tray/project")

        task_project.serialize("project")

        goal_path = folder / "goal.txt"
        goal = goal_path.read_text()
        self.assertEqual(goal, "Route the cable tray.")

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

    def test_deserialize_restores_the_task_tree_serialize_saved(self):
        task_project = project.Project(goal="Route the cable tray.")
        task_a = tasks.Task(
            id="a", description="read", assignee="worker",
            prerequisites=[], expected_outcomes=["circuits"],
        )
        task_b = tasks.Task(
            id="b", description="route", assignee="worker",
            prerequisites=["circuits"], expected_outcomes=["route"],
        )
        add_a = tasks.AddTaskDiff(task_a)
        add_b = tasks.AddTaskDiff(task_b)
        add_a.apply(task_project.task_tree)
        add_b.apply(task_project.task_tree)
        task_project.serialize("project")

        loaded = project.Project.deserialize("project")

        self.assertEqual(loaded.task_tree.tasks, [task_a, task_b])
        self.assertEqual(loaded.task_tree.edges, [("a", "b")])

    def test_is_not_finished_at_first(self):
        task_project = project.Project(goal="Route the cable tray.")

        self.assertFalse(task_project.finished)
        self.assertIsNone(task_project.summary)

if __name__ == "__main__":
    unittest.main()
