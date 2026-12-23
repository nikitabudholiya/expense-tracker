# One case where the coding agent got it wrong

**What it proposed:** the first draft (commit "First draft") validated types and string
lengths, and reported every SQLAlchemy error as `503 Database unavailable`.

**Why it was wrong:** `GET /expenses/99999999999`, a huge `offset`, or a NUL character in
`description` passed validation, then PostgreSQL rejected it. The client got 503, which
blames the server and invites retries, although the input was the problem.

**How it was detected:** manual curl calls against real PostgreSQL. All 10 tests passed,
because they ran on SQLite and never sent these inputs.

**What changed:** upper bounds on `id` and `offset`, NUL characters rejected, only
connection errors mapped to 503, and regression tests added.

**Lesson:** passing tests only prove what they exercise. Test boundary values, and check
against the same database used in production.
