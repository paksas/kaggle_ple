import functools
import os
import pathlib
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock

from harness import harness
from harness import project
from harness.models import claude


class HarnessLoopTests(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        # The loop writes its logs and the project under the folder the harness works in.
        self._folder_before = os.getcwd()
        self._working_folder = tempfile.TemporaryDirectory()
        os.chdir(self._working_folder.name)

    def tearDown(self):
        harness.logger.set_log_folder(None)
        os.chdir(self._folder_before)
        self._working_folder.cleanup()

    async def test_worker_is_given_the_worker_tasks_oldest_first(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )
        await task_project.add_task(
            role="worker", description="second", prerequisites=[], expected_outcomes=[]
        )

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        worker_tasks = []
        for complete_call in model.complete.await_args_list:
            prompt = complete_call.args[0]
            if prompt.startswith("Your role is worker"):
                _, _, worker_task = prompt.partition("Your task:\n")
                worker_tasks.append(worker_task)
        self.assertEqual(worker_tasks, ["first", "second"])

    async def test_every_worker_task_is_given_to_the_validator(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )
        await task_project.add_task(
            role="worker", description="second", prerequisites=[], expected_outcomes=[]
        )

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        validator_tasks = []
        for complete_call in model.complete.await_args_list:
            prompt = complete_call.args[0]
            if prompt.startswith("Your role is validator"):
                _, _, validator_task = prompt.partition("Your task:\n")
                validator_tasks.append(validator_task)
        validate_task = harness.agents.validator._VALIDATE_TASK
        first_validation = validate_task.format(
            description="first", prerequisites="", expected_outcomes=""
        )
        second_validation = validate_task.format(
            description="second", prerequisites="", expected_outcomes=""
        )
        self.assertEqual(validator_tasks, [first_validation, second_validation])

    async def test_worker_is_given_the_parts_of_a_task_before_the_task_after_it(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )
        await task_project.add_task(
            role="worker", description="second", prerequisites=[], expected_outcomes=[]
        )
        tasks = await task_project.tasks()
        await task_project.add_task(
            role="worker",
            description="part of first",
            prerequisites=[],
            expected_outcomes=[],
            parent_id=tasks[0].id,
        )

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        worker_tasks = []
        for complete_call in model.complete.await_args_list:
            prompt = complete_call.args[0]
            if prompt.startswith("Your role is worker"):
                _, _, worker_task = prompt.partition("Your task:\n")
                worker_tasks.append(worker_task)
        self.assertEqual(worker_tasks, ["part of first", "second"])

    async def test_task_the_validator_passed_is_closed(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )

        statuses_at_summary = []
        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                tasks = await task_project.tasks()
                statuses_at_summary.extend(task.status for task in tasks)
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        self.assertEqual(statuses_at_summary, [project.TaskStatus.CLOSED])

    async def test_task_closes_once_all_its_parts_are_closed(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )
        tasks = await task_project.tasks()
        await task_project.add_task(
            role="worker",
            description="part of first",
            prerequisites=[],
            expected_outcomes=[],
            parent_id=tasks[0].id,
        )

        statuses_at_summary = []
        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                tasks = await task_project.tasks()
                statuses_at_summary.extend(task.status for task in tasks)
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        self.assertEqual(
            statuses_at_summary, [project.TaskStatus.CLOSED, project.TaskStatus.CLOSED]
        )

    async def test_validator_does_not_check_a_task_the_worker_failed(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            if prompt.startswith("Your role is worker") and "fail_task(" not in prompt:
                fail_call = functools.partial(tools_by_name["fail_task"], reason="no drawings")
                return claude.CompletionResponse("cannot", [fail_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        validator_prompts = []
        for complete_call in model.complete.await_args_list:
            prompt = complete_call.args[0]
            if prompt.startswith("Your role is validator"):
                validator_prompts.append(prompt)
        self.assertEqual(validator_prompts, [])

    async def test_new_tasks_beside_a_failed_task_are_deleted(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )
        await task_project.add_task(
            role="worker", description="second", prerequisites=[], expected_outcomes=[]
        )

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            if prompt.startswith("Your role is worker") and "fail_task(" not in prompt:
                fail_call = functools.partial(tools_by_name["fail_task"], reason="no drawings")
                return claude.CompletionResponse("cannot", [fail_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        tasks = await task_project.tasks()
        descriptions = [task.description for task in tasks]
        self.assertEqual(descriptions, ["first"])

    async def test_planner_replans_the_task_whose_part_failed(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )
        tasks = await task_project.tasks()
        first_id = tasks[0].id
        await task_project.add_task(
            role="worker",
            description="part of first",
            prerequisites=[],
            expected_outcomes=[],
            parent_id=first_id,
        )

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            if prompt.startswith("Your role is worker") and "fail_task(" not in prompt:
                fail_call = functools.partial(tools_by_name["fail_task"], reason="no drawings")
                return claude.CompletionResponse("cannot", [fail_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        planner_tasks = []
        for complete_call in model.complete.await_args_list:
            prompt = complete_call.args[0]
            if prompt.startswith("Your role is planner"):
                _, _, planner_task = prompt.partition("Your task:\n")
                planner_tasks.append(planner_task)
        self.assertIn(first_id, planner_tasks[0])

    async def test_task_the_planner_added_nothing_to_after_its_part_failed_fails_too(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )
        tasks = await task_project.tasks()
        first_id = tasks[0].id
        await task_project.add_task(
            role="worker",
            description="part of first",
            prerequisites=[],
            expected_outcomes=[],
            parent_id=first_id,
        )
        tasks = await task_project.tasks()
        part_id = tasks[1].id

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            if prompt.startswith("Your role is worker") and "fail_task(" not in prompt:
                fail_call = functools.partial(tools_by_name["fail_task"], reason="no drawings")
                return claude.CompletionResponse("cannot", [fail_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        tasks = await task_project.tasks()
        self.assertEqual(tasks[0].status, project.TaskStatus.FAILED)
        planner_tasks = []
        for complete_call in model.complete.await_args_list:
            prompt = complete_call.args[0]
            if prompt.startswith("Your role is planner"):
                _, _, planner_task = prompt.partition("Your task:\n")
                planner_tasks.append(planner_task)
        replan = harness.agents.planner._REPLAN
        part_replan = replan.format(failed_id=part_id, parent_id=first_id)
        first_replan = replan.format(failed_id=first_id, parent_id=project.GOAL_ID)
        self.assertEqual(planner_tasks[:2], [part_replan, first_replan])

    async def test_planner_does_not_run_while_its_plan_has_tasks_left(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )
        await task_project.add_task(
            role="worker", description="second", prerequisites=[], expected_outcomes=[]
        )

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        briefed_roles = []
        for complete_call in model.complete.await_args_list:
            prompt = complete_call.args[0]
            role_sentence, _, _ = prompt.partition(".")
            briefed_role = role_sentence.removeprefix("Your role is ")
            briefed_roles.append(briefed_role)
        self.assertEqual(
            briefed_roles, ["worker", "validator", "worker", "validator", "planner", "planner"]
        )

    async def test_planner_writes_the_summary_once_no_task_is_left(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        summary = await harness.harness_loop(session, task_project, model)

        planner_tasks = []
        for complete_call in model.complete.await_args_list:
            prompt = complete_call.args[0]
            if prompt.startswith("Your role is planner"):
                _, _, planner_task = prompt.partition("Your task:\n")
                planner_tasks.append(planner_task)
        self.assertEqual(planner_tasks[0], harness.agents.planner._WRITE_SUMMARY)
        self.assertEqual(summary, "done")

    async def test_with_a_log_folder_agents_log_by_iteration_and_worker_tasks_by_task(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )
        tasks = await task_project.tasks()
        first_id = tasks[0].id

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None
        harness.logger.set_log_folder("roof-deck-design")

        await harness.harness_loop(session, task_project, model)

        runs_folder = pathlib.Path("runs")
        log_paths = runs_folder.rglob("*.log")
        written_logs = [str(log_path) for log_path in log_paths]
        written_logs.sort()
        project_folder = pathlib.Path("runs/roof-deck-design/project")
        self.assertEqual(
            written_logs,
            [
                "runs/roof-deck-design/iter_2/planner.log",
                f"runs/roof-deck-design/task_{first_id}/validator.log",
                f"runs/roof-deck-design/task_{first_id}/worker.log",
            ],
        )
        self.assertTrue(project_folder.is_dir())

    async def test_without_a_log_folder_nothing_is_written(self):
        task_project = project.Project(goal="route the tray")
        await task_project.add_task(
            role="worker", description="first", prerequisites=[], expected_outcomes=[]
        )

        async def answer(prompt, tools):
            tools_by_name = {tool.__name__: tool for tool in tools}
            is_planner = prompt.startswith("Your role is planner")
            is_summary_asked = is_planner and "Call `finish`" in prompt
            if is_summary_asked and "finish(" not in prompt:
                finish_call = functools.partial(tools_by_name["finish"], summary="done")
                return claude.CompletionResponse("finishing", [finish_call], None)
            return claude.CompletionResponse("done", [], None)
        model = AsyncMock()
        model.complete.side_effect = answer
        session = MagicMock()
        session.time_left.return_value = None

        await harness.harness_loop(session, task_project, model)

        working_folder = pathlib.Path(".")
        written_paths = working_folder.iterdir()
        written = list(written_paths)
        self.assertEqual(written, [])


if __name__ == "__main__":
    unittest.main()
