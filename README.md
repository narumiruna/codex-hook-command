# Codex Hook Command

`codhc` is a small CLI wrapper for Codex hooks. It runs an external command and converts the result into JSON that Codex can consume.

Its scope is intentionally narrow:

- Read the hook payload from `stdin`
- Run the external command you provide
- Return a hook response based on the command exit code and `stop_hook_active`

Right now, it is primarily intended for the Codex `Stop` hook.

## Installation

### Install with `uv tool`

```bash
uv tool install .
codhc uv run ruff check --fix
```

### Run with `uvx`

```bash
uvx --from . codhc uv run ruff check --fix
```

## Usage

```bash
codhc <command> [args...]
```

Examples:

```bash
codhc uv run ruff check --fix
codhc uv run pytest -q
codhc python -m compileall src
```

`codhc` does not parse shell strings and does not provide subcommands. It only accepts an already-tokenized argv and executes it as-is.

That means it expects:

```bash
codhc uv run ruff check --fix
```

not:

```bash
codhc "uv run ruff check --fix"
```

If no command is provided, `codhc` exits non-zero and prints a usage message to `stderr`. In that case, it does not emit hook JSON.

## Stop Hook Behavior

`codhc` reads the hook payload from `stdin` and only looks at one field:

```json
{
  "stop_hook_active": false
}
```

If `stdin` is empty, invalid JSON, or not a JSON object, `codhc` treats it as missing hook metadata and still runs the external command.

### Command succeeds

If the external command exits with `0`, `stdout` contains:

```json
{
  "continue": false,
  "systemMessage": "`uv run ruff check --fix` passed."
}
```

### First failure

If the external command fails and `stop_hook_active` is not `true`, `stdout` contains:

```json
{
  "decision": "block",
  "reason": "`uv run ruff check --fix` failed. Inspect the command output, fix the issues, then stop again."
}
```

The combined command output is also written to `stderr`.

### Failure after the continuation pass

If the external command fails and `stop_hook_active` is `true`, `stdout` contains:

```json
{
  "continue": false,
  "systemMessage": "`uv run ruff check --fix` failed after the Stop continuation pass."
}
```

The command output is also written to `stderr`.

## Using It in `hooks.json`

A minimal `Stop` hook configuration looks like this:

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "codhc uv run ruff check --fix",
            "timeout": 30
          }
        ]
      }
    ]
  }
}
```

If you want the broader Codex hook model, including events, matchers, and input/output shapes, see [docs/HOOKS.md](docs/HOOKS.md).

## I/O Contract

- `stdin`: Codex hook payload JSON
- `stdout`: the single JSON response emitted by `codhc`
- `stderr`: combined output from the external command, usually only present on failure

`codhc` reserves `stdout` for hook JSON, so it does not forward the external command output there.

## Development

Install development dependencies:

```bash
uv sync --group dev
```

Common commands:

```bash
just format
just lint
just type
just test
just all
```

You can also run the tools directly with `uv`:

```bash
uv run pytest -v -s --cov=src tests
uv run ruff check --fix
uv run ty check
```

## Design Boundaries

This tool currently does not:

- Validate the hook event name
- Implement timeout handling itself, since timeout is controlled by the Codex hook configuration
- Inject extra environment variables
- Add tool-specific custom behavior
- Parse shell quoting or reconstruct command strings

Those constraints are deliberate. `codhc` is meant to stay a small, predictable command wrapper.
