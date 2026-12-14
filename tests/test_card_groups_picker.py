import unittest
from pathlib import Path
from types import SimpleNamespace

from app import main


class CardGroupsPickerTests(unittest.TestCase):
    def test_selected_groups_render_as_removable_tags_with_hidden_ids(self):
        rendered = main.templates.get_template(
            "_card_groups_picker.html"
        ).render(
            groups=[
                SimpleNamespace(id=3, name="Trade Binder"),
                SimpleNamespace(id=8, name="Favorites"),
            ],
            selected_group_ids=[3],
        )

        self.assertIn('data-card-groups-picker', rendered)
        self.assertIn('data-card-group-tag data-group-id="3"', rendered)
        self.assertIn("Trade Binder", rendered)
        self.assertIn('name="group_ids" value="3"', rendered)
        self.assertIn('data-remove-card-group="3"', rendered)
        self.assertNotIn('name="group_ids" value="8"', rendered)
        self.assertIn('list="card-group-options"', rendered)
        self.assertIn('<option value="Favorites" data-group-id="8">', rendered)

    def test_group_picker_javascript_adds_and_removes_tags(self):
        script = Path("static/card_editor.js").read_text(encoding="utf-8")

        self.assertIn("initializeCardGroupsPicker", script)
        self.assertIn('hidden.name = "group_ids"', script)
        self.assertIn("data-remove-card-group", script)


if __name__ == "__main__":
    unittest.main()
