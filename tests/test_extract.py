"""Tests for extracting draft events from a synthetic feed."""
import json
import tempfile
import unittest
from pathlib import Path

import zstandard

from draftdesk.extract import read_feed


class ExtractTest(unittest.TestCase):
    def test_read_feed_keeps_only_draft_events(self):
        envelope = {
            "occurredAt": "2026-01-01T00:00:00Z",
            "events": [
                {
                    "type": "team-banned-character",
                    "seriesStateDelta": {
                        "games": [{"id": "game-1", "draftActions": [{"sequenceNumber": 1}]}]
                    },
                    "actor": {"id": "team-1"},
                    "target": {"id": "champion-1", "stateDelta": {"name": "Aatrox"}},
                },
                {"type": "game-started"},
                {
                    "type": "team-picked-character",
                    "seriesStateDelta": {
                        "games": [{"id": "game-1", "draftActions": [{"sequenceNumber": 2}]}]
                    },
                    "actor": {"id": "team-2"},
                    "target": {"id": "champion-2", "state": {"name": "Ahri"}},
                },
            ],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            feed_path = Path(temp_dir) / "synthetic.jsonl.zst"
            compressed = zstandard.ZstdCompressor().compress((json.dumps(envelope) + "\n").encode("utf-8"))
            feed_path.write_bytes(compressed)

            actions = read_feed(str(feed_path))

        self.assertEqual(
            [
                (action["kind"], action["team_id"], action["champion"], action["seq"], action["game_id"])
                for action in actions
            ],
            [
                ("ban", "team-1", "Aatrox", 1, "game-1"),
                ("pick", "team-2", "Ahri", 2, "game-1"),
            ],
        )


if __name__ == "__main__":
    unittest.main()