import pathlib
import tempfile
import unittest
from unittest import mock

from harness import project
from ui import controllers


class TasksControllerTests(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self._log_folder = tempfile.TemporaryDirectory()

    def tearDown(self):
        self._log_folder.cleanup()

    async def test_show_tasks_hands_the_open_tasks_of_the_saved_project_to_the_tasks_table(self):
        log_folder = pathlib.Path(self._log_folder.name)
        saved_project = project.Project(goal="goal", roles=["worker"])
        await saved_project.add_task(role="worker", description="work")
        saved_project.serialize(log_folder / "project")
        tasks_table = mock.MagicMock()
        controller = controllers.TasksController(tasks_table, mock.MagicMock(), mock.MagicMock())
        controller.set_log_folder(log_folder)

        await controller.show_tasks()

        open_tasks = await saved_project.tasks()
        tasks_table.set_tasks.assert_called_once_with(open_tasks)

    async def test_show_tasks_shows_nothing_before_the_project_is_saved(self):
        log_folder = pathlib.Path(self._log_folder.name)
        tasks_table = mock.MagicMock()
        controller = controllers.TasksController(tasks_table, mock.MagicMock(), mock.MagicMock())
        controller.set_log_folder(log_folder)

        await controller.show_tasks()

        tasks_table.set_tasks.assert_not_called()


if __name__ == "__main__":
    unittest.main()
