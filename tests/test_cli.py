import json
import sys
from io import StringIO

from codhc import hook_runner
from codhc.cli import read_stdin_text
from codhc.cli import run_cli


def test_success_returns_continue_false_without_system_message() -> None:
    command = [sys.executable, "-c", "print('ok')"]
    exit_code, stdout_text, stderr_text = run_cli(
        argv=command,
        stdin_text='{"stop_hook_active": false}',
    )

    assert exit_code == 0
    assert stderr_text == ""
    assert json.loads(stdout_text) == {"continue": False}


def test_failure_returns_block_decision_before_stop_continuation() -> None:
    import shlex

    command = [sys.executable, "-c", "import sys; print('bad'); sys.exit(3)"]
    exit_code, stdout_text, stderr_text = run_cli(
        argv=command,
        stdin_text='{"stop_hook_active": false}',
    )

    assert exit_code == 0
    assert stderr_text == "bad\n"
    assert json.loads(stdout_text) == {
        "decision": "block",
        "reason": (f"`{shlex.join(command)}` failed. Inspect the command output, fix the issues, then stop again."),
    }


def test_failure_after_stop_continuation_returns_continue_false() -> None:
    import shlex

    command = [sys.executable, "-c", "import sys; print('retry bad'); sys.exit(7)"]
    exit_code, stdout_text, stderr_text = run_cli(
        argv=command,
        stdin_text='{"stop_hook_active": true}',
    )

    assert exit_code == 0
    assert stderr_text == "retry bad\n"
    assert json.loads(stdout_text) == {
        "continue": False,
        "systemMessage": (f"`{shlex.join(command)}` failed after the Stop continuation pass."),
    }


def test_empty_stdin_behaves_like_first_stop_attempt() -> None:
    exit_code, stdout_text, _stderr_text = run_cli(
        argv=[sys.executable, "-c", "import sys; sys.exit(1)"],
        stdin_text="",
    )

    assert exit_code == 0
    assert json.loads(stdout_text)["decision"] == "block"


def test_invalid_json_stdin_behaves_like_first_stop_attempt() -> None:
    exit_code, stdout_text, _stderr_text = run_cli(
        argv=[sys.executable, "-c", "import sys; sys.exit(1)"],
        stdin_text="{not json}",
    )

    assert exit_code == 0
    assert json.loads(stdout_text)["decision"] == "block"


def test_permission_error_returns_block_decision(monkeypatch) -> None:
    def fake_run(*args: object, **kwargs: object) -> None:
        raise PermissionError(13, "Permission denied", "/tmp")

    monkeypatch.setattr(hook_runner.subprocess, "run", fake_run)

    exit_code, stdout_text, stderr_text = run_cli(
        argv=["/tmp"],
        stdin_text='{"stop_hook_active": false}',
    )

    assert exit_code == 0
    assert stderr_text == "/tmp: Permission denied\n"
    assert json.loads(stdout_text)["decision"] == "block"


def test_invalid_utf8_output_is_replaced_in_stderr() -> None:
    command = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(bytes([255])); sys.exit(1)"]
    exit_code, stdout_text, stderr_text = run_cli(
        argv=command,
        stdin_text='{"stop_hook_active": false}',
    )

    assert exit_code == 0
    assert stderr_text == "\N{REPLACEMENT CHARACTER}"
    assert json.loads(stdout_text)["decision"] == "block"


def test_missing_command_returns_usage_error() -> None:
    exit_code, stdout_text, stderr_text = run_cli(argv=[], stdin_text="")

    assert exit_code == 2
    assert stdout_text == ""
    assert "Usage: codhc <command> [args...]" in stderr_text


def test_read_stdin_text_skips_blocking_read_for_tty() -> None:
    class FakeTTY(StringIO):
        def isatty(self) -> bool:
            return True

        def read(self, *args: object, **kwargs: object) -> str:
            raise AssertionError("read() should not be called for TTY stdin")

    assert read_stdin_text(FakeTTY()) == ""


def test_read_stdin_text_reads_non_tty_input() -> None:
    class FakePipe(StringIO):
        def isatty(self) -> bool:
            return False

    assert read_stdin_text(FakePipe('{"stop_hook_active": true}')) == '{"stop_hook_active": true}'
