import copy
import datetime as dt
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build_site
import market


class CompetitionTests(unittest.TestCase):
    def setUp(self):
        self.allocation = {stock[0]: "12.5" for stock in market.PARTICIPANTS["Sari"]}
        self.points = market.validate_allocations("Sari", self.allocation)
        self.prices = {ticker: 100.0 for ticker in self.allocation}
        self.prices["VOO"] = 200.0
        self.start = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
        self.history = {"version": 1, "processed": {}, "snapshots": {}}

    def quotes(self, tickers, cutoff=None, partial=False):
        values = {ticker: {"price": self.prices[ticker], "at": self.start.isoformat(), "currency": "MXN" if ticker.endswith(".MX") else "USD"} for ticker in tickers}
        return (values, []) if partial else values

    def test_validation(self):
        self.assertEqual(sum(self.points.values()), 10000)
        for value in ("4.99", "30.01", "12.501", "NaN"):
            invalid = dict(self.allocation, XOM=value)
            with self.subTest(value=value), self.assertRaises(market.CompetitionError):
                market.validate_allocations("Sari", invalid)
        with self.assertRaises(market.CompetitionError):
            market.validate_allocations("Sari", dict(self.allocation, XOM="13"))
        with self.assertRaises(market.CompetitionError):
            market.validate_allocations("Sari", {"XOM": "100"})

    def test_initial_and_fair_single_rebalance(self):
        quotes = self.quotes([*self.points, "VOO"])
        build_site.apply_submission(self.history, "Sari", "initial", self.points, "a", "Sari-initial.json", self.start.isoformat(), quotes, self.start)
        self.assertEqual(self.history["snapshots"][market.BENCHMARK][0]["positions"]["VOO"]["entry_price"], 200)
        self.prices["XOM"] = 200
        new_points = dict(self.points, XOM=2000, T=500)
        quotes = self.quotes([*self.points, "VOO"])
        build_site.apply_submission(self.history, "Sari", "rebalance", new_points, "b", "Sari-rebalance.json", self.start.isoformat(), quotes, self.start)
        snapshots = self.history["snapshots"]["Sari"]
        self.assertEqual(len(snapshots), 2)
        self.assertAlmostEqual(snapshots[-1]["total"], 112500)
        self.assertEqual(snapshots[-1]["positions"]["XOM"]["entry_price"], 200)
        result = next(entry for entry in build_site.create_public_state(self.history, quotes, [], self.start)["entries"] if entry["name"] == "Sari")
        self.assertAlmostEqual(result["return_pct"], 12.5)
        with self.assertRaises(market.CompetitionError):
            build_site.apply_submission(self.history, "Sari", "rebalance", new_points, "c", "extra", self.start.isoformat(), quotes, self.start)

    def test_deadline_and_rebalance_before_initial(self):
        with self.assertRaises(market.CompetitionError):
            build_site.apply_submission(self.history, "Sari", "rebalance", self.points, "a", "x", self.start.isoformat(), self.quotes(self.points), self.start)
        build_site.apply_submission(self.history, "Sari", "initial", self.points, "a", "x", self.start.isoformat(), self.quotes([*self.points, "VOO"]), self.start)
        with self.assertRaises(market.CompetitionError):
            build_site.apply_submission(self.history, "Sari", "rebalance", self.points, "b", "y", self.start.isoformat(), self.quotes(self.points), self.start + market.YEAR)

    def test_files_are_validated_and_processed_ones_immutable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Sari-initial.json"
            data = {"version": 1, "participant": "Sari", "kind": "initial", "allocations": self.allocation}
            path.write_text(json.dumps(data), encoding="utf-8")
            with patch.object(build_site, "SUBMISSIONS", Path(tmp)), patch.object(build_site, "upload_time", return_value=self.start.isoformat()):
                pending = build_site.load_submissions(self.history)
                self.assertEqual(len(pending), 1)
                self.history["processed"][path.name] = pending[0][-1]
                self.assertEqual(build_site.load_submissions(self.history), [])
                path.write_text(json.dumps(data, indent=2), encoding="utf-8")
                with self.assertRaises(market.CompetitionError):
                    build_site.load_submissions(self.history)
                path.unlink()
                with self.assertRaises(market.CompetitionError):
                    build_site.load_submissions(self.history)

    def test_upload_time_comes_from_commit_adding_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "Sari-initial.json"
            path.write_text("{}", encoding="utf-8")
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "add", path.name], check=True)
            subprocess.run(["git", "-C", str(root), "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-q", "-m", "Test submission", "-m", "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"], check=True)
            with patch.object(build_site, "ROOT", root):
                timestamp = dt.datetime.fromisoformat(build_site.upload_time(path))
            self.assertIsNotNone(timestamp.utcoffset())

    def test_build_failure_does_not_persist_initial(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            history = root / "history.json"
            history.write_text(json.dumps(self.history), encoding="utf-8")
            pending = [(self.start.isoformat(), "Sari-initial.json", "Sari", "initial", self.points, "hash")]
            with patch.object(build_site, "HISTORY", history), patch.object(build_site, "load_submissions", return_value=pending), patch.object(market, "get_quotes", side_effect=market.CompetitionError("Sin precios")):
                with self.assertRaises(market.CompetitionError):
                    build_site.build()
            self.assertEqual(json.loads(history.read_text(encoding="utf-8")), self.history)

    def test_build_processes_once_and_preserves_history_on_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            submissions = root / "submissions"
            submissions.mkdir()
            history = root / "data" / "history.json"
            history.parent.mkdir()
            history.write_text(json.dumps(self.history), encoding="utf-8")
            for name in ("index.html", "style.css", "app.js"):
                (root / name).write_text("test", encoding="utf-8")
            request = {"version": 1, "participant": "Sari", "kind": "initial", "allocations": self.allocation}
            (submissions / "Sari-initial.json").write_text(json.dumps(request), encoding="utf-8")
            with patch.object(build_site, "ROOT", root), patch.object(build_site, "SUBMISSIONS", submissions), patch.object(build_site, "HISTORY", history), patch.object(build_site, "SITE", root / "_site"), patch.object(build_site, "upload_time", return_value=self.start.isoformat()), patch.object(build_site, "now", return_value=self.start), patch.object(market, "get_quotes", side_effect=self.quotes):
                build_site.build()
                saved = json.loads(history.read_text(encoding="utf-8"))
                self.assertEqual(len(saved["snapshots"]["Sari"]), 1)
                state = json.loads((root / "_site" / "data" / "state.json").read_text(encoding="utf-8"))
                self.assertFalse(state["entries"][0]["pending"])
                self.prices["XOM"] = 200
                build_site.build()
                self.assertEqual(json.loads(history.read_text(encoding="utf-8")), saved)
                state = json.loads((root / "_site" / "data" / "state.json").read_text(encoding="utf-8"))
                self.assertAlmostEqual(state["entries"][0]["value"], 112500)

    def test_public_state_missing_price_only_hides_affected_value(self):
        quotes = self.quotes([*self.points, "VOO"])
        build_site.apply_submission(self.history, "Sari", "initial", self.points, "a", "x", self.start.isoformat(), quotes, self.start)
        partial = copy.deepcopy(quotes)
        del partial["XOM"]
        state = build_site.create_public_state(self.history, partial, ["Falta XOM"], self.start)
        entries = {entry["name"]: entry for entry in state["entries"]}
        self.assertNotIn("value", entries["Sari"])
        self.assertAlmostEqual(entries[market.BENCHMARK]["value"], market.BUDGET)
        self.assertEqual(state["quote_error"], "Falta XOM")


if __name__ == "__main__":
    unittest.main()
