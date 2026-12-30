"""The documented page limits of the lab's list answers are enforced (api/schemas.py PageLimit, PageOffset).

`limit` is 1 to 100 and `offset` is 0 or more, as typed since phase 3. Before 28 December 2026 FastAPI
dropped these limits, so `limit=-1` or `limit=1000` was accepted. Invented data only.

Uses the T2b demo and historical databases (REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL and
REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL), as tests/test_demo_sessions.py does.
"""

from __future__ import annotations

from urllib.parse import urlencode
import unittest

from test_demo_sessions import DemoSessionCase
from test_investigation import InvestigationCase

REFUSED = ({"limit": 0}, {"limit": -1}, {"limit": 101}, {"limit": 1000}, {"limit": 10 ** 30},
           {"limit": "abc"}, {"limit": "1.5"}, {"offset": -1}, {"offset": "x"})
ACCEPTED = ({"limit": 1}, {"limit": 100}, {"offset": 0}, {}, {"limit": 1, "offset": 10 ** 6})


class HistoricalPageLimitTests(InvestigationCase):
    def routes(self):
        return (("/cases", {"replay_id": self.run}), (f"/replays/{self.run}/events", {}),
                (f"/replays/{self.run}/missed-cases", {}))

    def test_values_outside_the_documented_limits_are_refused(self):
        for path, base in self.routes():
            for query in REFUSED:
                with self.subTest(path=path, query=query):
                    status, body = self.get(path, **base, **query)
                    self.assertEqual((422, {"detail": "request validation failed"}), (status, body))

    def test_values_at_the_limits_still_answer(self):
        self.historical_cases()
        for path, base in self.routes():
            for query in ACCEPTED:
                with self.subTest(path=path, query=query):
                    status, body = self.get(path, **base, **query)
                    # The missed cases answer 409 until the run is completed; that is not a page refusal.
                    self.assertIn(status, (200, 409), body)
                    if status == 200:
                        self.assertLessEqual(len(body["items"]), query.get("limit", 100))

    def test_a_full_page_holds_at_most_one_hundred(self):
        status, body = self.get(f"/replays/{self.run}/events", limit=100)
        self.assertEqual(200, status, body)
        self.assertEqual(100, len(body["items"]))


class DemoPageLimitTests(DemoSessionCase):
    def test_values_outside_the_documented_limits_are_refused_and_nothing_else_changes(self):
        browser, session, run, cases = self.visitor()
        for path in (f"/demo/runs/{run}/cases", f"/demo/runs/{run}/missed-cases"):
            for query in REFUSED:
                with self.subTest(path=path, query=query):
                    status, body = browser.send("GET", f"{path}?{urlencode(query)}")
                    self.assertEqual(422, status, body)
        status, page = browser.send("GET", f"/demo/runs/{run}/cases?limit=100")
        self.assertEqual(200, status, page)
        self.assertEqual(len(cases), len(page["items"]))

    def test_values_at_the_limits_still_answer(self):
        browser, session, run, cases = self.visitor()
        for query in ACCEPTED:
            with self.subTest(query=query):
                status, body = browser.send("GET", f"/demo/runs/{run}/cases?{urlencode(query)}")
                self.assertEqual(200, status, body)


if __name__ == "__main__":
    unittest.main()
