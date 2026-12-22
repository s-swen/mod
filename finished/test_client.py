import unittest
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from pathlib import Path
from service import ReviewService
from models import ServiceError


class Cases(unittest.TestCase):
    """Visible behavior checks for review-moderation."""

    def error(self, expected_status, code, fn, *args, **kwargs):
        with self.assertRaises(ServiceError) as ctx:
            fn(*args, **kwargs)
        self.assertEqual(
            (ctx.exception.status, ctx.exception.code), (expected_status, code)
        )

    def test_clean_review(self):
        """Saves an approved review and returns it on lookup."""
        service = ReviewService(lambda text: "spam" not in text)
        first_result = service.create("alice", "Useful product")
        self.assertEqual(service.get(first_result["id"]), first_result)

    def test_rejected_review(self):
        """Rejects disallowed content and records one strike."""
        service = ReviewService(lambda _: False)
        self.error(422, "content_rejected", service.create, "alice", "spam")
        self.assertEqual(service.user_state("alice")["strikes"], 1)

    def test_edit(self):
        """Increments the review version after a successful edit."""
        service = ReviewService(lambda _: True)
        first_result = service.create("alice", "First")
        self.assertEqual(
            service.edit(first_result["id"], "alice", "Updated")["version"], 2
        )


if __name__ == "__main__":
    unittest.main()
