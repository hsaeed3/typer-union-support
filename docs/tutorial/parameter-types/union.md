# Union (Experimental)

Use a [Union](https://docs.python.org/3/library/typing.html#typing.Union) when one *CLI parameter* should accept more than one shape of input—for example a numeric id **or** a slug, or a [UUID](./uuid.md) **or** a username.

You can write ``Union[int, str]`` or ``int | str`` ([PEP 604](https://peps.python.org/pep-0604/)). Optional unions such as ``int | None`` still work as normal optional parameters and do not need this feature.

```python
@app.command(union_types=True)
def main(item_id: int | str):
    ...
```

/// tip | Experimental

Union parameters are **opt-in**: set ``union_types=True`` on ``@app.command()`` or ``@app.callback()``. They are not enabled for the whole app by default.

///

## Supported members

| Kind | Supported |
|------|-----------|
| Primitives (``str``, ``int``, ``float``, ``bool``) | ✅ |
| [Number]{data-preview} (``min``, ``max``, ``clamp``) | ✅ |
| [UUID]{data-preview}, [DateTime]{data-preview}, [Path]{data-preview} | ✅ |
| [Enum]{data-preview}, ``Literal[...]`` | ✅ |
| [File]{data-preview} (``FileText``, …) | ✅ |
| ``list[...]``, ``tuple[...]``, nested unions | ❌ |

[DateTime]: ./datetime.md
[Enum]: ./enum.md
[File]: ./file.md
[Number]: ./number.md
[Path]: ./path.md
[UUID]: ./uuid.md

## Examples

Pick a pattern that matches your CLI—each snippet uses ``union_types=True`` on the command (not shown in every block).

//// tab | Symbolic name or number

Use ``Literal`` for fixed string **and** integer choices (``1234``, ``5678``), plus a general ``int`` for any other number. Help, completion, and errors list every choice (see **Try it**).

{* docs_src/parameter_types/union/tutorial001_py310.py hl[8:9] *}

////

//// tab | UUID or username

Same idea as a plain [UUID](./uuid.md) parameter, but you can pass a username string when the value is not a UUID.

{* docs_src/parameter_types/union/tutorial002_py310.py hl[1,8:9,17:18] *}

////

//// tab | Id or slug

The smallest union: parse integers when possible, otherwise keep a string slug.

{* docs_src/parameter_types/union/tutorial003_py310.py hl[6:7] *}

////

/// warning | Member order

Typer tries union members **in annotation order**. Put specific types before ``str`` (e.g. ``int | str``, not ``str | int``), or numeric strings will stay strings.

///

## Try it

Each tab uses a different union from the examples above.

//// tab | Help & valid input

```python
item_id: Literal["latest", "default", 1234, 5678] | int
```

<div class="termy">

```console
$ python main.py --help

// Metavar lists every Literal choice and INTEGER
Usage: main.py [OPTIONS] ITEM_ID:{latest|default|1234|5678|INTEGER}

Arguments:
  ITEM_ID:{latest|default|1234|5678|INTEGER}  [required]

$ python main.py latest
Loading item 'latest'

$ python main.py 1234
Loading item #1234

$ python main.py 42
Loading item #42
```

</div>

////

//// tab | Completion

```python
item_id: Literal["latest", "default", 1234, 5678] | int
```

<div class="termy">

```console
// Literal choices (strings and ints) get value completion
$ python main.py lat[TAB]

latest

$ python main.py 123[TAB]

1234
```

</div>

////

//// tab | Errors

```python
item_id: int | str
```

<div class="termy">

```console
$ python main.py

Usage: main.py [OPTIONS] ITEM_ID:{INTEGER|TEXT}
Try 'main.py --help' for help.
╭─ Error ──────────────────────────────────────────────────────────────────────╮
│ Missing argument 'ITEM_ID:{INTEGER|TEXT}'. Choose from:                      │
│         INTEGER,                                                             │
│         TEXT                                                                 │
╰──────────────────────────────────────────────────────────────────────────────╯

$ python main.py missing

Loading item 'missing'
```

</div>

////
