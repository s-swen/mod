from __future__ import annotations

from _thread import RLock as RLockType
from collections.abc import Callable
from copy import deepcopy
from threading import RLock
from typing import TypedDict

from models import ServiceError


class Review(TypedDict):
    id: int
    user: str
    content: str
    version: int


class UserState(TypedDict):
    strikes: int
    flagged: bool


class ReviewService:
    def __init__(self, checker: Callable[[str], bool]) -> None:
        self._checker: Callable[[str], bool] = checker
        self._reviews: dict[int, Review] = {}
        self._strikes: dict[str, int] = {}
        self._next_id: int = 1
        self._lock: RLockType = RLock()

    def user_state(self, user: str) -> UserState:
        if not isinstance(user, str) or not user.strip():
            raise ServiceError(400, "invalid_input")
        with self._lock:
            strikes: int = self._strikes.get(user, 0)
            return {"strikes": strikes, "flagged": strikes >= 3}

    def get(self, review_id: int) -> Review:
        with self._lock:
            if review_id not in self._reviews:
                raise ServiceError(404, "review_not_found")
            return deepcopy(self._reviews[review_id])

    def _check(self, user: str, content: str) -> None:
        with self._lock:
            if (
                not isinstance(user, str)
                or not user.strip()
                or not isinstance(content, str)
                or not content.strip()
            ):
                raise ServiceError(400, "invalid_input")

            if self._strikes.get(user, 0) >= 3:
                raise ServiceError(403, "user_blocked")

            try:
                allowed: bool = self._checker(content)
            except Exception as exc:
                raise ServiceError(503, "checker_unavailable") from exc

            if not allowed:
                strikes: int = self._strikes.get(user, 0)
                self._strikes[user] = strikes + 1
                raise ServiceError(422, "content_rejected")

    def create(self, user: str, content: str) -> Review:
        with self._lock:
            self._check(user, content)
            review: Review = {
                "id": self._next_id,
                "user": user,
                "content": content,
                "version": 1,
            }
            self._reviews[review["id"]] = review
            self._next_id += 1
            return deepcopy(review)

    def edit(self, review_id: int, user: str, content: str) -> Review:
        with self._lock:
            if (
                not isinstance(user, str)
                or not user.strip()
                or not isinstance(content, str)
                or not content.strip()
            ):
                raise ServiceError(400, "invalid_input")

            review: Review = self.get(review_id)
            if review["user"] != user:
                raise ServiceError(403, "forbidden")

            self._check(user, content)
            review["version"] += 1
            review["content"] = content
            self._reviews[review_id] = review
            return deepcopy(review)
