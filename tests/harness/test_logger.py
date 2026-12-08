import datetime
import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch

from harness import logger


class LoggerTests(unittest.TestCase):

    def setUp(self):
        # new_logger writes under the folder the harness works in.
        self._folder_before = os.getcwd()
        self._working_folder = tempfile.TemporaryDirectory()
        os.chdir(self._working_folder.name)

    def tearDown(self):
        os.chdir(self._folder_before)
        self._working_folder.cleanup()

    def test_read_logs_reads_what_a_logger_made_by_new_logger_wrote(self):
        worker_logger = logger.new_logger(name="worker", task_id="7fc1406c")
        worker_logger.info("took the task: {%s}", "id: 7fc1406c; assignee: worker")
        worker_logger.debug("briefing:\n%s", "The goal:\nRoute the cable tray.")
        for handler in worker_logger.handlers:
            handler.close()
        working_folder = pathlib.Path(self._working_folder.name)

        logs = logger.read_logs(working_folder)

        log_names = [log.name for log in logs]
        task_ids = [log.task_id for log in logs]
        worker_log = logs[0]
        levels = [record.level for record in worker_log.records]
        messages = [record.message for record in worker_log.records]
        written_log = pathlib.Path("runs/7fc1406c/worker.log")
        written_text = written_log.read_text()
        self.assertEqual(log_names, ["worker"])
        self.assertEqual(task_ids, ["7fc1406c"])
        self.assertEqual(levels, ["INFO", "DEBUG"])
        self.assertEqual(
            messages,
            [
                "took the task: {id: 7fc1406c; assignee: worker}",
                "briefing:\nThe goal:\nRoute the cable tray.",
            ],
        )
        self.assertEqual(worker_log.text, written_text)

    def test_agents_that_work_on_a_task_log_into_the_folder_of_the_task_in_the_iteration(self):
        with patch.object(logger, "TASK_NAME", "roof-deck-design"):
            worker_logger = logger.new_task_logger(
                name="worker", iteration_index=3, task_id="7fc1406c"
            )
            validator_logger = logger.new_task_logger(
                name="validator", iteration_index=3, task_id="7fc1406c"
            )
        worker_logger.info("took the task: {description: %s}", "Read the drawing sheets.")
        validator_logger.info("took the task: {description: %s}", "Read the drawing sheets.")
        for handler in worker_logger.handlers + validator_logger.handlers:
            handler.close()
        working_folder = pathlib.Path(self._working_folder.name)

        logs = logger.read_logs(working_folder)

        task_folder = pathlib.Path("runs/roof-deck-design/iteration_3/7fc1406c")
        written_logs = [log_path.name for log_path in task_folder.iterdir()]
        written_logs.sort()
        read_logs = [(log.name, log.task_id) for log in logs]
        read_logs.sort()
        self.assertEqual(written_logs, ["validator.log", "worker.log"])
        self.assertEqual(read_logs, [("validator", "7fc1406c"), ("worker", "7fc1406c")])

    def test_an_agent_that_works_on_no_task_of_the_list_logs_into_the_folder_of_the_iteration(self):
        with patch.object(logger, "TASK_NAME", "roof-deck-design"):
            planner_logger = logger.new_iteration_logger(name="planner", iteration_index=3)
        planner_logger.info("took the task: {description: %s}", "Plan the next work.")
        for handler in planner_logger.handlers:
            handler.close()
        working_folder = pathlib.Path(self._working_folder.name)

        logs = logger.read_logs(working_folder)

        written_log = pathlib.Path("runs/roof-deck-design/iteration_3/planner.log")
        is_written = written_log.is_file()
        read_logs = [(log.name, log.task_id) for log in logs]
        self.assertTrue(is_written)
        self.assertEqual(read_logs, [("planner", "iteration_3")])

    def test_read_logs_reads_the_time_of_a_record(self):
        task_folder = pathlib.Path("runs/7fc1406c")
        task_folder.mkdir(parents=True)
        log_path = task_folder / "worker.log"
        log_path.write_text("2026-12-05 16:38:53,471 INFO took the task: {id: 7fc1406c}\n")
        working_folder = pathlib.Path(self._working_folder.name)

        logs = logger.read_logs(working_folder)

        record = logs[0].records[0]
        self.assertEqual(record.time, datetime.datetime(2026, 12, 5, 16, 38, 53, 471000))

    def test_read_logs_does_not_take_a_time_inside_a_message_for_a_record(self):
        task_folder = pathlib.Path("runs/7fc1406c")
        task_folder.mkdir(parents=True)
        log_path = task_folder / "worker.log"
        log_path.write_text(
            "2026-12-05 16:39:10,002 DEBUG the tool returned:\n"
            "2026-12-05 18:00:00,000 is when the drawing was issued\n"
        )
        working_folder = pathlib.Path(self._working_folder.name)

        logs = logger.read_logs(working_folder)

        messages = [record.message for record in logs[0].records]
        self.assertEqual(
            messages,
            ["the tool returned:\n2026-12-05 18:00:00,000 is when the drawing was issued"],
        )

    def test_read_logs_reads_a_log_nothing_was_logged_to_without_records(self):
        session_folder = pathlib.Path("runs/session")
        session_folder.mkdir(parents=True)
        log_path = session_folder / "session.log"
        log_path.write_text("")
        working_folder = pathlib.Path(self._working_folder.name)

        logs = logger.read_logs(working_folder)

        expected_log = logger.Log(name="session", task_id="session", text="", records=[])
        self.assertEqual(logs, [expected_log])

    def test_read_logs_reads_nothing_from_a_folder_the_harness_did_not_work_in(self):
        task_folder = pathlib.Path("runs/7fc1406c")
        task_folder.mkdir(parents=True)
        log_path = task_folder / "worker.log"
        log_path.write_text("2026-12-05 16:38:53,471 INFO took the task: {id: 7fc1406c}\n")
        working_folder = pathlib.Path(self._working_folder.name)

        logs_of_the_task_folder = logger.read_logs(working_folder / "runs" / "7fc1406c")
        logs_of_a_folder_that_is_not_there = logger.read_logs(working_folder / "logs")

        self.assertEqual(logs_of_the_task_folder, [])
        self.assertEqual(logs_of_a_folder_that_is_not_there, [])


if __name__ == "__main__":
    unittest.main()
