---
name: update-leagues
description: Updates the list of Path of Exile 2 leagues that poetk ships (src/poetk/leagues.json) from poe.ninja and prepares the commit. Use when the user asks to update the leagues, or says a league started or ended.
---

# Update the leagues

poetk ships the leagues in `src/poetk/leagues.json`, the current league
first. poetk never downloads them itself: the list changes only when the
user runs this update and commits the result.

## 1. Run the script

```sh
uv run python scripts/update_leagues.py
```

It sends one request to `https://poe.ninja/poe2/api/economy/leagues` and
rewrites the file. Run it once. If it fails, report the error and stop:
don't retry in a loop, and don't edit `leagues.json` by hand.

## 2. Show the change

```sh
git diff src/poetk/leagues.json
```

Tell the user which leagues were added and removed, and which league is
now first, as the current league. If nothing changed, say so and stop.

Check that the list makes sense: the challenge league and its hardcore
version first, `Standard` and `Hardcore` among the rest. If it doesn't,
for example if the first league isn't a challenge league while one runs,
point it out before committing.

Every tool follows this list, also Economy with its prices. So when a new
challenge league starts, tell the user that poetk needs a release for it.

poe.ninja doesn't say which leagues are permanent. If the list has a new league
that doesn't end, add its id to `PERMANENT_LEAGUES` in `src/poetk/leagues.py`.

## 3. Check and commit

Run the checks from AGENTS.md (`ruff format`, `ruff check`, `ty check`,
`pytest`). Tests don't depend on which leagues are listed, so a failure
points to a change in poe.ninja's answer: report it instead of changing
tests.

Commit only when the user asks, with only `src/poetk/leagues.json`:

```text
feat(leagues): update the leagues for <challenge league>
```

Use `feat`, as users see the new leagues in the options. When a league
only ended, write `feat(leagues): remove <league>`.
