import unittest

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


if __name__ == "__main__":
    unittest.main()
