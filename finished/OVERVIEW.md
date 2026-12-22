
# ReviewDesk: moderation and permanent strikes

## Background

ReviewDesk is a product review service backed by an injected content checker. Moderation misses violations in new reviews and edits, repeat violators keep posting, and reviews are published while the checker is failing.

## Task

Repair the in-memory review service so it supports **review creation, editing and retrieval, content moderation, user-state tracking, and concurrency safety**. The service must enforce validation, ownership, and moderation order, persist strike state across writes, block users after the third rejection, and leave reviews, strikes, and ID allocation unchanged when the checker fails.

## What This Problem Tests

- **Input validation** and operation ordering
- **State management** and state transitions
- **Resource ownership** and authorization checks
- **Exception handling** and failure isolation
- **Concurrency control** and thread safety
- **Atomic state updates** and data consistency
- **ID allocation** and persistent in-memory state
- **Snapshot / deep-copy isolation**
- In-memory data modeling and **CRUD** operations

---

## Next step

This page is a short overview. The full problem statement — detailed requirements, which files to edit, and how to run the tests — is in [README.md](./README.md). Read it before you start.
