"""Historical decisions and reveals take the same input limits as the synthetic demo's.

The demo caps a decision's reason at 2,000 characters, the Idempotency-Key at 200 and the body at
16 KB (api/demo_schemas.py, api/routes/demo.py). The historical routes accepted a 2 MB reason and a
20,000-character key. Each limit here is accepted at the limit, refused one over, and a refusal
saves nothing. Public CI only: every payment is invented (tests/test_investigation.py).

Uses the T2b demo and historical databases (REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL and
REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL), as tests/test_demo_sessions.py does.
"""

from __future__ import annotations

import json
import unittest

from api.db import connect
from api.schemas import MAX_DECISION_BODY_BYTES, MAX_DECISION_REASON, MAX_IDEMPOTENCY_KEY
from test_demo_sessions import HISTORICAL_DSN, Browser, new_key
from test_investigation import InvestigationCase

TABLES = ("analyst_decisions", "outcome_reveals", "audit_events", "idempotency_requests")


class DecisionLimitTests(InvestigationCase):
    def setUp(self):
        super().setUp()
        self.case = self.historical_cases()[0]["recommendation_id"]
        self.browser = Browser(self.app)

    def stored(self):
        with connect(HISTORICAL_DSN) as connection:
            return {table: connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                    for table in TABLES}

    def decide(self, reason="Amount is far above usual.", key=None, body=None, headers=None):
        payload = {"replay_id": self.run, "action": "investigate", "reason": reason}
        return self.browser.send("POST", f"/cases/{self.case}/decisions", payload,
                                 {"Idempotency-Key": key or new_key(), **(headers or {})}, body)

    def reveal(self, key=None, body=None):
        return self.browser.send("POST", f"/cases/{self.case}/reveal", {"replay_id": self.run},
                                 {"Idempotency-Key": key or new_key()}, body)

    def refused(self, status, answer, expected, before):
        self.assertEqual(expected, status, answer)
        self.assertEqual(before, self.stored(), "a refused request saved something")

    def test_a_reason_at_the_limit_is_saved_and_one_character_more_is_refused(self):
        before = self.stored()
        self.refused(*self.decide(reason="a" * (MAX_DECISION_REASON + 1)), 422, before)
        self.refused(*self.decide(reason="a" * 2_000_000), 413, before)
        status, saved = self.decide(reason="a" * MAX_DECISION_REASON)
        self.assertEqual(200, status, saved)
        self.assertEqual(MAX_DECISION_REASON, len(saved["reason"]))
        self.assertEqual(before["analyst_decisions"] + 1, self.stored()["analyst_decisions"])

    def test_an_idempotency_key_at_the_limit_works_and_one_more_is_refused_for_both_routes(self):
        before = self.stored()
        self.refused(*self.decide(key="k" * (MAX_IDEMPOTENCY_KEY + 1)), 422, before)
        self.refused(*self.decide(key="k" * 20_000), 422, before)
        status, saved = self.decide(key="d" * MAX_IDEMPOTENCY_KEY)
        self.assertEqual(200, status, saved)
        before = self.stored()
        self.refused(*self.reveal(key="r" * (MAX_IDEMPOTENCY_KEY + 1)), 422, before)
        status, revealed = self.reveal(key="r" * MAX_IDEMPOTENCY_KEY)
        self.assertEqual(200, status, revealed)
        # The same key at the limit is still an exact repeat, not a second reveal.
        self.assertEqual((200, revealed), self.reveal(key="r" * MAX_IDEMPOTENCY_KEY))

    def test_a_body_at_16_kb_is_read_and_one_byte_more_is_refused(self):
        raw = json.dumps({"replay_id": self.run, "action": "dismiss", "reason": "Seen."}).encode()
        # JSON allows spaces between values, so the same request can be padded to any size.
        at_limit = raw + b" " * (MAX_DECISION_BODY_BYTES - len(raw))
        over = at_limit + b" "
        before = self.stored()
        self.refused(*self.decide(body=over), 413, before)
        status, saved = self.decide(body=at_limit)
        self.assertEqual(200, status, saved)
        self.assertEqual("Seen.", saved["reason"])
        before = self.stored()
        reveal = json.dumps({"replay_id": self.run}).encode()
        self.refused(*self.reveal(body=reveal + b" " * (MAX_DECISION_BODY_BYTES + 1 - len(reveal))),
                     413, before)
        self.assertEqual(200, self.reveal(body=reveal + b" " * (MAX_DECISION_BODY_BYTES - len(reveal)))[0])

    def test_a_body_whose_length_header_is_small_but_is_large_is_still_refused(self):
        raw = json.dumps({"replay_id": self.run, "action": "dismiss", "reason": "Seen."}).encode()
        before = self.stored()
        status, answer = self.decide(body=raw + b" " * MAX_DECISION_BODY_BYTES,
                                     headers={"content-length": str(len(raw))})
        self.refused(status, answer, 413, before)

    def test_the_demo_and_historical_limits_are_the_same(self):
        from api.demo_schemas import MAX_REASON
        from api.routes.demo import MAX_BODY_BYTES
        self.assertEqual((MAX_REASON, MAX_BODY_BYTES), (MAX_DECISION_REASON, MAX_DECISION_BODY_BYTES))
        self.assertEqual(200, MAX_IDEMPOTENCY_KEY)


if __name__ == "__main__":
    unittest.main()
