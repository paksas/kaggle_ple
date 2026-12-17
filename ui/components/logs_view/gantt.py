import math

from rich import text
from textual import widgets

from ui.components.logs_view import state


class Gantt(widgets.DataTable, can_focus=False):
    """A lane for each agent with the tasks it worked on, on a time axis all the lanes share."""

    def __init__(self) -> None:
        super().__init__(show_cursor=False)

    def on_mount(self) -> None:
        self.add_column("agent", key="agent")
        self.add_column("timeline", key="timeline")

    def set_agents(self, agents: list[state.AgentLog]) -> None:
        """Adds a lane for each agent that has none, and puts the tasks on the axis they span."""
        task_logs = [task_log for agent in agents for task_log in agent.task_logs]
        # The time axis needs a task to start and to end with.
        if not task_logs:
            return
        starts = [task_log.started for task_log in task_logs]
        ends = [task_log.ended for task_log in task_logs]
        axis_start = min(starts)
        axis_end = max(ends)
        axis_span = axis_end - axis_start
        spanned_seconds = axis_span.total_seconds()
        # An axis of no length has no seconds to divide the lane by.
        axis_seconds = max(spanned_seconds, 1.0)
        self.border_title = f"{axis_start:%H:%M:%S} to {axis_end:%H:%M:%S}"

        seconds_per_cell = 10
        lane_cells = math.ceil(axis_seconds / seconds_per_cell)
        for agent in agents:
            lane = text.Text(" " * lane_cells)
            for task_log in agent.task_logs:
                since_axis_start = task_log.started - axis_start
                until_end = task_log.ended - axis_start
                begin_seconds = since_axis_start.total_seconds()
                end_seconds = until_end.total_seconds()
                begin_cell = int(begin_seconds / axis_seconds * lane_cells)
                end_cell = math.ceil(end_seconds / axis_seconds * lane_cells)
                # A task that took no time has a cell too, the last of the lane at the latest.
                begin_cell = min(begin_cell, lane_cells - 1)
                end_cell = max(end_cell, begin_cell + 1)
                failed = task_log.last_level == "ERROR"
                bar_style = "on red" if failed else "reverse"
                lane.stylize(bar_style, begin_cell, end_cell)

            if agent.name in self.rows:
                self.update_cell(agent.name, "timeline", lane, update_width=True)
            else:
                self.add_row(agent.name, lane, key=agent.name)
