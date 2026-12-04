import unittest

from harness import project


class ProjectTests(unittest.TestCase):

    def test_scratchpad_starts_empty(self):
        task_project = project.Project()

        scratchpad = task_project.scratchpad()

        self.assertEqual(scratchpad, "")

    def test_append_note_adds_the_note_to_the_end_of_the_scratchpad(self):
        task_project = project.Project()
        task_project.append_note("Rows run east to west. ")

        task_project.append_note("The tray enters through the north wall.")

        scratchpad = task_project.scratchpad()
        self.assertEqual(scratchpad, "Rows run east to west. The tray enters through the north wall.")

    def test_tasks_start_empty(self):
        task_project = project.Project()

        self.assertEqual(task_project.tasks, [])

    def test_add_task_puts_the_task_last(self):
        task_project = project.Project()
        task_project.add_task("Read the drawing sheets.")

        task_project.add_task("Route the cable tray.")

        self.assertEqual(task_project.tasks, ["Read the drawing sheets.", "Route the cable tray."])

    def test_del_task_removes_the_task_at_the_index(self):
        task_project = project.Project()
        task_project.add_task("Read the drawing sheets.")
        task_project.add_task("Route the cable tray.")
        task_project.add_task("Route the busway.")

        task_project.del_task(1)

        self.assertEqual(task_project.tasks, ["Read the drawing sheets.", "Route the busway."])

    def test_files_start_empty(self):
        task_project = project.Project()

        self.assertEqual(task_project.files, [])

    def test_add_file_adds_what_was_written_once_the_block_ends(self):
        task_project = project.Project()

        with task_project.add_file() as stream:
            stream.write(b"import ifcopenshell\n")
            stream.write(b"model = ifcopenshell.file()\n")

        self.assertEqual(task_project.files, [b"import ifcopenshell\nmodel = ifcopenshell.file()\n"])

    def test_add_file_adds_nothing_while_the_block_is_open(self):
        task_project = project.Project()

        with task_project.add_file() as stream:
            stream.write(b"import ifcopenshell\n")
            files_while_open = list(task_project.files)

        self.assertEqual(files_while_open, [])

    def test_add_file_adds_nothing_when_the_block_fails(self):
        task_project = project.Project()

        with self.assertRaises(ValueError):
            with task_project.add_file() as stream:
                stream.write(b"import ifcopenshell\n")
                raise ValueError("the rest could not be written")

        self.assertEqual(task_project.files, [])

    def test_add_file_puts_the_file_last(self):
        task_project = project.Project()
        with task_project.add_file() as first_stream:
            first_stream.write(b"first")

        with task_project.add_file() as second_stream:
            second_stream.write(b"second")

        self.assertEqual(task_project.files, [b"first", b"second"])

    def test_del_file_removes_the_file_at_the_index(self):
        task_project = project.Project()
        with task_project.add_file() as first_stream:
            first_stream.write(b"first")
        with task_project.add_file() as second_stream:
            second_stream.write(b"second")

        task_project.del_file(0)

        self.assertEqual(task_project.files, [b"second"])

    def test_del_file_leaves_the_tasks_alone(self):
        task_project = project.Project()
        task_project.add_task("Route the cable tray.")
        with task_project.add_file() as stream:
            stream.write(b"first")

        task_project.del_file(0)

        self.assertEqual(task_project.tasks, ["Route the cable tray."])


if __name__ == "__main__":
    unittest.main()
