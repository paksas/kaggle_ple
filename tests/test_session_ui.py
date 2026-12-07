import unittest

from textual import app
from textual import widgets

from eval.ui import components


class SessionUITests(unittest.IsolatedAsyncioTestCase):

    async def test_is_hidden_until_it_is_shown(self):
        session_ui = components.SessionUI()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield session_ui

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            displayed_at_first = session_ui.display
            session_ui.show(True)
            await pilot.pause()
            displayed_once_shown = session_ui.display
            session_ui.show(False)
            await pilot.pause()

            self.assertFalse(displayed_at_first)
            self.assertTrue(displayed_once_shown)
            self.assertFalse(session_ui.display)

    async def test_offers_the_tasks_it_was_given_in_a_dropdown(self):
        session_ui = components.SessionUI()
        session_ui.set_tasks(["cooling-water-flush-plan", "roof-deck-design"])
        session_ui.show(True)
        selected_tasks = []
        session_ui.set_on_task_selected(selected_tasks.append)

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield session_ui

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            tasks_dropdown = host.query_one(components.Dropdown)
            tasks_dropdown.focus()
            placeholder = tasks_dropdown.prompt
            await pilot.press("enter")
            # The first row of the dropdown is the placeholder; the tasks follow it.
            await pilot.press("down")
            await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause()

        self.assertEqual(placeholder, "which dev task to run?")
        self.assertEqual(selected_tasks, ["roof-deck-design"])

    async def test_a_task_picked_before_a_callback_was_set_goes_nowhere(self):
        session_ui = components.SessionUI()
        session_ui.set_tasks(["cooling-water-flush-plan", "roof-deck-design"])
        session_ui.show(True)

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield session_ui

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            tasks_dropdown = host.query_one(components.Dropdown)
            tasks_dropdown.focus()
            await pilot.press("enter")
            await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause()

            self.assertEqual(tasks_dropdown.value, "cooling-water-flush-plan")

    async def test_hands_the_keys_to_what_follows_it_once_a_task_is_picked_and_it_is_hidden(self):
        session_ui = components.SessionUI()
        session_ui.set_tasks(["cooling-water-flush-plan", "roof-deck-design"])
        session_ui.show(True)

        def hide_session_ui(task: str) -> None:
            session_ui.show(False)

        session_ui.set_on_task_selected(hide_session_ui)
        next_part = widgets.Input()

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield session_ui
                yield next_part

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            tasks_dropdown = host.query_one(components.Dropdown)
            tasks_dropdown.focus()
            await pilot.press("enter")
            await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause()

            self.assertFalse(session_ui.display)
            self.assertIs(host.focused, next_part)


if __name__ == "__main__":
    unittest.main()
