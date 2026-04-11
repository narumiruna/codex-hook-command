# `codhc` Design Document

## Overview

`codhc` is a small command wrapper for Codex hooks. It executes an external command, inspects the hook payload from `stdin`, and emits a JSON response that Codex can consume.

The tool is intentionally narrow in scope. It is designed to be a predictable adapter between:

- a Codex hook invocation
- a user-supplied external command
- the JSON response contract described in [HOOKS.md](HOOKS.md)

The first implementation targets the Codex `Stop` hook.

## Goals

- Provide a stable CLI entry point:

  ```bash
  codhc uv run ruff check --fix
  ```

- Execute an external command without introducing shell-string parsing behavior.
- Read the hook payload from `stdin` and make a decision from `stop_hook_active`.
- Convert command success or failure into a Codex-compatible hook response.
- Keep the implementation small, testable, and generic.

## Non-Goals

This version does not attempt to:

- validate the hook event name
- implement timeout handling
- override the working directory
- inject tool-specific environment variables
- parse shell strings or re-tokenize commands
- add product-specific behavior for tools such as `prek`

These constraints are deliberate. `codhc` is meant to stay a generic wrapper rather than grow into a hook framework of its own.

## CLI Contract

`codhc` accepts a command and its arguments directly as argv:

```bash
codhc <command> [args...]
```

Key rules:

- The root command accepts a variable-length argument list.
- `codhc` does not split shell strings. It only executes the argv it receives.
- If no command is provided, the CLI exits non-zero, writes a short usage message to `stderr`, and emits no hook JSON.
- For normal hook execution, the CLI itself exits with `0`; Codex interprets the hook result from `stdout`.

This avoids quoting ambiguity and keeps behavior aligned with direct subprocess execution.

## Hook Input Model

`codhc` reads the full `stdin` stream before running the command.

The first version only uses one field from the payload:

```json
{
  "stop_hook_active": true
}
```

Input handling rules:

- If `stdin` is empty, treat it as missing hook metadata.
- If `stdin` is invalid JSON, treat it as missing hook metadata.
- If `stdin` is valid JSON but not an object, treat it as missing hook metadata.
- If `stop_hook_active` is present and equals `true`, treat the invocation as the continuation pass.
- All other payload fields are ignored for now.

This keeps the decision logic focused on the only field needed for the initial `Stop` hook implementation.

## Decision Model

The command result is mapped into three outcomes.

### Command success

If the external command exits with `0`, emit:

```json
{
  "continue": false
}
```

Successful `Stop` hooks stay explicit but silent. This avoids using `systemMessage` for normal success, since Codex surfaces that field as a warning.

### First failure

If the external command fails and `stop_hook_active` is not `true`, emit:

```json
{
  "decision": "block",
  "reason": "`<command>` failed. Inspect the command output, fix the issues, then stop again."
}
```

This uses the documented legacy continuation shape for `Stop` hooks.

### Failure after the continuation pass

If the external command fails and `stop_hook_active` is `true`, emit:

```json
{
  "continue": false,
  "systemMessage": "`<command>` failed after the Stop continuation pass."
}
```

## Output Behavior

The tool separates hook JSON from command output.

- `stdout` is reserved for the JSON payload returned to Codex.
- External command output is captured with `stderr` redirected into `stdout` at the subprocess level.
- On success, command output is not forwarded to `codhc` stdout.
- On failure, captured command output is written to `codhc` stderr.

This preserves a clean JSON channel for Codex while still surfacing debugging output when the command fails.

Command strings shown in `systemMessage` and `reason` are rendered with a stable shell-style join, for example:

```text
`uv run ruff check --fix`
```

## Internal Structure

The implementation is split into a thin CLI layer and a small core runner.

### `src/codhc/cli.py`

Responsibilities:

- read `stdin`
- validate whether a command was provided
- call the hook runner
- write the final `stdout` and `stderr`
- exit with the correct process code

### `src/codhc/hook_runner.py`

Responsibilities:

- parse the hook payload
- detect whether the continuation pass is active
- execute the subprocess
- map subprocess results into hook JSON

This split keeps the core logic easy to test without requiring end-to-end CLI execution for every case.

## Testing Strategy

The test suite should cover the following behaviors:

- successful command execution returns `continue: false` without `systemMessage`
- a failing command before continuation returns `decision: "block"`
- a failing command during continuation returns `continue: false` with the final failure message
- empty `stdin` behaves like missing metadata
- invalid JSON `stdin` behaves like missing metadata
- missing command arguments return a usage error and no hook JSON
- command display strings remain stable and readable in messages
- TTY `stdin` does not trigger a blocking read

Tests should use lightweight subprocess commands so behavior remains close to the real wrapper contract.

## Assumptions

- The initial target event is `Stop`, so the first-failure behavior uses the documented `decision: "block"` shape.
- `continue: false` is used for terminal outcomes, not as a request for Codex to continue another round.
- Timeout handling remains the responsibility of the Codex hook configuration, not this wrapper.
- Additional hook event support can be added later only if there is a concrete need.
