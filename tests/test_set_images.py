import json
import unittest
from pathlib import Path

from app.set_images import set_image_urls


class SetImageTests(unittest.TestCase):
    def test_set_name_resolves_to_logo_and_icon_urls(self):
        images = set_image_urls("POP Series 2")

        self.assertEqual(
            images["logo"],
            "/static/template-imgs/set_img/POP%20Series%202.webp",
        )
        self.assertEqual(
            images["icon"],
            "/static/template-imgs/set_img/POP%20Series%202%20-%20icon.webp",
        )

    def test_catalog_alias_resolves_and_unknown_names_do_not_make_paths(self):
        self.assertEqual(
            set_image_urls("Base")["logo"],
            "/static/template-imgs/set_img/Base%20Set.webp",
        )
        self.assertEqual(
            set_image_urls("../../unknown")["logo"],
            None,
        )
        self.assertEqual(set_image_urls(None), {"logo": None, "icon": None})

    def test_30th_celebration_catalog_entry_resolves_both_downloaded_images(self):
        catalog = json.loads(
            Path("app/data/sets/en.json").read_text(encoding="utf-8")
        )
        self.assertIn(
            "30th Celebration",
            {entry["name"] for entry in catalog},
        )
        self.assertEqual(
            set_image_urls("30th Celebration"),
            {
                "logo": "/static/template-imgs/set_img/30th%20Celebration.webp",
                "icon": (
                    "/static/template-imgs/set_img/"
                    "30th%20Celebration%20-%20icon.webp"
                ),
            },
        )


if __name__ == "__main__":
    unittest.main()
