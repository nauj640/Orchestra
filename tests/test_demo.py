import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_demo


class DemoTest(unittest.TestCase):
    def test_published_demo_matches_the_real_page(self):
        self.assertEqual(build_demo.OUTPUT.read_text(encoding="utf-8"), build_demo.build(),
                         "Ejecuta: python scripts/build_demo.py")

    def test_fixture_holds_only_invented_data(self):
        text = build_demo.FIXTURE.read_text(encoding="utf-8")
        for private in ("/tmp/", "/root", "/Users/", "C:\\\\", "AIza", "gsk_", "sk-or-", "@gmail"):
            self.assertNotIn(private, text)
        for project in json.loads(text)["board"]["projects"]:
            self.assertTrue(project["root"].startswith("/home/demo/"))

    def test_a_moved_anchor_stops_the_build(self):
        with self.assertRaisesRegex(ValueError, "mission.html cambió"):
            build_demo.replace("<p></p>", "<main>", "x")


if __name__ == "__main__":
    unittest.main()
