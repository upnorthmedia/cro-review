"""Unit tests for browser context configuration in capture_screenshot.py.

Mobile/tablet captures must emulate real devices (user agent, touch,
is_mobile) — viewport size alone renders desktop-in-a-narrow-window on
sites that adapt on UA or touch capability.
"""

import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "vendor", "seo-scripts"))

import capture_screenshot  # noqa: E402


class BrowserContextKwargs(unittest.TestCase):
    def test_mobile_emulates_a_real_device(self):
        kw = capture_screenshot.browser_context_kwargs("mobile")
        self.assertEqual(kw["viewport"], {"width": 375, "height": 812})
        self.assertEqual(kw["device_scale_factor"], 2)
        self.assertTrue(kw["is_mobile"])
        self.assertTrue(kw["has_touch"])
        self.assertIn("iPhone", kw["user_agent"])

    def test_tablet_emulates_a_touch_device(self):
        kw = capture_screenshot.browser_context_kwargs("tablet")
        self.assertEqual(kw["viewport"], {"width": 768, "height": 1024})
        self.assertTrue(kw["has_touch"])
        self.assertIn("iPad", kw["user_agent"])

    def test_desktop_stays_desktop(self):
        kw = capture_screenshot.browser_context_kwargs("desktop")
        self.assertEqual(kw["viewport"], {"width": 1920, "height": 1080})
        self.assertEqual(kw["device_scale_factor"], 1)
        self.assertNotIn("is_mobile", kw)
        self.assertNotIn("user_agent", kw)

    def test_unknown_viewport_raises(self):
        with self.assertRaises(KeyError):
            capture_screenshot.browser_context_kwargs("watch")


if __name__ == "__main__":
    unittest.main()
