import os
import subprocess
import sys
from pathlib import Path

from . import union_type_example as literal_mod


def _complete(
    app_file: str,
    *,
    instruction: str,
    extra_env: dict[str, str],
) -> subprocess.CompletedProcess[str]:
    file_name = Path(app_file).name
    return subprocess.run(
        [sys.executable, "-m", "coverage", "run", app_file, " "],
        capture_output=True,
        encoding="utf-8",
        env={
            **os.environ,
            f"_{file_name.upper()}_COMPLETE": instruction,
            **extra_env,
        },
    )


def _run_script(argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "coverage", "run", literal_mod.__file__, *argv],
        capture_output=True,
        encoding="utf-8",
    )


def test_union_literal_script_string_literal() -> None:
    result = _run_script(["alpha"])
    assert result.returncode == 0
    assert result.stdout.strip() == "alpha"


def test_union_literal_script_int_literal() -> None:
    result = _run_script(["456"])
    assert result.returncode == 0
    assert result.stdout.strip() == "456"


def test_union_literal_script_float_member() -> None:
    result = _run_script(["2.5"])
    assert result.returncode == 0
    assert result.stdout.strip() == "2.5"


def test_union_literal_complete_bash_all_choices() -> None:
    file_name = Path(literal_mod.__file__).name
    result = _complete(
        literal_mod.__file__,
        instruction="complete_bash",
        extra_env={
            "COMP_WORDS": f"{file_name} ",
            "COMP_CWORD": "1",
        },
    )
    assert result.returncode == 0
    assert result.stdout.strip().splitlines() == [
        "alpha",
        "bravo",
        "charlie",
        "123",
        "456",
        "789",
    ]


def test_union_literal_complete_bash_prefix_alpha() -> None:
    file_name = Path(literal_mod.__file__).name
    result = _complete(
        literal_mod.__file__,
        instruction="complete_bash",
        extra_env={
            "COMP_WORDS": f"{file_name} a",
            "COMP_CWORD": "1",
        },
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "alpha"
    assert "bravo" not in result.stdout


def test_union_literal_complete_bash_prefix_bravo() -> None:
    file_name = Path(literal_mod.__file__).name
    result = _complete(
        literal_mod.__file__,
        instruction="complete_bash",
        extra_env={
            "COMP_WORDS": f"{file_name} br",
            "COMP_CWORD": "1",
        },
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "bravo"


def test_union_literal_complete_bash_prefix_int_literal() -> None:
    file_name = Path(literal_mod.__file__).name
    result = _complete(
        literal_mod.__file__,
        instruction="complete_bash",
        extra_env={
            "COMP_WORDS": f"{file_name} 45",
            "COMP_CWORD": "1",
        },
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "456"
    assert "123" not in result.stdout


def test_union_literal_complete_bash_no_match() -> None:
    file_name = Path(literal_mod.__file__).name
    result = _complete(
        literal_mod.__file__,
        instruction="complete_bash",
        extra_env={
            "COMP_WORDS": f"{file_name} zzz",
            "COMP_CWORD": "1",
        },
    )
    assert result.returncode == 0
    assert result.stdout.strip() == ""


def test_union_literal_complete_zsh_prefix_alpha() -> None:
    file_name = Path(literal_mod.__file__).name
    result = _complete(
        literal_mod.__file__,
        instruction="complete_zsh",
        extra_env={"_TYPER_COMPLETE_ARGS": f"{file_name} a"},
    )
    assert result.returncode == 0
    assert "_arguments '*: :((\"alpha\"))'" in result.stdout


def test_union_literal_complete_zsh_all_choices() -> None:
    file_name = Path(literal_mod.__file__).name
    result = _complete(
        literal_mod.__file__,
        instruction="complete_zsh",
        extra_env={"_TYPER_COMPLETE_ARGS": f"{file_name} "},
    )
    assert result.returncode == 0
    assert "alpha" in result.stdout
    assert "bravo" in result.stdout
    assert "charlie" in result.stdout
    assert "123" in result.stdout
    assert "456" in result.stdout
    assert "789" in result.stdout


def test_union_literal_complete_fish_prefix_bravo() -> None:
    file_name = Path(literal_mod.__file__).name
    result = _complete(
        literal_mod.__file__,
        instruction="complete_fish",
        extra_env={
            "_TYPER_COMPLETE_ARGS": f"{file_name} br",
            "_TYPER_COMPLETE_FISH_ACTION": "get-args",
        },
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "bravo"


def test_union_literal_complete_fish_all_choices() -> None:
    file_name = Path(literal_mod.__file__).name
    result = _complete(
        literal_mod.__file__,
        instruction="complete_fish",
        extra_env={
            "_TYPER_COMPLETE_ARGS": f"{file_name} ",
            "_TYPER_COMPLETE_FISH_ACTION": "get-args",
        },
    )
    assert result.returncode == 0
    lines = result.stdout.strip().splitlines()
    assert lines == ["alpha", "bravo", "charlie", "123", "456", "789"]


def test_union_literal_complete_powershell_all_choices() -> None:
    file_name = Path(literal_mod.__file__).name
    result = _complete(
        literal_mod.__file__,
        instruction="complete_powershell",
        extra_env={"_TYPER_COMPLETE_ARGS": f"{file_name} "},
    )
    assert result.returncode == 0
    assert "alpha:::" in result.stdout
    assert "bravo:::" in result.stdout
    assert "charlie:::" in result.stdout
    assert "123:::" in result.stdout
    assert "456:::" in result.stdout
    assert "789:::" in result.stdout
