# Every write request takes the SQLite write lock, and edits carry the record's version

The Phase 1 security audit found that requests read a row, did slow work (Argon2, the stock check), and then wrote, so another request could commit in between: two exits could both pass the stock check, a clerk's edit could land on an exit the Accountant had just priced, and a password change could undo an Admin's reset (findings 4, 5, 16, 17, 19, 20). It also found that the Accountant could confirm an exit that a clerk had changed after the Accountant loaded it (finding 8). We fix both with two rules: every request that writes starts its transaction with `BEGIN IMMEDIATE`, so its reads, checks and writes are one atomic step and writes run one at a time; and every **Entry** and **Exit** has a `version` number that increases on each change, which the client sends back with an edit, a price or a confirm, so the server answers 409 `stale_version` when the record changed since the user saw it.

## Considered Options

- **Conditional UPDATE/DELETE statements at each risky spot** (`WHERE price_per_unit IS NULL`, `WHERE password_hash = :old`). Rejected: every new endpoint would have to remember its own condition, while one rule in the database setup makes new code safe by default.

## Consequences

- Writes are serialised. At this store's traffic (a few users, one process) that costs nothing visible; an Argon2 hash inside a password change holds the lock for about 50 ms. Do not remove the lock to "speed up" writes without a replacement for the atomic check-then-write.
- The frontend must keep the `version` it loaded and send it back; a 409 means "reload and look again", never "retry blindly".
