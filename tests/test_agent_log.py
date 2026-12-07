import unittest

from textual import app

from eval.ui import components


class AgentLogTests(unittest.IsolatedAsyncioTestCase):

    async def test_shows_the_text_of_a_log_under_its_title(self):
        agent_log = components.AgentLog()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agent_log

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agent_log.set_log(
                "worker",
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
            )
            await pilot.pause()

            self.assertEqual(agent_log.border_title, "worker")
            self.assertEqual(
                agent_log.text,
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
            )

    async def test_adds_what_the_log_it_shows_has_grown_by(self):
        agent_log = components.AgentLog()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agent_log

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agent_log.set_log(
                "worker",
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
            )
            await pilot.pause()
            agent_log.set_log(
                "worker",
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n"
                "2026-12-05 16:45:00,000 INFO finished the task:\n"
                "Done.\n",
            )
            await pilot.pause()

            self.assertEqual(
                agent_log.text,
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n"
                "2026-12-05 16:45:00,000 INFO finished the task:\n"
                "Done.\n",
            )

    async def test_shows_the_same_log_once_when_it_is_set_again_as_it_is(self):
        agent_log = components.AgentLog()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agent_log

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agent_log.set_log(
                "worker",
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
            )
            await pilot.pause()
            agent_log.set_log(
                "worker",
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
            )
            await pilot.pause()

            self.assertEqual(
                agent_log.text,
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
            )

    async def test_shows_another_log_in_place_of_the_one_it_showed(self):
        agent_log = components.AgentLog()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agent_log

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agent_log.set_log(
                "worker",
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n",
            )
            await pilot.pause()
            agent_log.set_log(
                "planner",
                "2026-12-05 16:30:00,000 INFO took the task: Plan the work.\n",
            )
            await pilot.pause()

            self.assertEqual(agent_log.border_title, "planner")
            self.assertEqual(
                agent_log.text, "2026-12-05 16:30:00,000 INFO took the task: Plan the work.\n"
            )

    async def test_shows_a_log_that_changed_before_its_end_anew(self):
        agent_log = components.AgentLog()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield agent_log

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            agent_log.set_log(
                "worker",
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n"
                "2026-12-05 16:45:00,000 INFO took the task: Size the supports.\n",
            )
            await pilot.pause()
            agent_log.set_log(
                "worker",
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n"
                "2026-12-05 16:44:00,000 INFO finished the task:\n"
                "2026-12-05 16:45:00,000 INFO took the task: Size the supports.\n",
            )
            await pilot.pause()

            self.assertEqual(
                agent_log.text,
                "2026-12-05 16:40:00,000 INFO took the task: Route the cable tray.\n"
                "2026-12-05 16:44:00,000 INFO finished the task:\n"
                "2026-12-05 16:45:00,000 INFO took the task: Size the supports.\n",
            )


if __name__ == "__main__":
    unittest.main()
