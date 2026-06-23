from typing import Literal

import typer

app = typer.Typer()


@app.command(union_types=True)
def main(
    value: Literal["alpha", "bravo", "charlie"] | Literal[123, 456, 789] | float,
) -> None:
    typer.echo(value)


if __name__ == "__main__":
    app()
