# Codex Hook Command

`codhc` is a small CLI wrapper for Codex hooks. It runs an external command,
inspects the hook payload from `stdin`, and prints a JSON response that Codex
can consume.

## Usage

```bash
# uv tool:
uv tool install codhc

codhc ruff check --fix

# uvx:
uvx codhc ruff check --fix
```

For `Stop` hooks, the first failure returns a continuation payload using the
legacy `decision: "block"` shape. Success, or failure after the continuation
pass, returns `continue: false` with a `systemMessage`.
