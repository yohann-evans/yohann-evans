import json
import sys
import unittest
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from github_data import Language, ProfileData, Project, aggregate_languages, compute_streaks, weekly_totals
from render import LAYOUTS, render


def calendar(*counts):
    return {date(2026, 12, 28) + timedelta(days=i): c for i, c in enumerate(counts)}


def repo(**sizes):
    return {"languages": {"edges": [{"size": s, "node": {"name": k, "color": None}} for k, s in sizes.items()]}}


class Streaks(unittest.TestCase):
    def check(self, counts, current, longest):
        result = compute_streaks(calendar(*counts))
        self.assertEqual((result[0].days, result[1].days), (current, longest))

    def test_streaks(self):
        self.check([], 0, 0)
        self.check([0, 0], 0, 0)
        self.check([1, 1, 0, 1], 1, 2)
        self.check([1, 2, 3, 0], 3, 3)  # nothing yet today
        self.check([1, 2, 0, 0], 0, 2)  # a full day missed
        self.check([1, 1, 1, 1, 1, 1], 6, 6)  # across New Year


class Weeks(unittest.TestCase):
    def test_windows_end_today(self):
        days = calendar(1, 1, 1, 1, 1, 1, 1, 5)
        self.assertEqual(weekly_totals(days, date(2027, 1, 4), 3), [0, 1, 11])


class Languages(unittest.TestCase):
    def test_bytes_are_summed_across_repositories(self):
        result = aggregate_languages([repo(C=100, Python=50), repo(Python=250)], 6)
        self.assertEqual([(x.name, x.share) for x in result], [("Python", 0.75), ("C", 0.25)])

    def test_overflow_is_grouped(self):
        result = aggregate_languages([repo(A=5, B=3, C=1, D=1)], 3)
        self.assertEqual([x.name for x in result], ["A", "B", "Other"])
        self.assertAlmostEqual(sum(x.share for x in result), 1)

    def test_no_code(self):
        self.assertEqual(aggregate_languages([repo()], 6), [])


class Rendering(unittest.TestCase):
    def test_svg_is_valid_with_and_without_data(self):
        config = json.loads((ROOT / "config/profile.json").read_text(encoding="utf-8"))
        full = ProfileData(
            lifetime=1234, weekly=[0, 3, 1], updated=date(2026, 12, 31),
            languages=[Language("C<&", "#555", 1.0)], projects=[Project("A&B", "x < y", "")])
        for data in (ProfileData(), full):
            for layout in LAYOUTS:
                ET.fromstring(render(layout, config, data))


if __name__ == "__main__":
    unittest.main()
