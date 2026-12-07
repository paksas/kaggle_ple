import time
import unittest

from textual import containers
from textual import widgets

from eval.ui import app_core


class HarnessAppTests(unittest.IsolatedAsyncioTestCase):

    async def test_shows_the_ui_it_was_given(self):
        ui_root = widgets.Static("the ui")
        harness_app = app_core.HarnessApp(ui=ui_root)

        async with harness_app.run_test() as pilot:
            await pilot.pause()

            shown = harness_app.query_one(widgets.Static)
            self.assertIs(shown, ui_root)

    async def test_gives_the_keys_to_the_first_part_of_the_ui_that_takes_them(self):
        first_input = widgets.Input()
        second_input = widgets.Input()
        ui_root = containers.Vertical(first_input, second_input)
        harness_app = app_core.HarnessApp(ui=ui_root)

        async with harness_app.run_test() as pilot:
            await pilot.pause()

            self.assertIs(harness_app.focused, first_input)

    async def test_ticks_a_timer_on_the_first_loop_and_then_each_time_its_seconds_have_passed(self):
        tick_times = []

        class RecordingTimer(app_core.Timer):
            def tick(self) -> None:
                now = time.monotonic()
                tick_times.append(now)

        ui_root = widgets.Static("the ui")
        harness_app = app_core.HarnessApp(ui=ui_root)
        recording_timer = RecordingTimer()
        harness_app.add_timer(recording_timer, seconds=0.3)

        async with harness_app.run_test() as pilot:
            await pilot.pause(0.25)
            ticks_before_its_seconds_passed = len(tick_times)
            await pilot.pause(0.5)

        self.assertEqual(ticks_before_its_seconds_passed, 1)
        self.assertGreaterEqual(len(tick_times), 2)
        between_ticks = tick_times[1] - tick_times[0]
        self.assertGreaterEqual(between_ticks, 0.3)

    async def test_ticks_each_timer_by_its_own_seconds(self):
        ticks = []

        class FastTimer(app_core.Timer):
            def tick(self) -> None:
                ticks.append("fast")

        class SlowTimer(app_core.Timer):
            def tick(self) -> None:
                ticks.append("slow")

        ui_root = widgets.Static("the ui")
        harness_app = app_core.HarnessApp(ui=ui_root)
        fast_timer = FastTimer()
        harness_app.add_timer(fast_timer, seconds=0.1)
        slow_timer = SlowTimer()
        harness_app.add_timer(slow_timer, seconds=60)

        async with harness_app.run_test() as pilot:
            await pilot.pause(0.6)

        fast_ticks = ticks.count("fast")
        slow_ticks = ticks.count("slow")
        self.assertGreaterEqual(fast_ticks, 3)
        self.assertEqual(slow_ticks, 1)

    async def test_ticks_a_controller_on_every_loop_and_stops_it_once_when_closed(self):
        calls = []

        class RecordingController(app_core.Controller):
            def tick(self) -> None:
                calls.append("tick")

            def stop(self) -> None:
                calls.append("stop")

        ui_root = widgets.Static("the ui")
        harness_app = app_core.HarnessApp(ui=ui_root)
        recording_controller = RecordingController()
        harness_app.add_controller(recording_controller)

        async with harness_app.run_test() as pilot:
            await pilot.pause(0.45)
            ticks_while_shown = calls.count("tick")
            stops_while_shown = calls.count("stop")

        self.assertGreaterEqual(ticks_while_shown, 3)
        self.assertEqual(stops_while_shown, 0)
        self.assertEqual(calls[-1], "stop")
        self.assertEqual(calls.count("stop"), 1)

    async def test_q_closes_it(self):
        ui_root = widgets.Static("the ui")
        harness_app = app_core.HarnessApp(ui=ui_root)

        async with harness_app.run_test() as pilot:
            await pilot.pause()
            await pilot.press("q")
            await pilot.pause()

            self.assertFalse(harness_app.is_running)


if __name__ == "__main__":
    unittest.main()
