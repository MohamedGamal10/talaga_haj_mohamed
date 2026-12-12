# Sessions are stored on the server, one row per signed-in device

Phase 1 signed a stateless cookie, so signing out only deleted the cookie in the browser: a copied cookie kept working for up to 12 hours (30 days with remember me), and the Admin had no way to cut a user off except resetting the password (Phase 1 security audit, findings 6 and 11, and the reset race in 4 and 5). We now keep a `user_session` row for each signed-in device and the cookie carries only its signed id. Signing out ends that one row; deactivating a user or changing their password ends all of that user's rows. Staff use the office PC and their phones at the same time, so signing out on one device must not sign them out on the others.

## Considered Options

- **A per-user counter in the stateless token**, increased on sign-out, deactivation and password change. Rejected: cheaper (no lookup), but signing out on one device signs the user out everywhere, which would confuse staff who share the office PC and also use a phone.

## Consequences

- Every request reads one indexed row on top of the user row it already reads.
- Expired and ended rows are cleaned up by the app; the offline laptop has its own table in its local database, like the rest of its data.
