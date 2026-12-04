# AGENTS.md

Guidance for AI coding agents working in this repository.

## Principles

- **Readable, clean code comes first.** Prefer clear names, small focused
  functions, and straightforward control flow over cleverness or premature
  abstraction.
- Keep changes minimal and scoped to the task. Don't refactor unrelated code
  or add speculative features.
- Follow existing patterns in the codebase before introducing new ones.
- Write code that needs few comments. Use comments to explain *why*, not *what*.
- Fully type-annotate all code, including tests.
- Public functions, classes, and modules get docstrings (Google style).

## API design

poetk follows Python's conventions, not Qt's, also where it wraps Qt. Only
Qt's own API, which tools use for their widgets, keeps its style. So does a
widget that stands in for a Qt widget: `MarkdownView.text()` reads like
`QLabel.text()`, so that code can treat both alike.

- State that can be read is a property, also to change it:
  `panel.title = "Act 2"`, not `panel.set_title("Act 2")`. The setter may
  update the screen or save something.
- Actions are methods named with a verb: `open()`, `clear()`,
  `add_widget()`. So is reading what touches the disk, like `load()`.
- Options of an action are its keyword arguments:
  `add_panel("editor", "Route editor", on_demand=True)`.
- State that belongs to something passed in is set with a method that
  takes it: `overlay.set_minimized(panel, True)`.
- Events are `on_<event>(handler)`, which returns a function that removes
  the handler.
- Use Python types where Qt's add nothing, like `(x, y)` for a point.
- Don't enable PySide's `__feature__` switches (`snake_case`,
  `true_property`): they change Qt's API away from its documentation.

## Project layout

The repository is a [uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/).

```text
src/poetk/            framework and application (the root package)
tests/                tests for poetk
tools/<name>/         built-in tools, one workspace member each
  src/poetk_<name>/
  tests/
```

- Each built-in tool is its own package named `poetk-<name>`. It depends on
  `poetk` and registers itself in the `poetk.tools` entry point group.
- Tools use only poetk's public framework API, exactly like third-party
  tools would. The root package never imports from a tool.
- New built-in tools are added to the root `dev` dependency group so
  `uv sync` installs them.

## Tooling

The project targets **Python 3.14** on **Windows**.

All tooling is run through [uv](https://docs.astral.sh/uv/). Never use `pip`,
`venv`, `poetry`, or a global Python directly.

| Purpose              | Tool                                                    |
| -------------------- | ------------------------------------------------------- |
| Env & dependencies   | [uv](https://docs.astral.sh/uv/)                        |
| Testing              | [pytest](https://docs.pytest.org/) + pytest-cov         |
| Type checking        | [ty](https://docs.astral.sh/ty/)                        |
| Formatting & linting | [ruff](https://docs.astral.sh/ruff/)                    |
| User documentation   | [Zensical](https://zensical.org/) + mkdocstrings        |
| Changelog            | [git-cliff](https://git-cliff.org/)                     |

### Common commands

```sh
uv sync                              # install/update the environment
uv add <pkg>                         # add a runtime dependency
uv add --dev <pkg>                   # add a dev dependency
uv run pytest                        # run tests with coverage
uv run ty check                      # type check
uv run ruff format .                 # format
uv run ruff check --fix .            # lint (with autofix)
uv run zensical serve                # preview docs locally
uv run zensical build                # build static HTML docs
uv run git-cliff                     # preview the changelog
uv run python scripts/release.py     # release: version, changelog, tag
```

- Manage dependencies only via `uv add` / `uv remove`; never hand-edit
  dependency lists in `pyproject.toml` or touch `uv.lock` manually.
- Tool configuration lives in `pyproject.toml` wherever the tool supports it.

## Before finishing a task

Every change must pass all of these checks:

```sh
uv run ruff format .
uv run ruff check .
uv run ty check
uv run pytest
```

Don't silence errors to make checks pass (`# type: ignore`, `# noqa`)
unless there's no reasonable alternative. If you add one, include a short
justification on the same line. For `# pragma: no cover`, see
[Testing](#testing).

## Testing

- Use pytest. Tests live in `tests/` and mirror the package structure.
- Aim for **100% coverage**, but never at the cost of readability. Tests
  must be as easy to read as the code they test.
- If covering a line would need a convoluted test, mark the line with
  `# pragma: no cover` and a short comment saying why. Convoluted means things
  like monkeypatching Python internals, faking deep failure paths, or a
  complicated setup just to hit one branch. Example:
  `except ImportError:  # pragma: no cover - needs sys.modules patching and a module reload`.
  Don't leave a line uncovered without the marker.
- Test behavior, not implementation details. Prefer plain functions and
  fixtures over test classes. Use `pytest.mark.parametrize` for variations.
- New features and bug fixes come with tests. A bug fix starts with a test
  that reproduces the bug.

## Documentation

- User docs are Markdown files in `docs/`, built with Zensical into static
  HTML for Pages.
- API reference is generated from docstrings via mkdocstrings. Keep
  docstrings accurate when changing signatures or behavior.
- Update the user docs in the same change when behavior visible to users
  changes.

## Commits

This project uses [Conventional Commits](https://www.conventionalcommits.org/)
so that `git-cliff` can generate the changelog.

```text
<type>(<optional scope>): <description>

[optional body]

[optional footer(s)]
```

- Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`,
  `build`, `ci`, `chore`, `revert`.
- Description: imperative mood, lowercase, no trailing period, ≤ 72 chars
  (e.g. `feat(parser): support multiline input`).
- Breaking changes: add `!` after the type/scope and a `BREAKING CHANGE:`
  footer explaining the migration.
- One logical change per commit.
- **No agent branding.** Never add `Co-Authored-By` trailers, "Generated
  with …" lines, emojis, or any other reference to an AI tool or agent in
  commit messages, PR descriptions, or code comments.
- Don't edit `CHANGELOG.md` by hand. `scripts/release.py` generates it
  with git-cliff when releasing.
- poetk and the built-in tools always share one version. Only
  `scripts/release.py` changes it.

## Releasing

When the user asks for a release, do all of it, including the push:

1. Make sure you're on `main`, the working tree is clean, and `main` is in
   sync with `origin/main` (`git fetch`, then nothing to pull or push other
   than your own unpushed commits).
2. Run all checks from [Before finishing a task](#before-finishing-a-task).
   Don't release if one fails.
3. Run `uv run python scripts/release.py`. git-cliff picks the version from
   the commits; pass one (e.g. `scripts/release.py 0.3.0`) only if the user
   names it. Never release 1.0.0 or higher unless the user asks for it.
4. Read the new section of `CHANGELOG.md`. If it is wrong (e.g. a commit in
   the wrong group), undo with `git tag -d v<version>` and
   `git reset --hard HEAD~1`, fix the cause, and start over. Never edit the
   changelog by hand.
5. Push the commit and the tag together: `git push origin main v<version>`.
   Forgejo mirrors both to GitHub, where CI builds and publishes the release.
6. Tell the user the version, a short summary of the changelog section, and
   to watch the release run in GitHub Actions.

Never move, delete, or reuse a tag that has been pushed. If a release turns
out broken, fix it and release the next patch version.
