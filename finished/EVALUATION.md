# 📝 Comment Moderation — Evaluation

🔗 [LeetCode Project: Comment Moderation](https://leetcode.com/project/?detail=review-moderation)

**Python 3.11**  
**Submitted:** Dec 22, 2026 19:31  
**Time spent:** 1hr 25m 20s  
**Agent exchanges:** 23

---

## 🏆 Overall Score

# 96 / 100 pts

**Was this project helpful?**

0

All 18 hidden tests pass and the visible tests are green; your `service.py` matches the contract on ordering, atomicity, exact-content checks and checker-failure handling. The strongest point is your self-written regression suite covering concurrency and failure preservation, plus your own corrections of the flag threshold and content passing. The main thing to improve is your design reasoning answers: the timeout answer omits the `checker_unavailable` mapping and fail-open trade-off, and the durability answer lacks retry deduplication and flag durability.

---

## 💻 Code behavior

**50 / 50 pts**

**18 of 18 passed**

All (18) · Failed (0) · Passed (18)

**Required behavior checks for review-moderation. 18/18**

| Result | Test | Time |
|---|---|---:|
| ✅ Passed | Passes original content to the checker once and preserves it in the saved review\. | 5ms |
| ✅ Passed | Saves approved reviews with successive IDs and makes them retrievable. | 6ms |
| ✅ Passed | Passes the exact edited content to the checker once. | 3ms |
| ✅ Passed | Rejects invalid state-query users while preserving exact IDs, strikes and checker calls. | 3ms |
| ✅ Passed | Rejects invalid users and content before calling the checker. | 7ms |
| ✅ Passed | Accumulates strikes across rejections without consuming review IDs. | 6ms |
| ✅ Passed | Records a rejected edit as a strike without changing the saved review\. | 5ms |
| ✅ Passed | Keeps one user's strikes separate from another user's state. | 6ms |
| ✅ Passed | Preserves a prior strike after a successful clean write. | 3ms |
| ✅ Passed | Limits concurrent rejected writes to three checker calls and three strikes and blocks the remaining requests. | 250ms |
| ✅ Passed | Flags the third rejection and blocks later creates and edits without checker calls. | 3ms |
| ✅ Passed | Saves edited content and increments the version even when content is unchanged. | 6ms |
| ✅ Passed | Edit validation precedes existence, ownership, blocking and checker calls. | 8ms |
| ✅ Passed | Create, get, edit and state responses are detached from saved data. | 8ms |
| ✅ Passed | Propagates a fatal checker failure unchanged without saving a review or adding a strike. | 8ms |
| ✅ Passed | Reports checker unavailability without saving a review or adding a strike. | 12ms |
| ✅ Passed | Keeps the saved review and strikes unchanged when the checker fails during an edit. | 5ms |
| ✅ Passed | Preserves the next review ID after a checker failure. | 9ms |

---

## 🧹 Code quality

**20 / 20 pts**

Your `service.py` keeps the whole check sequence inside `with self._lock` in `create` and `edit`, so the flag check, checker outcome and strike increment form one atomic section, rejects raise 503 before any mutation, and snapshots are deep-copied on every write and read. The validation order in `edit` matches the contract.

---

## 🧭 Judgment & direction

**9.5 / 10 pts**

You set and steered every contract boundary yourself: you directed the 503 mapping for checker exceptions, questioned the separate flag set and had it reverted, asked whether `content.lower()` was allowed and had the checker receive the exact content, and specified the version bump on successful edits.

- You also ordered the regression scenarios one by one, from strike accumulation to ownership order to failure preservation, instead of accepting the agent's summaries unchecked.

**Deductions:** at T+25:40 you asked `_check` to flag the user rather than pointing at the threshold in `user_state`, which let the agent introduce a separate flag set that broke the file until you corrected it.

---

## 🔍 First-hand verification

**9.2 / 10 pts**

You ran the suite after every edit, read the failures (the `test_edit` version mismatch and the flag assertion), and re-ran until clean, including the final `.theia/run_tests.sh` run. Your own regression tests go beyond the visible ones with a four-thread concurrency check and checker-failure state preservation.

**Deductions:** no regression test makes the checker raise a fatal interrupt-level error to confirm it propagates, and `SharedStrikeTests` checks `user_blocked` for the later edit without asserting the checker was not called.

---

## 🧠 Design reasoning

**6.8 / 10 pts**

**Q168 / 100 pts**

### Question

Explain the atomic boundary between a rejected edit and a saved strike.

### Your answer

the create get edit use the same lock, so the read, modify and write sequence is protected and atomic, if an edit fail the input validation, a strike remains the same, if the user is blocked or the check is unavailable, the strike remains the same. if an edit isn't allowed by the checker, the read of the current strike, increment and write happened within the same lock, so concurrent edit doesn't interfere with either other, we will never see a partially editted state.

### Feedback

You correctly describe that the read of the strike count, the increment and the write happen under the same lock, so concurrent rejections cannot interleave and validation, blocking or unavailability leave strikes unchanged. **Missing:** stating that a rejected edit leaves the prior content and version unchanged, and that the flag check under the same lock caps concurrent rejections at three.

---

**Q262 / 100 pts**

### Question

How would a remote checker timeout affect the write contract?

### Your answer

we currently don't catch timeout, and since the checker method is called within the lock, so the our review service will become unavailable for other create and edit, so ideally I would wrap the checker call in a timeout, and have our service throw timeout exception, and don't update the review and strikes. So that we don't hold the lock for too long, this helps with throughput and overall latency.

### Feedback

You correctly identify that the checker runs inside the lock, that a long call blocks other writes, and that a timeout should be bounded and leave reviews and strikes unmodified. **Missing:** mapping the timeout to `checker_unavailable` rather than a generic timeout exception, and the fail-open risk of bypassing moderation during an outage.

---

**Q375 / 100 pts**

### Question

How would you make violation tracking durable across service restarts?

### Your answer

since our service concurrently lives in one instance, if we spin up multiple instances, they each have their lock, and don't communicate with each other, so I ideally I would move the state to something fast like redis as shared state, and since redis is single threaded, I would ideally use lua script or multi exec to ensure read modify and write is atomic, so that even if the our service is down, the state is safe in redis, I would use redis sentinel with automatic failover with async replication, and consider aof and redis snapshot for persistance.

### Feedback

You move state to a shared Redis store and use Lua or MULTI/EXEC to keep the read, modify and write atomic, with AOF and snapshots for persistence. **Missing:** durable storage of the flag transition and operation IDs so transport retries are not counted as separate violations.
