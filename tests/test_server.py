"""Tests for server request parameter handling."""
import unittest

from draftdesk.server import filters_from


class ServerTest(unittest.TestCase):
    def test_filters_reject_negative_last_n(self):
        with self.assertRaisesRegex(ValueError, "last_n must be non-negative"):
            filters_from({"last_n": ["-1"]})


if __name__ == "__main__":
    unittest.main()