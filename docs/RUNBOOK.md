# Runbook

## Turn live AI off
Sign in as the owner and call `POST /api/admin/live` with `{"on": false}`, or run
`insert into settings values ('live_ai','off') on conflict (key) do update set value='off';`
in the database console. Saved examples and reading keep working.

## Roll back a bad deploy
```sh
npx vercel@latest ls countercite-app                 # find the last good deployment
npx vercel@latest rollback <deployment-url> --yes    # without a URL it only reports status
npx vercel@latest promote <newer-url> --yes          # to go forward again
```
The dashboard's Deployments page does the same. Database migrations only add things, so an older
version keeps working. Rehearsed 2026-12-23: back one release and forward, healthy both times.

## Deploy
`npx vercel@latest deploy --prod` from the project root. New database or new app-user password:
`python scripts/setup_database.py`, then update `DATABASE_URL` in Vercel and the
`LIBRARY_DATABASE_URL` secret in GitHub.

## Back up and restore the database
```sh
DATABASE_MIGRATION_URL=... uv run python -m countercite.backup export data/backup.zip
```
Restore into a new, empty database: run the migrations, then
`... countercite.backup restore data/backup.zip`. The file holds accounts and sessions, so keep
it private. `tests/test_hardening.py` tests the round trip.

## A secret leaked
1. Revoke it at its source first: Gemini (AI Studio), Groq (console), GitHub OAuth app
   (generate a new client secret), Neon (reset the role password).
2. Put the new value in Vercel's environment settings and redeploy.
3. Changing `BETTER_AUTH_SECRET` signs everyone out.
4. Only then clean the git history.

## Errors
Every response has `x-request-id`; the same ID is in the server log with the route, status,
time and error type. Questions, cookies and keys are not logged.

## Saved examples

`python scripts/make_examples.py` asks the real models and writes `eval/examples.json`. Read every
answer against its passages, then `python scripts/make_examples.py --load`.

## Finishing the model evaluation

`LLM_PROVIDER=live EVAL_PAUSE_SECONDS=25 python scripts/evaluate_model.py`, repeated on later days
until it prints row D. It uses the same free quota as the site; `EVAL_MAX_CALLS=40` leaves some.
