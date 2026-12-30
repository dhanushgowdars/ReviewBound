"""Label-safe operational summary contract without database mutations."""

from datetime import datetime, timezone
import unittest
from uuid import uuid4

from api.main import create_app
from api.services.case_queries import ReplayNotFound
from tests.test_replay_case_api import _request


class RunSummaryReadTests(unittest.TestCase):
    def test_scoped_totals_and_no_outcome_labels(self):
        replay_id = uuid4()

        class Queries:
            def run_summary(self, requested):
                if requested != replay_id:
                    raise ReplayNotFound
                return {
                    "replay_id": requested, "replay_state": "completed",
                    "playback_cursor": 6267, "expected_event_count": 6267,
                    "released_cases": 62, "decisions_recorded": 3,
                    "outcomes_revealed": 2,
                    "completed_at": datetime(2026, 12, 3, tzinfo=timezone.utc),
                }

        app = create_app()
        app.state.case_queries = Queries()
        app.state.main_is_synthetic = False  # The fake has no database for the guard to check (TB-3).
        status, result = _request(app, "GET", f"/replays/{replay_id}/summary")
        self.assertEqual(status, 200)
        self.assertEqual((result["released_cases"], result["decisions_recorded"],
                          result["outcomes_revealed"]), (62, 3, 2))
        self.assertFalse({"historical_outcome", "label", "transaction_id"} & result.keys())
        status, _ = _request(app, "GET", f"/replays/{uuid4()}/summary")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
