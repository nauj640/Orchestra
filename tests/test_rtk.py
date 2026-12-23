import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "global/skills/orquestar"))
import analytics
import audit_report


def report(commands, before, saved):
    return json.dumps({"summary": {"total_commands": commands, "total_input": before, "total_output": before - saved,
                                   "total_saved": saved, "avg_savings_pct": 1.0}})


@unittest.skipIf(os.name == "nt", "The stand-in rtk is a shell script")
class RtkTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.project, self.bin = base / "project", base / "bin"
        self.project.mkdir()
        self.bin.mkdir()
        analytics.RTK_CACHE.clear()

    def fake(self, output, folder=None, code=0):
        tool = (folder or self.bin) / "rtk"
        tool.write_text(f"#!/bin/sh\n[ \"$*\" = 'gain --project --format json' ] || exit 9\ncat <<'END'\n{output}\nEND\nexit {code}\n")
        tool.chmod(0o755)
        return patch.dict(os.environ, {"PATH": str(tool.parent) + os.pathsep + "/bin:/usr/bin"})

    def test_reports_only_what_rtk_recorded(self):
        with self.fake(report(6, 4105, 1939)):
            self.assertEqual(analytics.rtk_gain(self.project),
                             {"status": "ok", "commands": 6, "before": 4105, "saved": 1939})

    def test_missing_data_is_never_a_number(self):
        with patch.dict(os.environ, {"PATH": str(self.bin)}):
            self.assertEqual(analytics.rtk_gain(self.project, max_age=0), {"status": "absent"})
        for output, status, code in ((report(0, 0, 0), "empty", 0), ("not json", "unreadable", 0),
                                     (report(1, 10, 20), "unreadable", 0), (report(1, 10, 5), "unreadable", 1),
                                     ('{"summary":{"total_commands":"6"}}', "unreadable", 0)):
            with self.fake(output, code=code):
                self.assertEqual(analytics.rtk_gain(self.project, max_age=0), {"status": status}, output)

    def test_never_runs_a_program_from_the_project(self):
        with self.fake(report(1, 10, 5), folder=self.project):
            self.assertEqual(analytics.rtk_gain(self.project), {"status": "absent"})

    def test_answers_from_cache_between_polls(self):
        with self.fake(report(1, 10, 5)):
            analytics.rtk_gain(self.project)
        with self.fake(report(2, 10, 5)):
            self.assertEqual(analytics.rtk_gain(self.project)["commands"], 1)
            self.assertEqual(analytics.rtk_gain(self.project, max_age=0)["commands"], 2)


class RtkReportTest(unittest.TestCase):
    def test_exported_audit_labels_the_estimate(self):
        line = audit_report.rtk_line({"status": "ok", "commands": 6, "before": 4105, "saved": 1939})
        self.assertIn("~1939", line)
        self.assertIn("no consumo medido", line)
        for missing in (None, {"status": "absent"}, {"status": "empty"}):
            self.assertEqual(audit_report.rtk_line(missing), "Ahorro RTK · s/d")


if __name__ == "__main__":
    unittest.main()
