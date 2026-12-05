import datetime
import io
import pathlib
import tempfile
import unittest

from rich import console

from harness import gantt


class GanttTests(unittest.TestCase):

    def test_read_task_spans_reads_the_task_the_agent_and_the_times_from_a_log(self):
        with tempfile.TemporaryDirectory() as folder:
            runs_folder = pathlib.Path(folder)
            task_folder = runs_folder / "7fc1406c-7312-4c5d-bab1-304065a20d7a"
            task_folder.mkdir()
            log_path = task_folder / "worker.log"
            log_path.write_text(
                "2026-12-05 16:38:53,471 INFO took the task: "
                "{id: 7fc1406c-7312-4c5d-bab1-304065a20d7a; assignee: worker; "
                "description: Read the drawing sheets.}\n"
                "2026-12-05 16:38:53,480 DEBUG briefing:\n"
                "The goal:\n"
                "Route the cable tray.\n"
                "2026-12-05 16:39:10,002 INFO finished the task:\n"
                "Done.\n"
            )

            task_spans = gantt.read_task_spans(runs_folder)

        expected_span = gantt.TaskSpan(
            task_id="7fc1406c-7312-4c5d-bab1-304065a20d7a",
            agent="worker",
            description="Read the drawing sheets.",
            started=datetime.datetime(2026, 12, 5, 16, 38, 53, 471000),
            ended=datetime.datetime(2026, 12, 5, 16, 39, 10, 2000),
        )
        self.assertEqual(task_spans, [expected_span])

    def test_read_task_spans_keeps_the_first_line_of_a_longer_description(self):
        with tempfile.TemporaryDirectory() as folder:
            runs_folder = pathlib.Path(folder)
            task_folder = runs_folder / "e1d4cd2d-00b7-4e0c-bde8-5984c25a85d3"
            task_folder.mkdir()
            log_path = task_folder / "planner.log"
            log_path.write_text(
                "2026-12-05 16:38:53,471 INFO took the task: "
                "{id: e1d4cd2d-00b7-4e0c-bde8-5984c25a85d3; assignee: planner; "
                "description: Review the project.\n"
                "Add the tasks that are left.}\n"
                "2026-12-05 16:38:54,077 INFO finished the task:\n"
                "Done.\n"
            )

            task_spans = gantt.read_task_spans(runs_folder)

        task_span = task_spans[0]
        self.assertEqual(task_span.description, "Review the project.")

    def test_read_task_spans_does_not_take_a_time_inside_a_message_for_a_record(self):
        with tempfile.TemporaryDirectory() as folder:
            runs_folder = pathlib.Path(folder)
            task_folder = runs_folder / "7fc1406c-7312-4c5d-bab1-304065a20d7a"
            task_folder.mkdir()
            log_path = task_folder / "worker.log"
            log_path.write_text(
                "2026-12-05 16:38:53,471 INFO took the task: "
                "{id: 7fc1406c-7312-4c5d-bab1-304065a20d7a; assignee: worker; "
                "description: Read the drawing sheets.}\n"
                "2026-12-05 16:39:10,002 DEBUG the tool returned:\n"
                "2026-12-05 18:00:00,000 is when the drawing was issued\n"
            )

            task_spans = gantt.read_task_spans(runs_folder)

        task_span = task_spans[0]
        self.assertEqual(task_span.ended, datetime.datetime(2026, 12, 5, 16, 39, 10, 2000))

    def test_read_task_spans_puts_the_task_taken_first_first(self):
        with tempfile.TemporaryDirectory() as folder:
            runs_folder = pathlib.Path(folder)
            later_folder = runs_folder / "11111111-7312-4c5d-bab1-304065a20d7a"
            later_folder.mkdir()
            later_log_path = later_folder / "worker.log"
            later_log_path.write_text(
                "2026-12-05 16:40:00,000 INFO took the task: "
                "{id: 11111111-7312-4c5d-bab1-304065a20d7a; assignee: worker; "
                "description: Route the cable tray.}\n"
            )
            earlier_folder = runs_folder / "99999999-00b7-4e0c-bde8-5984c25a85d3"
            earlier_folder.mkdir()
            earlier_log_path = earlier_folder / "planner.log"
            earlier_log_path.write_text(
                "2026-12-05 16:30:00,000 INFO took the task: "
                "{id: 99999999-00b7-4e0c-bde8-5984c25a85d3; assignee: planner; "
                "description: Plan the work.}\n"
            )

            task_spans = gantt.read_task_spans(runs_folder)

        agents = [task_span.agent for task_span in task_spans]
        self.assertEqual(agents, ["planner", "worker"])

    def test_gantt_raises_without_tasks(self):
        with self.assertRaises(ValueError):
            gantt.gantt([])

    def test_gantt_names_the_task_the_agent_the_description_and_the_time_axis(self):
        task_span = gantt.TaskSpan(
            task_id="7fc1406c-7312-4c5d-bab1-304065a20d7a",
            agent="worker",
            description="Read the drawing sheets.",
            started=datetime.datetime(2026, 12, 5, 10, 0, 0),
            ended=datetime.datetime(2026, 12, 5, 10, 20, 0),
        )

        gantt_table = gantt.gantt([task_span])

        rendered_buffer = io.StringIO()
        test_console = console.Console(file=rendered_buffer, width=100)
        test_console.print(gantt_table)
        rendered = rendered_buffer.getvalue()
        self.assertIn("10:00:00 to 10:20:00", rendered)
        self.assertIn("│ 7fc1406c │ worker │ Read the drawing sheets.", rendered)

    def test_gantt_draws_each_bar_where_its_task_ran_on_the_shared_time_axis(self):
        first_span = gantt.TaskSpan(
            task_id="99999999-00b7-4e0c-bde8-5984c25a85d3",
            agent="planner",
            description="Plan the work.",
            started=datetime.datetime(2026, 12, 5, 10, 0, 0),
            ended=datetime.datetime(2026, 12, 5, 10, 10, 0),
        )
        second_span = gantt.TaskSpan(
            task_id="11111111-7312-4c5d-bab1-304065a20d7a",
            agent="worker",
            description="Route the cable tray.",
            started=datetime.datetime(2026, 12, 5, 10, 10, 0),
            ended=datetime.datetime(2026, 12, 5, 10, 20, 0),
        )

        gantt_table = gantt.gantt([first_span, second_span])

        rendered_buffer = io.StringIO()
        test_console = console.Console(file=rendered_buffer, width=100)
        test_console.print(gantt_table)
        rendered = rendered_buffer.getvalue()
        lines = rendered.splitlines()
        rows = [line for line in lines if line.startswith("│")]
        first_cells = rows[0].split("│")
        second_cells = rows[1].split("│")
        # A cell is padded with one space on each side.
        first_bar = first_cells[4][1:-1]
        second_bar = second_cells[4][1:-1]
        self.assertTrue(first_bar.startswith("█"))
        self.assertTrue(first_bar.endswith(" "))
        self.assertTrue(second_bar.startswith(" "))
        self.assertTrue(second_bar.endswith("█"))


if __name__ == "__main__":
    unittest.main()
