from __future__ import annotations

import unittest

from browser_contrast_sample import contrast, eligible, parse_rgb


class ContrastSampleTests(unittest.TestCase):
    def test_relative_luminance_extrema(self):
        self.assertAlmostEqual(contrast((0, 0, 0), (255, 255, 255)), 21)
        self.assertAlmostEqual(contrast((120, 144, 160), (120, 144, 160)), 1)
        self.assertEqual(contrast((0, 0, 0), (255, 255, 255)),
                         contrast((255, 255, 255), (0, 0, 0)))

    def test_css_rgb_alpha_and_invalid_colors(self):
        self.assertEqual(parse_rgb("rgb(245, 182, 66)"), ((245., 182., 66.), 1.))
        self.assertEqual(parse_rgb("rgba(245, 182, 66, 0.8)"), ((245., 182., 66.), .8))
        for invalid in ("rgba(1, 2, 3, 0)", "rgb(256, 1, 2)", "color(display-p3 1 0 0)", "transparent"):
            self.assertIsNone(parse_rgb(invalid))

    def test_leaf_and_section_filter_uses_outline_style(self):
        leaf={"inMain":True,"inTable":False,"safe":True,"childCount":0,
              "text":"Research evidence","textShadow":"none","fill":"rgb(120, 144, 160)",
              "fg":"rgb(120, 144, 160)","backgroundImage":"none","borderWidth":"0px",
              "outlineStyle":"none","outlineWidth":"3px","before":"none","after":"none",
              "width":100,"height":20}
        self.assertTrue(eligible(leaf,"content"))
        self.assertFalse(eligible(leaf,"header"))
        self.assertFalse(eligible(leaf,"table"))
        self.assertTrue(eligible({**leaf,"inTable":True},"table"))
        self.assertFalse(eligible({**leaf,"outlineStyle":"solid"},"content"))
        self.assertFalse(eligible({**leaf,"childCount":1},"content"))
        self.assertFalse(eligible({**leaf,"safe":False},"content"))


if __name__=="__main__":
    unittest.main()
