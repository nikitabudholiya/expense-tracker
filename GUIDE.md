# 1-hour plan

You need: Git, Python 3.12+, Docker Desktop (running), a GitHub account, a Render account.
Installing these is not part of the hour. Run commands inside the project folder.

## 0-10 min: run it
1. `docker compose up --build`
2. Open http://localhost:8000/docs, try POST /expenses, then list, convert (to=INR), delete.
   Convert was only tested with a fake API so far, so check it really works.

## 10-20 min: test it
1. New terminal: follow "Test and check" in README.md. All 14 tests should pass.
2. `docker compose stop db`, call /health (expect 503), then `docker compose start db`.

## 20-35 min: review the diffs
1. `git log --oneline`
2. `git log -p --reverse` and read in this order: config, db, models, schemas, rates, main.
3. Read AI_FAILURE.md and reproduce it: `git show <first commit>:app/main.py`.

## 35-50 min: deploy
1. Create an empty GitHub repo, then:
   `git remote add origin <repo-url>` and `git push -u origin main`
2. Render dashboard: New > Blueprint > pick the repo > Apply (it reads render.yaml).
3. Open https://<your-service>.onrender.com/docs and repeat the calls.
4. Put the URL in README.md, commit, push.

Free Render services sleep after 15 idle minutes (first request is slow), and the free
database expires 30 days after creation. The URL is public and has no login: use fake data.

## 50-60 min: explain it without help
Request flow:
request -> logging middleware -> Pydantic validation -> route -> database or exchange API -> response

Answer these aloud, then check the code:
1. Why `Decimal` and not `float` for money?
2. What does `Depends(get_session)` give each request?
3. Why is the exchange call `async`? (The server can serve others while waiting.)
4. Difference between 422, 502, 503 and 504 here?
5. Why did the tests miss the bug in AI_FAILURE.md?
6. What would you add for real users? (login, migrations, rate limits)
