from typing import Annotated, Literal

import typer

app = typer.Typer()


@app.command(union_types=True)
def main(
    item_id: Annotated[
        Literal["latest", "default", 1234, 5678] | int, typer.Argument()
    ],
):
    if isinstance(item_id, int):
        print(f"Loading item #{item_id}")
    else:
        print(f"Loading item '{item_id}'")


if __name__ == "__main__":
    app()
