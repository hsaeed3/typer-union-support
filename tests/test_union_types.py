import os
import subprocess
import sys
import warnings
from enum import Enum
from pathlib import Path
from typing import Any, Literal

import pytest
import typer
from typer.testing import CliRunner


class _UnionTestColor(str, Enum):
    red = "red"
    blue = "blue"


runner = CliRunner()


def _box() -> dict[str, Any]:
    return {}


def test_union_disabled_by_default() -> None:
    app = typer.Typer()
    state = _box()

    @app.command()
    def main(value: int | str) -> None:
        state["value"] = value

    with pytest.raises(AssertionError, match="not supported by default"):
        runner.invoke(app, ["123"])
    assert "value" not in state


def test_union_int_str_parsing() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(value: int | str) -> None:
        state["value"] = value

    result_int = runner.invoke(app, ["123"])
    assert result_int.exit_code == 0
    assert state["value"] == 123
    assert type(state["value"]) is int

    state.clear()
    result_str = runner.invoke(app, ["abc"])
    assert result_str.exit_code == 0
    assert state["value"] == "abc"
    assert type(state["value"]) is str


def test_union_optional_value_behavior() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: int | str | None = None,
    ) -> None:
        state["value"] = value

    result_none = runner.invoke(app, [])
    assert result_none.exit_code == 0
    assert state["value"] is None

    state.clear()
    result_int = runner.invoke(app, ["--value", "7"])
    assert result_int.exit_code == 0
    assert state["value"] == 7
    assert type(state["value"]) is int

    state.clear()
    result_str = runner.invoke(app, ["--value", "hello"])
    assert result_str.exit_code == 0
    assert state["value"] == "hello"
    assert type(state["value"]) is str


@pytest.mark.skipif(
    sys.version_info < (3, 10), reason="PEP 604 unions require Python 3.10+"
)
@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ([], None),
        (["--value", "7"], 7),
        (["--value", "hello"], "hello"),
    ],
)
def test_union_typing_and_pipe_equivalence(
    args: list[str], expected: int | str | None
) -> None:
    from typing import Union

    state_typing = _box()
    state_pipe = _box()

    app_typing = typer.Typer()
    app_pipe = typer.Typer()

    @app_typing.command(union_types=True)
    def cmd_typing(
        value: Union[int, str, None] = None,  # noqa: UP007
    ) -> None:
        state_typing["value"] = value

    @app_pipe.command(union_types=True)
    def cmd_pipe(
        value: int | str | None = None,
    ) -> None:
        state_pipe["value"] = value

    result_typing = runner.invoke(app_typing, args)
    result_pipe = runner.invoke(app_pipe, args)
    assert result_typing.exit_code == 0
    assert result_pipe.exit_code == 0
    assert state_typing["value"] == expected
    assert state_pipe["value"] == expected
    if expected is None:
        assert type(state_typing["value"]) is type(None)
    else:
        assert type(state_typing["value"]) is type(expected)
        assert type(state_pipe["value"]) is type(expected)


def test_union_help_metavar_is_clean() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(value: int | str) -> None:
        state["value"] = value

    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "{INTEGER|TEXT}" in result.output

    result_ok = runner.invoke(app, ["99"])
    assert result_ok.exit_code == 0
    assert state["value"] == 99
    assert type(state["value"]) is int


def test_union_rejects_invalid_numeric_input() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(value: int | float) -> None:
        state["value"] = value

    result_valid = runner.invoke(app, ["1"])
    assert result_valid.exit_code == 0
    assert state["value"] == 1
    assert type(state["value"]) is int

    state.clear()
    result_invalid = runner.invoke(app, ["not-a-number"])
    assert result_invalid.exit_code != 0
    assert "value" not in state


def test_union_with_literal_has_clean_missing_message() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: Literal["alpha", "bravo", "charlie"] | int,
    ) -> None:
        state["value"] = value

    result = runner.invoke(app, [])
    assert result.exit_code == 2
    assert "Missing argument" in result.output
    assert "Choose from:" in result.output
    assert "alpha" in result.output
    assert "bravo" in result.output
    assert "charlie" in result.output
    assert "INTEGER" in result.output
    assert "value" not in state


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["alpha"], "alpha"),
        (["bravo"], "bravo"),
        (["charlie"], "charlie"),
        (["42"], 42),
    ],
)
def test_union_literal_and_int_accept_valid_inputs(
    argv: list[str], expected: str | int
) -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: Literal["alpha", "bravo", "charlie"] | int,
    ) -> None:
        state["value"] = value

    result = runner.invoke(app, argv)
    assert result.exit_code == 0
    assert state["value"] == expected
    assert type(state["value"]) is type(expected)


@pytest.mark.parametrize(
    "argv",
    [["zzz"], ["alphaX"], ["3.14"]],
)
def test_union_literal_and_int_reject_invalid_inputs(argv: list[str]) -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: Literal["alpha", "bravo", "charlie"] | int,
    ) -> None:
        state["value"] = value

    result = runner.invoke(app, argv)
    assert result.exit_code != 0
    assert "value" not in state


def test_union_literal_shell_completion() -> None:
    app = typer.Typer()

    @app.command(union_types=True)
    def main(
        value: Literal["alpha", "bravo", "charlie"] | int,
    ) -> None:
        typer.echo(value)  # pragma: no cover

    command = typer.main.get_command(app)
    value_param = next(param for param in command.params if param.name == "value")
    ctx = typer._click.Context(command)
    completions = value_param.type.shell_complete(ctx, value_param, "br")
    completion_values = [item.value for item in completions]

    assert completion_values == ["bravo"]


def test_union_literal_shell_completion_matrix() -> None:
    app = typer.Typer()

    @app.command(union_types=True)
    def main(
        value: Literal["alpha", "bravo", "charlie"] | int,
    ) -> None:
        typer.echo(value)  # pragma: no cover

    command = typer.main.get_command(app)
    value_param = next(param for param in command.params if param.name == "value")
    ctx = typer._click.Context(command)

    completions_empty = value_param.type.shell_complete(ctx, value_param, "")
    completions_b = value_param.type.shell_complete(ctx, value_param, "br")
    completions_x = value_param.type.shell_complete(ctx, value_param, "xray")

    assert [item.value for item in completions_empty] == ["alpha", "bravo", "charlie"]
    assert [item.value for item in completions_b] == ["bravo"]
    assert [item.value for item in completions_x] == []


def test_union_int_literal_shell_completion() -> None:
    app = typer.Typer()

    @app.command(union_types=True)
    def main(
        value: Literal[101, 202, 303] | str,
    ) -> None:
        typer.echo(value)  # pragma: no cover

    command = typer.main.get_command(app)
    value_param = next(param for param in command.params if param.name == "value")
    ctx = typer._click.Context(command)

    completions_empty = value_param.type.shell_complete(ctx, value_param, "")
    completions_two = value_param.type.shell_complete(ctx, value_param, "2")

    assert [item.value for item in completions_empty] == ["101", "202", "303"]
    assert [item.value for item in completions_two] == ["202"]


def test_union_int_literal_parsing() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: Literal[101, 202, 303] | str,
    ) -> None:
        state["value"] = value

    result_literal = runner.invoke(app, ["202"])
    assert result_literal.exit_code == 0
    assert state["value"] == 202
    assert type(state["value"]) is int

    state.clear()
    result_str = runner.invoke(app, ["custom"])
    assert result_str.exit_code == 0
    assert state["value"] == "custom"
    assert type(state["value"]) is str

    state.clear()
    result_str_num = runner.invoke(app, ["999"])
    assert result_str_num.exit_code == 0
    assert state["value"] == "999"
    assert type(state["value"]) is str


def test_union_bool_literal_shell_completion() -> None:
    app = typer.Typer()

    @app.command(union_types=True)
    def main(
        value: Literal[True, False] | str,
    ) -> None:
        typer.echo(value)  # pragma: no cover

    command = typer.main.get_command(app)
    value_param = next(param for param in command.params if param.name == "value")
    ctx = typer._click.Context(command)

    completions_empty = value_param.type.shell_complete(ctx, value_param, "")
    completions_t = value_param.type.shell_complete(ctx, value_param, "T")

    assert [item.value for item in completions_empty] == ["True", "False"]
    assert [item.value for item in completions_t] == ["True"]


def test_union_bool_literal_parsing() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: Literal[True, False] | str,
    ) -> None:
        state["value"] = value

    result_true = runner.invoke(app, ["True"])
    assert result_true.exit_code == 0
    assert state["value"] is True
    assert type(state["value"]) is bool

    state.clear()
    result_str = runner.invoke(app, ["maybe"])
    assert result_str.exit_code == 0
    assert state["value"] == "maybe"
    assert type(state["value"]) is str


def test_union_literal_bash_completion_protocol(tmp_path) -> None:
    app_file = tmp_path / "union_completion_app.py"
    app_file.write_text(
        """
import typer
from typing import Literal

app = typer.Typer()

@app.command(union_types=True)
def main(
    value: Literal["alpha", "bravo", "charlie"] | int,
):
    typer.echo(value)

if __name__ == "__main__":
    app()
"""
    )

    file_name = app_file.name
    result = subprocess.run(
        [sys.executable, "-m", "coverage", "run", str(app_file), " "],
        capture_output=True,
        encoding="utf-8",
        env={
            **os.environ,
            f"_{file_name.upper()}_COMPLETE": "complete_bash",
            "COMP_WORDS": f"{file_name} br",
            "COMP_CWORD": "1",
        },
    )

    assert result.returncode == 0
    assert result.stdout.strip() == "bravo"

    run = subprocess.run(
        [sys.executable, str(app_file), "bravo"],
        capture_output=True,
        encoding="utf-8",
    )
    assert run.returncode == 0
    assert run.stdout.strip() == "bravo"


@pytest.mark.skipif(
    sys.version_info < (3, 10), reason="PEP 604 unions require Python 3.10+"
)
def test_union_enabled_with_pep_604() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(value: int | str) -> None:
        state["value"] = value

    result = runner.invoke(app, ["420"])
    assert result.exit_code == 0
    assert state["value"] == 420
    assert type(state["value"]) is int


def test_union_str_before_int_ordering_footgun() -> None:
    app = typer.Typer()
    state = _box()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")

        @app.command(union_types=True)
        def main(value: str | int) -> None:
            state["value"] = value

        result = runner.invoke(app, ["123"])

        user_warnings = [w for w in caught if issubclass(w.category, UserWarning)]
        assert any("str" in str(w.message) for w in user_warnings)
        assert result.exit_code == 0
        assert state["value"] == "123"
        assert type(state["value"]) is str


def test_union_int_before_str_ordering() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(value: int | str) -> None:
        state["value"] = value

    result_int = runner.invoke(app, ["42"])
    assert result_int.exit_code == 0
    assert state["value"] == 42
    assert type(state["value"]) is int

    state.clear()
    result_str = runner.invoke(app, ["hello"])
    assert result_str.exit_code == 0
    assert state["value"] == "hello"
    assert type(state["value"]) is str


def test_union_three_way_non_none() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: int | float | str,
    ) -> None:
        state["value"] = value

    result_int = runner.invoke(app, ["10"])
    assert result_int.exit_code == 0
    assert state["value"] == 10
    assert type(state["value"]) is int

    state.clear()
    result_float = runner.invoke(app, ["3.14"])
    assert result_float.exit_code == 0
    assert state["value"] == 3.14
    assert type(state["value"]) is float

    state.clear()
    result_str = runner.invoke(app, ["hello"])
    assert result_str.exit_code == 0
    assert state["value"] == "hello"
    assert type(state["value"]) is str


def test_union_option_bracket_metavar() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: int | str = "default",
    ) -> None:
        state["value"] = value

    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "[INTEGER|TEXT]" in result.output
    assert "{INTEGER|TEXT}" not in result.output

    state.clear()
    result_default = runner.invoke(app, [])
    assert result_default.exit_code == 0
    assert state["value"] == "default"
    assert type(state["value"]) is str

    state.clear()
    result_int = runner.invoke(app, ["--value", "9"])
    assert result_int.exit_code == 0
    assert state["value"] == 9
    assert type(state["value"]) is int


def test_union_type_only_shell_completion_returns_empty() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(value: int | float) -> None:
        state["value"] = value

    command = typer.main.get_command(app)
    value_param = next(param for param in command.params if param.name == "value")
    ctx = typer._click.Context(command)

    completions = value_param.type.shell_complete(ctx, value_param, "")
    assert completions == []

    result_int = runner.invoke(app, ["2"])
    assert result_int.exit_code == 0
    assert state["value"] == 2
    assert type(state["value"]) is int

    state.clear()
    result_float = runner.invoke(app, ["2.5"])
    assert result_float.exit_code == 0
    assert state["value"] == 2.5
    assert type(state["value"]) is float


def test_union_works_in_sub_app() -> None:
    parent = typer.Typer()
    sub = typer.Typer()
    state = _box()

    @sub.command(union_types=True)
    def greet(value: int | str) -> None:
        state["value"] = value

    parent.add_typer(sub, name="sub")

    result_int = runner.invoke(parent, ["sub", "greet", "99"])
    assert result_int.exit_code == 0, result_int.output
    assert state["value"] == 99
    assert type(state["value"]) is int

    state.clear()
    result_str = runner.invoke(parent, ["sub", "greet", "world"])
    assert result_str.exit_code == 0, result_str.output
    assert state["value"] == "world"
    assert type(state["value"]) is str


def test_max_union_members_raises() -> None:
    from typer._union_types import _max_union_members

    assert _max_union_members == 8

    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: int | float | str | bytes | bool | complex | list | dict | set,
    ) -> None:
        state["value"] = value

    with pytest.raises(AssertionError, match="exceeds the maximum"):
        runner.invoke(app, ["1"])
    assert "value" not in state


def test_union_enum_member() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: _UnionTestColor | int,
    ) -> None:
        state["value"] = value

    result_enum = runner.invoke(app, ["red"])
    assert result_enum.exit_code == 0
    assert state["value"] is _UnionTestColor.red
    assert isinstance(state["value"], _UnionTestColor)

    state.clear()
    result_int = runner.invoke(app, ["7"])
    assert result_int.exit_code == 0
    assert state["value"] == 7
    assert type(state["value"]) is int

    state.clear()
    result_bad = runner.invoke(app, ["green"])
    assert result_bad.exit_code != 0
    assert "value" not in state


def test_union_path_member() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(value: int | Path) -> None:
        state["value"] = value

    result_int = runner.invoke(app, ["3"])
    assert result_int.exit_code == 0
    assert state["value"] == 3
    assert type(state["value"]) is int

    state.clear()
    result_path = runner.invoke(app, ["."])
    assert result_path.exit_code == 0
    assert isinstance(state["value"], Path)
    assert state["value"] == Path(".")


@pytest.mark.parametrize(
    ("annotation", "match"),
    [
        (list[int] | str, "within a Union"),
        (tuple[int, str] | str, "within a Union"),
    ],
)
def test_union_rejects_list_and_tuple_members(annotation: Any, match: str) -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: annotation,  # type: ignore[valid-type]
    ) -> None:
        state["value"] = value

    with pytest.raises(AssertionError, match=match):
        runner.invoke(app, ["x"])
    assert "value" not in state


def test_union_rejects_nested_union_type_as_member() -> None:
    from typing import Union

    from typer._union_types import _unsupported_union_member_message

    message = _unsupported_union_member_message(Union[str, float])  # noqa: UP007
    assert message is not None
    assert "Nested union" in message


def test_multi_literal_union_deduplication() -> None:
    app = typer.Typer()
    state = _box()

    @app.command(union_types=True)
    def main(
        value: Literal["a", "b"] | Literal["c", "d"],
    ) -> None:
        state["value"] = value

    result_valid = runner.invoke(app, ["a"])
    assert result_valid.exit_code == 0
    assert state["value"] == "a"
    assert type(state["value"]) is str

    state.clear()
    result_valid2 = runner.invoke(app, ["d"])
    assert result_valid2.exit_code == 0
    assert state["value"] == "d"
    assert type(state["value"]) is str

    state.clear()
    result_invalid = runner.invoke(app, ["z"])
    assert result_invalid.exit_code != 0
    assert "value" not in state
