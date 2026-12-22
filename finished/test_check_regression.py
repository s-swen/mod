import threading
import unittest

from models import ServiceError
from service import ReviewService


class CheckerFailureTests(unittest.TestCase):
    def test_check_raises_503_when_checker_raises(self):
        """_check turns a checker exception into checker_unavailable."""

        def broken_checker(_):
            raise RuntimeError("checker is down")

        service = ReviewService(broken_checker)
        with self.assertRaises(ServiceError) as ctx:
            service._check("alice", "Some content")
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(ctx.exception.code, "checker_unavailable")


class StrikeProgressionTests(unittest.TestCase):
    def test_strikes_accumulate_then_block_further_writes(self):
        """A new user gets one strike per rejected create, then is blocked."""
        service = ReviewService(lambda text: "spam" not in text)

        for expected_strikes in (1, 2, 3):
            with self.assertRaises(ServiceError) as ctx:
                service.create("mallory", "spam")
            self.assertEqual(ctx.exception.status, 422)
            self.assertEqual(ctx.exception.code, "content_rejected")
            self.assertEqual(service.user_state("mallory")["strikes"], expected_strikes)

        self.assertTrue(service.user_state("mallory")["flagged"])

        with self.assertRaises(ServiceError) as ctx:
            service.create("mallory", "spam")
        self.assertEqual(ctx.exception.status, 403)
        self.assertEqual(ctx.exception.code, "user_blocked")
        self.assertEqual(service.user_state("mallory")["strikes"], 3)


class EditVersionTests(unittest.TestCase):
    def test_edit_increments_version_on_success(self):
        """A successful edit bumps the version by one."""
        service = ReviewService(lambda text: "spam" not in text)
        review = service.create("alice", "First")
        self.assertEqual(review["version"], 1)

        edited = service.edit(review["id"], "alice", "Updated")
        self.assertEqual(edited["version"], 2)
        self.assertEqual(service.get(review["id"])["version"], 2)

    def test_edit_rejected_keeps_version_and_content(self):
        """A checker rejection leaves the stored version and content unchanged."""
        service = ReviewService(lambda text: "spam" not in text)
        review = service.create("alice", "First")
        service.edit(review["id"], "alice", "Updated")

        with self.assertRaises(ServiceError) as ctx:
            service.edit(review["id"], "alice", "spam")
        self.assertEqual(ctx.exception.status, 422)
        self.assertEqual(ctx.exception.code, "content_rejected")

        stored = service.get(review["id"])
        self.assertEqual(stored["version"], 2)
        self.assertEqual(stored["content"], "Updated")


class CreateIdTests(unittest.TestCase):
    def test_rejected_create_does_not_consume_id(self):
        """A rejected create leaves the next ID available."""
        service = ReviewService(lambda text: "spam" not in text)
        with self.assertRaises(ServiceError):
            service.create("alice", "spam")

        review = service.create("bob", "Useful product")
        self.assertEqual(review["id"], 1)


class CreateConcurrencyTests(unittest.TestCase):
    def test_concurrent_bad_creates_stop_at_three_strikes(self):
        """Four concurrent bad writes: three rejections, then one blocked."""
        calls = []

        def checker(text):
            calls.append(text)
            return False

        service = ReviewService(checker)
        results = []

        def attempt():
            try:
                service.create("mallory", "spam")
                results.append("ok")
            except ServiceError as exc:
                results.append(exc.code)

        threads = [threading.Thread(target=attempt) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(
            sorted(results),
            ["content_rejected", "content_rejected", "content_rejected", "user_blocked"],
        )
        self.assertEqual(len(calls), 3)
        self.assertEqual(service.user_state("mallory")["strikes"], 3)


class InvalidInputTests(unittest.TestCase):
    BAD_VALUES = ["", " ", "\t\n", "\x1c", "\u3000"]

    def test_create_rejects_blank_user_or_content(self):
        """create raises invalid_input for empty or whitespace-only strings."""
        service = ReviewService(lambda text: True)
        for value in self.BAD_VALUES:
            with self.subTest(field="user", value=value):
                with self.assertRaises(ServiceError) as ctx:
                    service.create(value, "Useful product")
                self.assertEqual(ctx.exception.status, 400)
                self.assertEqual(ctx.exception.code, "invalid_input")
            with self.subTest(field="content", value=value):
                with self.assertRaises(ServiceError) as ctx:
                    service.create("alice", value)
                self.assertEqual(ctx.exception.status, 400)
                self.assertEqual(ctx.exception.code, "invalid_input")

    def test_edit_rejects_blank_user_or_content(self):
        """edit raises invalid_input for empty or whitespace-only strings."""
        service = ReviewService(lambda text: True)
        review = service.create("alice", "First")
        for value in self.BAD_VALUES:
            with self.subTest(field="user", value=value):
                with self.assertRaises(ServiceError) as ctx:
                    service.edit(review["id"], value, "Updated")
                self.assertEqual(ctx.exception.status, 400)
                self.assertEqual(ctx.exception.code, "invalid_input")
            with self.subTest(field="content", value=value):
                with self.assertRaises(ServiceError) as ctx:
                    service.edit(review["id"], "alice", value)
                self.assertEqual(ctx.exception.status, 400)
                self.assertEqual(ctx.exception.code, "invalid_input")


class CheckerInputTests(unittest.TestCase):
    def test_checker_receives_original_content_unmodified(self):
        """The checker gets the exact content, including whitespace and case."""
        received = []

        def checker(text):
            received.append(text)
            return True

        service = ReviewService(checker)
        content = "  Spam Review \t\n"
        review = service.create("alice", content)

        self.assertEqual(received, [content])
        self.assertEqual(review["content"], content)


class ContentPersistenceTests(unittest.TestCase):
    def test_create_saves_allowed_and_not_rejected_content(self):
        """An allowed create is stored; a rejected create stores nothing."""
        service = ReviewService(lambda text: "spam" not in text)
        allowed = service.create("alice", "Useful")
        self.assertEqual(service.get(allowed["id"])["content"], "Useful")

        with self.assertRaises(ServiceError):
            service.create("bob", "spam")
        with self.assertRaises(ServiceError) as ctx:
            service.get(2)
        self.assertEqual(ctx.exception.code, "review_not_found")

    def test_edit_saves_allowed_and_not_rejected_content(self):
        """An allowed edit replaces the content; a rejected edit leaves it alone."""
        service = ReviewService(lambda text: "spam" not in text)
        review = service.create("alice", "First")

        service.edit(review["id"], "alice", "Updated")
        self.assertEqual(service.get(review["id"])["content"], "Updated")

        with self.assertRaises(ServiceError):
            service.edit(review["id"], "alice", "spam")
        stored = service.get(review["id"])
        self.assertEqual(stored["content"], "Updated")
        self.assertEqual(stored["version"], 2)


class SharedStrikeTests(unittest.TestCase):
    def test_strikes_from_create_and_edit_count_together(self):
        """Rejected creates and rejected edits add to the same strike count."""
        service = ReviewService(lambda text: "spam" not in text)
        review = service.create("alice", "First")

        with self.assertRaises(ServiceError):
            service.create("alice", "spam")
        self.assertEqual(service.user_state("alice")["strikes"], 1)

        with self.assertRaises(ServiceError):
            service.edit(review["id"], "alice", "spam")
        self.assertEqual(service.user_state("alice")["strikes"], 2)

        with self.assertRaises(ServiceError) as ctx:
            service.create("alice", "spam")
        self.assertEqual(ctx.exception.code, "content_rejected")
        self.assertEqual(service.user_state("alice")["strikes"], 3)
        self.assertTrue(service.user_state("alice")["flagged"])

        with self.assertRaises(ServiceError) as ctx:
            service.edit(review["id"], "alice", "Updated")
        self.assertEqual(ctx.exception.code, "user_blocked")


class OwnershipOrderTests(unittest.TestCase):
    def test_non_owner_edit_fails_before_checker_runs(self):
        """A non-owner edit raises forbidden without calling the checker."""
        calls = []

        def checker(text):
            calls.append(text)
            return True

        service = ReviewService(checker)
        review = service.create("alice", "First")
        calls.clear()

        with self.assertRaises(ServiceError) as ctx:
            service.edit(review["id"], "bob", "Hijacked")
        self.assertEqual(ctx.exception.status, 403)
        self.assertEqual(ctx.exception.code, "forbidden")
        self.assertEqual(calls, [])
        self.assertEqual(service.get(review["id"])["content"], "First")
        self.assertEqual(service.get(review["id"])["version"], 1)


class CheckerFailurePreservesStateTests(unittest.TestCase):
    def test_checker_failure_keeps_reviews_and_strikes(self):
        """A checker exception leaves reviews, strikes and IDs unchanged."""
        state = {"down": False}

        def checker(text):
            if state["down"]:
                raise RuntimeError("checker is down")
            return "spam" not in text

        service = ReviewService(checker)
        review = service.create("alice", "First")
        with self.assertRaises(ServiceError):
            service.create("alice", "spam")
        strikes_before = service.user_state("alice")["strikes"]

        state["down"] = True
        with self.assertRaises(ServiceError) as ctx:
            service.edit(review["id"], "alice", "Updated")
        self.assertEqual(ctx.exception.code, "checker_unavailable")
        with self.assertRaises(ServiceError) as ctx:
            service.create("bob", "Useful")
        self.assertEqual(ctx.exception.code, "checker_unavailable")

        self.assertEqual(service.user_state("alice")["strikes"], strikes_before)
        self.assertEqual(service.user_state("bob")["strikes"], 0)
        stored = service.get(review["id"])
        self.assertEqual(stored["content"], "First")
        self.assertEqual(stored["version"], 1)

        state["down"] = False
        next_review = service.create("carol", "Fine")
        self.assertEqual(next_review["id"], 2)


if __name__ == "__main__":
    unittest.main()
