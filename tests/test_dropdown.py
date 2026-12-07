import unittest

from textual import app

from eval.ui import components


class DropdownTests(unittest.IsolatedAsyncioTestCase):

    async def test_passes_the_option_picked_to_on_select(self):
        picked_options = []

        def record_picked(option: str) -> None:
            picked_options.append(option)

        dropdown = components.Dropdown(
            ["cooling-water-flush-plan", "roof-deck-design"],
            placeholder="which task?",
            on_select=record_picked,
        )

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield dropdown

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            await pilot.press("enter")
            # The first row of the dropdown is the placeholder; the options follow it.
            await pilot.press("down")
            await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause()

        self.assertEqual(picked_options, ["roof-deck-design"])

    async def test_passes_each_option_picked_one_after_another(self):
        picked_options = []

        def record_picked(option: str) -> None:
            picked_options.append(option)

        dropdown = components.Dropdown(
            ["cooling-water-flush-plan", "roof-deck-design"],
            placeholder="which task?",
            on_select=record_picked,
        )

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield dropdown

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            await pilot.press("enter")
            await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause()
            await pilot.press("enter")
            await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause()

        self.assertEqual(picked_options, ["cooling-water-flush-plan", "roof-deck-design"])

    async def test_calls_nothing_before_an_option_is_picked(self):
        picked_options = []

        def record_picked(option: str) -> None:
            picked_options.append(option)

        dropdown = components.Dropdown(
            ["cooling-water-flush-plan", "roof-deck-design"],
            placeholder="which task?",
            on_select=record_picked,
        )

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield dropdown

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()

            self.assertEqual(dropdown.prompt, "which task?")
        self.assertEqual(picked_options, [])

    async def test_calls_nothing_when_the_placeholder_is_picked_again(self):
        picked_options = []

        def record_picked(option: str) -> None:
            picked_options.append(option)

        dropdown = components.Dropdown(
            ["cooling-water-flush-plan", "roof-deck-design"],
            placeholder="which task?",
            on_select=record_picked,
        )

        class Host(app.App[None]):
            def compose(self) -> app.ComposeResult:
                yield dropdown

        host = Host()

        async with host.run_test() as pilot:
            await pilot.pause()
            await pilot.press("enter")
            await pilot.press("down")
            await pilot.press("enter")
            await pilot.pause()
            await pilot.press("enter")
            await pilot.press("up")
            await pilot.press("enter")
            await pilot.pause()

            self.assertTrue(dropdown.is_blank())
        self.assertEqual(picked_options, ["cooling-water-flush-plan"])


if __name__ == "__main__":
    unittest.main()
