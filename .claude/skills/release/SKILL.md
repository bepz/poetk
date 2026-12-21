---
name: release
description: Releases poetk and its built-in tools, from the checks to pushing the tag. Use when the user asks for a release or a new version, or types /release.
---

# Release poetk

poetk and the built-in tools always share one version, and only
`scripts/release.py` changes it. When the user asks for a release, do all of
it, including the push.

## 1. Check the branch

Make sure you're on `main`, the working tree is clean, and `main` is in sync
with `origin/main`: run `git fetch`, then there must be nothing to pull, and
nothing to push other than commits already on `main`.

## 2. Run the checks

Run all checks from *Before finishing a task* in `AGENTS.md`:

```sh
uv run ruff format .
uv run ruff check .
uv run ty check
uv run pytest
```

Don't release if one fails.

## 3. Make the release

```sh
uv run python scripts/release.py
```

git-cliff picks the version from the commits. Pass one
(e.g. `scripts/release.py 0.3.0`) only if the user names it. Never release
1.0.0 or higher unless the user asks for it.

## 4. Read the changelog

Read the new section of `CHANGELOG.md`. If it is wrong, e.g. a commit in the
wrong group, undo the release:

```sh
git tag -d v<version>
git reset --hard HEAD~1
```

Then fix the cause and start over. Never edit the changelog by hand.

## 5. Push

Push the commit and the tag together:

```sh
git push origin main v<version>
```

Forgejo mirrors both to GitHub, where CI builds and publishes the release.

## 6. Report

Tell the user the version, a short summary of the changelog section, and to
watch the release run in GitHub Actions.

## If a release is broken

Never move, delete, or reuse a tag that has been pushed. Fix the problem and
release the next patch version.
