# Experimental support for passing ``typing.Union[...]`` or ``A | B | C``
# annotations to ``typer.Option`` and ``typer.Argument`` parameters.

from collections.abc import Callable, Sequence
from copy import copy
from functools import wraps
from types import UnionType
from typing import Any, Union, get_args, get_origin

from . import _click
from ._click import exceptions, types
from ._click.shell_completion import CompletionItem
from ._types import TyperChoice
from ._typing import is_literal_type, is_union
from .models import (
    ArgumentInfo,
    NoneType,
    OptionInfo,
    ParameterInfo,
    ParamMeta,
    Required,
)

_max_union_members = 8

_CALLBACK_UNION_TYPES_ATTR = "__typer_union_types__"

_MULTI_VALUE_PARAM_TYPE_MESSAGE = (
    "This Click parameter type consumes multiple CLI values and cannot be "
    "used as a member of a union annotation."
)


def set_callback_union_types(callback: Callable[..., Any]) -> None:
    setattr(callback, _CALLBACK_UNION_TYPES_ATTR, True)


def callback_uses_union_types(callback: Callable[..., Any] | None) -> bool:
    if callback is None:
        return False
    return bool(getattr(callback, _CALLBACK_UNION_TYPES_ATTR, False))


def note_callback_union_types(
    callback: Callable[..., Any], *, union_types: bool
) -> None:
    if union_types:
        set_callback_union_types(callback)


def _union_members(annotation: Any) -> tuple[Any, ...]:
    origin = get_origin(annotation)
    if origin is Union or origin is UnionType:
        return get_args(annotation)
    return ()


def _is_multi_member_union(annotation: Any) -> bool:
    origin = get_origin(annotation)
    if origin is None or not is_union(origin):
        return False
    members = [t for t in _union_members(annotation) if t is not NoneType]
    return len(members) > 1


def _unsupported_union_member_message(member: Any) -> str | None:
    if is_literal_type(member):
        return None
    origin = get_origin(member)
    if origin is None:
        return None
    if is_union(origin):
        return "Nested union types are not supported as union members."
    if isinstance(origin, type) and issubclass(origin, (list, tuple)):
        return (
            f"{repr(member)} is not yet supported by Argument(...) or Option(...) "
            "within a Union type."
        )
    return None


def _unsupported_click_member_message(click_type: types.ParamType) -> str | None:
    if click_type.is_composite or isinstance(click_type, types.Tuple):
        return _MULTI_VALUE_PARAM_TYPE_MESSAGE
    if click_type.arity != 1:
        return _MULTI_VALUE_PARAM_TYPE_MESSAGE
    return None


def _member_click_type(
    *,
    member_type: Any,
    get_click_type: Callable[..., types.ParamType],
    parameter_info: ParameterInfo,
) -> types.ParamType:
    message = _unsupported_union_member_message(member_type)
    assert message is None, message
    try:
        click_type = get_click_type(
            annotation=member_type, parameter_info=parameter_info
        )
    except RuntimeError as exc:
        raise AssertionError(
            f"{repr(member_type)} is not supported as a union member. "
            "Typer may support this type for ordinary parameters, but not inside "
            f"``union_types`` unions. ({exc})"
        ) from exc
    message = _unsupported_click_member_message(click_type)
    assert message is None, (
        f"{repr(member_type)} is supported by Typer as a parameter type, "
        f"but not as a member of a union annotation. {message}"
    )
    return click_type


def _warn_greedy_str_first(member_types: list[Any]) -> None:
    import warnings

    for index, member in enumerate(member_types):
        if member not in (str, bytes):
            continue
        later = [m for m in member_types[index + 1 :] if not is_literal_type(m)]
        if not later:
            continue
        later_names = ", ".join(getattr(m, "__name__", repr(m)) for m in later)
        member_name = getattr(member, "__name__", member)
        warnings.warn(
            f"`{member_name}` appears before [{later_names}] in a union annotation. "
            "Because Typer collects values from the terminal as strings (or bytes), "
            "the later type(s) will never be reached. "
            "Consider reordering the union so that more-specific types come first, "
            f"e.g. `{later_names} | {member_name}`.",
            stacklevel=4,
            category=UserWarning,
        )
        break


def _display_choices(
    click_types: tuple[types.ParamType, ...], ctx: _click.Context | None
) -> tuple[str, ...]:
    choices: list[str] = []
    for click_type in click_types:
        if isinstance(click_type, TyperChoice):
            choices.extend(str(v) for v in click_type._normalized_mapping(ctx).values())
        else:
            choices.append(click_type.name.upper())
    return tuple(dict.fromkeys(choices))


class UnionParamType(types.ParamType):
    name = "union"

    def __init__(
        self,
        *,
        click_types: Sequence[types.ParamType],
        convertors: Sequence[Callable[[Any], Any] | None],
    ) -> None:
        self.click_types = tuple(click_types)
        self.convertors = tuple(convertors)

    def get_metavar(self, param: _click.Parameter, ctx: _click.Context) -> str:
        joined = "|".join(_display_choices(self.click_types, ctx))
        if param.required and param.param_type_name == "argument":
            return f"{{{joined}}}"
        return f"[{joined}]"

    def get_missing_message(
        self, param: _click.Parameter, ctx: _click.Context | None
    ) -> str:
        choices = ",\n\t".join(_display_choices(self.click_types, ctx))
        return f"Choose from:\n\t{choices}"

    def convert(
        self,
        value: Any,
        param: _click.Parameter | None,
        ctx: _click.Context | None,
    ) -> Any:
        for click_type, convertor in zip(
            self.click_types, self.convertors, strict=True
        ):
            try:
                converted = click_type.convert(value, param, ctx)
                if convertor:
                    return convertor(converted)
                return converted
            except (exceptions.BadParameter, TypeError, ValueError):
                continue
        display_choices = _display_choices(self.click_types, ctx)
        if all(not isinstance(ct, TyperChoice) for ct in self.click_types):
            type_names = ", ".join(display_choices)
            self.fail(
                f"'{value}' could not be converted to any of: {type_names}.",
                param=param,
                ctx=ctx,
            )
        choices = ", ".join(repr(c) for c in display_choices)
        self.fail(f"{value!r} is not one of {choices}.", param=param, ctx=ctx)

    def shell_complete(
        self, ctx: _click.Context, param: _click.Parameter, incomplete: str
    ) -> list[CompletionItem]:
        completions: list[CompletionItem] = []
        seen: set[str] = set()
        for click_type in self.click_types:
            for item in click_type.shell_complete(ctx, param, incomplete):
                if item.value in seen:
                    continue
                seen.add(item.value)
                completions.append(item)
        return completions

    def __repr__(self) -> str:
        return f"UnionParamType({[repr(t) for t in self.click_types]})"


def _build_union_type(
    *,
    annotation: Any,
    get_click_type: Callable[..., types.ParamType],
    get_convertor: Callable[[Any], Callable[[Any], Any] | None],
    parameter_info: ParameterInfo,
) -> UnionParamType:
    member_types = [t for t in _union_members(annotation) if t is not NoneType]
    assert len(member_types) > 1
    assert len(member_types) <= _max_union_members, (
        f"Union type has {len(member_types)} non-None members, "
        f"which exceeds the maximum of {_max_union_members}. "
        "Consider splitting the union into smaller types."
    )

    _warn_greedy_str_first(member_types)

    union_click_types: list[types.ParamType] = []
    union_convertors: list[Callable[[Any], Any] | None] = []
    for member_type in member_types:
        union_click_types.append(
            _member_click_type(
                member_type=member_type,
                get_click_type=get_click_type,
                parameter_info=parameter_info,
            )
        )
        union_convertors.append(get_convertor(member_type))
    return UnionParamType(click_types=union_click_types, convertors=union_convertors)


def _param_with_union_type(param: ParamMeta, union_type: UnionParamType) -> ParamMeta:
    if isinstance(param.default, ParameterInfo):
        parameter_info = copy(param.default)
        parameter_info.click_type = union_type
        return ParamMeta(name=param.name, default=parameter_info, annotation=str)
    if param.default == Required or param.default is param.empty:
        return ParamMeta(
            name=param.name,
            default=ArgumentInfo(click_type=union_type, default=Required),
            annotation=str,
        )
    return ParamMeta(
        name=param.name,
        default=OptionInfo(default=param.default, click_type=union_type),
        annotation=str,
    )


def _parameter_info_from_param(param: ParamMeta) -> ParameterInfo:
    if isinstance(param.default, ParameterInfo):
        return param.default
    if param.default == Required or param.default is param.empty:
        return ArgumentInfo()
    return OptionInfo()


def get_click_param_function_for_union_types(
    get_click_param_fn: Callable[[ParamMeta], tuple[Any, Any]],
    *,
    union_types: bool,
) -> Callable[[ParamMeta], tuple[Any, Any]]:
    if not union_types:
        return get_click_param_fn

    from .main import determine_type_convertor, get_click_type

    @wraps(get_click_param_fn)
    def wrapper(param: ParamMeta) -> tuple[Any, Any]:
        annotation = param.annotation if param.annotation is not param.empty else str
        if not _is_multi_member_union(annotation):
            return get_click_param_fn(param)
        parameter_info = _parameter_info_from_param(param)
        resolved_union_type = _build_union_type(
            annotation=annotation,
            get_click_type=get_click_type,
            get_convertor=determine_type_convertor,
            parameter_info=parameter_info,
        )
        return get_click_param_fn(_param_with_union_type(param, resolved_union_type))

    return wrapper
