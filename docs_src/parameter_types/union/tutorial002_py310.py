from uuid import UUID

import typer

app = typer.Typer()


@app.command(union_types=True)
def main(user: UUID | str):
    if isinstance(user, UUID):
        print(f"USER_ID is {user}")
        print(f"UUID version is: {user.version}")
    else:
        print(f"Username is {user}")


if __name__ == "__main__":
    app()
