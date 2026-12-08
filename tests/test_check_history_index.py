#!/usr/bin/env python
"""Teste pentru hook-ul check_history_index.py.

    python3 -m unittest tests/test_check_history_index.py
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from terrabit_pre_commit_hooks import check_history_index as chk  # noqa: E402

HISTORY = "## 19.0.1.2.0 (2026-12-08)\n\n- Nou.\n\n## 19.0.1.1.0 (2026-11-01)\n\n- Vechi.\n"
NEW_TEMPLATE = (
    '<div class="tab-pane" id="tb-panel-versions"><div>Versions</div>'
    '<h2 class="mt-5">{v} <span style="x">(2026-12-08)</span></h2></div>'
)
OLD_TEMPLATE = (
    '<div class="tab-pane" id="tb-panel-versions">'
    '<h2 class="fw-bold">Versions</h2><h2 class="fw-bold mt-4">{v} (2026-12-08)</h2></div>'
)


class TestCheckHistoryIndex(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def module(self, name, history=HISTORY, index=None):
        mod = Path(name)
        (mod / "readme").mkdir(parents=True)
        (mod / "static" / "description").mkdir(parents=True)
        (mod / "__manifest__.py").write_text("{}")
        if history is not None:
            (mod / "readme" / "HISTORY.md").write_text(history)
        if index is not None:
            (mod / "static" / "description" / "index.html").write_text(index)
        return mod

    def test_up_to_date_new_template(self):
        self.module("mod_a", index=NEW_TEMPLATE.format(v="19.0.1.2.0"))
        self.assertEqual(chk.main([]), 0)

    def test_up_to_date_old_template(self):
        self.module("mod_a", index=OLD_TEMPLATE.format(v="19.0.1.2.0"))
        self.assertEqual(chk.main([]), 0)

    def test_stale_page_fails(self):
        self.module("mod_a", index=NEW_TEMPLATE.format(v="19.0.1.1.0"))
        self.module("mod_b", index=OLD_TEMPLATE.format(v="19.0.1.2.0"))
        self.assertEqual(chk.check(Path("mod_a")), "mod_a: HISTORY.md 19.0.1.2.0, index.html 19.0.1.1.0")
        self.assertIsNone(chk.check(Path("mod_b")))
        self.assertEqual(chk.main([]), 1)

    def test_stale_old_template_fails(self):
        self.module("mod_a", index=OLD_TEMPLATE.format(v="19.0.1.1.0"))
        self.assertEqual(chk.main([]), 1)

    def test_hand_written_page_is_skipped(self):
        self.module("mod_a", index="<h1>Retired module</h1><h2>19.0.0.0.1</h2>")
        self.assertEqual(chk.main([]), 0)

    def test_no_history_or_no_index_is_skipped(self):
        self.module("mod_a", history=None, index=NEW_TEMPLATE.format(v="19.0.1.1.0"))
        self.module("mod_b")
        self.assertEqual(chk.main([]), 0)

    def test_filenames_limit_the_modules(self):
        self.module("mod_a", index=NEW_TEMPLATE.format(v="19.0.1.1.0"))
        self.module("mod_b", index=NEW_TEMPLATE.format(v="19.0.1.2.0"))
        self.assertEqual(chk.main(["mod_b/static/description/index.html"]), 0)
        self.assertEqual(chk.main(["mod_a/readme/HISTORY.md"]), 1)


if __name__ == "__main__":
    unittest.main()
