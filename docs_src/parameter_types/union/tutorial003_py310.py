import typer

app = typer.Typer()


@app.command(union_types=True)
def main(item_id: int | str):
    if isinstance(item_id, int):
        print(f"Loading item #{item_id}")
    else:
        print(f"Loading item '{item_id}'")


if __name__ == "__main__":
    app()
