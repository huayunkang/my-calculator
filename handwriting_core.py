"""Safe conversion helpers for browser-side handwritten formula recognition."""

from __future__ import annotations

from dataclasses import dataclass
import re

from calculator_core import InputParseError, MAX_EXPRESSION_LENGTH


@dataclass(frozen=True)
class HandwritingResult:
    latex: str
    math_input: str
    status: str
    warnings: tuple[str, ...] = ()
    source: str = "drawing"


_FUNCTION_COMMANDS = {
    "sin": "sin",
    "cos": "cos",
    "tan": "tan",
    "arcsin": "asin",
    "arccos": "acos",
    "arctan": "atan",
    "sinh": "sinh",
    "cosh": "cosh",
    "tanh": "tanh",
    "log": "log",
    "ln": "ln",
    "exp": "exp",
}

_SIMPLE_COMMANDS = {
    r"\pi": "pi",
    r"\infty": "oo",
    r"\cdot": "*",
    r"\times": "*",
    r"\div": "/",
    r"\leq": "<=",
    r"\le": "<=",
    r"\geq": ">=",
    r"\ge": ">=",
    r"\neq": "!=",
}


def _extract_group(text: str, start: int) -> tuple[str, int]:
    if start >= len(text) or text[start] != "{":
        raise InputParseError("识别结果缺少大括号，请编辑公式后重试。")
    depth = 0
    for index in range(start, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1 : index], index + 1
    raise InputParseError("识别结果的大括号没有闭合，请编辑公式后重试。")


def _replace_group_command(text: str, command: str, builder) -> str:
    marker = f"\\{command}"
    while marker in text:
        start = text.index(marker)
        cursor = start + len(marker)
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        if cursor >= len(text) or text[cursor] != "{":
            raise InputParseError(f"无法理解 \\{command} 的写法，请补全大括号。")
        content, end = _extract_group(text, cursor)
        replacement = builder(content)
        text = text[:start] + replacement + text[end:]
    return text


def _replace_fraction(text: str) -> str:
    marker = r"\frac"
    while marker in text:
        start = text.index(marker)
        cursor = start + len(marker)
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        numerator, cursor = _extract_group(text, cursor)
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        denominator, end = _extract_group(text, cursor)
        replacement = (
            f"(({latex_to_math_input(numerator)})/"
            f"({latex_to_math_input(denominator)}))"
        )
        text = text[:start] + replacement + text[end:]
    return text


def _consume_script(text: str, cursor: int, marker: str) -> tuple[str | None, int]:
    while cursor < len(text) and text[cursor].isspace():
        cursor += 1
    if cursor >= len(text) or text[cursor] != marker:
        return None, cursor
    cursor += 1
    while cursor < len(text) and text[cursor].isspace():
        cursor += 1
    if cursor < len(text) and text[cursor] == "{":
        value, cursor = _extract_group(text, cursor)
        return value, cursor
    if cursor < len(text):
        return text[cursor], cursor + 1
    raise InputParseError("上下标内容不完整。")


def _convert_integral(text: str) -> str | None:
    stripped = text.strip()
    if not stripped.startswith(r"\int"):
        return None
    cursor = len(r"\int")
    lower, cursor = _consume_script(stripped, cursor, "_")
    upper, cursor = _consume_script(stripped, cursor, "^")
    if lower is None and upper is not None:
        lower, cursor = _consume_script(stripped, cursor, "_")
    body = stripped[cursor:].strip()
    differential = re.search(r"(?:\\,|\\!|\s)*(?:\\mathrm\s*)?\{?d([A-Za-z])\}?\s*$", body)
    if not differential:
        differential = re.search(r"(?:\\,|\\!|\s)*d([A-Za-z])\s*$", body)
    if not differential:
        raise InputParseError("积分式末尾需要写明 dx、dy 或 dt。")
    variable = differential.group(1)
    integrand = body[: differential.start()].strip()
    if not integrand:
        raise InputParseError("积分号后缺少被积函数。")
    converted = latex_to_math_input(integrand)
    if lower is None and upper is None:
        return f"Integral({converted},{variable})"
    if lower is None or upper is None:
        raise InputParseError("定积分的上限和下限必须同时存在。")
    return (
        f"Integral({converted},({variable},"
        f"{latex_to_math_input(lower)},{latex_to_math_input(upper)}))"
    )


def _convert_sum(text: str) -> str | None:
    stripped = text.strip()
    if not stripped.startswith(r"\sum"):
        return None
    cursor = len(r"\sum")
    lower, cursor = _consume_script(stripped, cursor, "_")
    upper, cursor = _consume_script(stripped, cursor, "^")
    if lower is None and upper is not None:
        lower, cursor = _consume_script(stripped, cursor, "_")
    if lower is None or upper is None:
        raise InputParseError("求和式需要同时包含起始下标和结束上标。")
    match = re.fullmatch(r"\s*([A-Za-z])\s*=\s*(.+)\s*", lower)
    if not match:
        raise InputParseError("求和下标请写成 n=1 这样的形式。")
    variable, start = match.groups()
    body = stripped[cursor:].strip()
    if not body:
        raise InputParseError("求和符号后缺少通项。")
    return (
        f"Sum({latex_to_math_input(body)},({variable},"
        f"{latex_to_math_input(start)},{latex_to_math_input(upper)}))"
    )


def latex_to_math_input(latex: str, context: str = "expression") -> str:
    """Convert a restricted LaTeX subset into the calculator expression syntax."""
    if latex is None or not str(latex).strip():
        raise InputParseError("没有识别到公式，请写清楚一些或改用键盘输入。")

    text = str(latex).strip()
    if len(text) > MAX_EXPRESSION_LENGTH * 3:
        raise InputParseError("识别结果过长，请裁剪到单行公式后重试。")

    text = re.sub(r"^\s*\$\$?|(?:\$\$?)\s*$", "", text)
    text = re.sub(r"^\\\[\s*|\s*\\\]$", "", text)
    text = text.replace(r"\left", "").replace(r"\right", "")
    text = text.replace(r"\displaystyle", "")
    text = text.replace(r"\,", " ").replace(r"\!", "")
    text = text.replace(r"\;", " ").replace(r"\:", " ")

    integral = _convert_integral(text)
    if integral is not None:
        return integral
    summation = _convert_sum(text)
    if summation is not None:
        return summation

    if r"\pm" in text or r"\mp" in text:
        raise InputParseError("± 会产生两个结果，请改成 + 或 - 后分别计算。")

    text = _replace_fraction(text)
    text = _replace_group_command(
        text,
        "sqrt",
        lambda value: f"sqrt({latex_to_math_input(value)})",
    )

    for latex_name, function_name in sorted(
        _FUNCTION_COMMANDS.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        text = _replace_group_command(
            text,
            latex_name,
            lambda value, name=function_name: f"{name}({latex_to_math_input(value)})",
        )
        text = re.sub(
            rf"\\{latex_name}\s+([A-Za-z0-9.]+)",
            rf"{function_name}(\1)",
            text,
        )
        text = text.replace(f"\\{latex_name}", function_name)

    for source, replacement in _SIMPLE_COMMANDS.items():
        text = text.replace(source, replacement)

    text = re.sub(
        r"\^\{([^{}]+)\}",
        lambda match: f"**({latex_to_math_input(match.group(1))})",
        text,
    )
    text = re.sub(r"\^([A-Za-z0-9.+-]+)", r"**(\1)", text)
    text = re.sub(r"_\{([A-Za-z0-9]+)\}", r"_\1", text)

    text = re.sub(
        r"\\(?:mathrm|operatorname)\s*\{([A-Za-z]+)\}",
        r"\1",
        text,
    )
    text = text.replace(r"\lvert", "|").replace(r"\rvert", "|")
    text = text.replace(r"\vert", "|")
    while "|" in text:
        match = re.search(r"\|([^|]+)\|", text)
        if not match:
            raise InputParseError("绝对值竖线没有成对出现。")
        text = text[: match.start()] + f"Abs({match.group(1)})" + text[match.end() :]

    text = text.replace("{", "(").replace("}", ")")
    text = text.replace("[", "(").replace("]", ")")
    text = re.sub(r"\\(?:quad|qquad)\b", " ", text)
    unknown_commands = sorted(set(re.findall(r"\\[A-Za-z]+", text)))
    if unknown_commands:
        raise InputParseError(
            "暂不支持这些手写符号：" + "、".join(unknown_commands[:4])
        )
    if "\\" in text:
        raise InputParseError("识别结果中仍有无法理解的 LaTeX 符号。")

    text = re.sub(r"\s+", " ", text).strip()
    if context == "equations":
        text = text.replace(";", "\n")
    return text


def convert_handwriting_result(
    latex: str,
    *,
    context: str = "expression",
    source: str = "drawing",
) -> HandwritingResult:
    try:
        math_input = latex_to_math_input(latex, context=context)
    except InputParseError as error:
        return HandwritingResult(
            latex=str(latex or ""),
            math_input="",
            status="needs_edit",
            warnings=(str(error),),
            source=source,
        )

    warnings: list[str] = []
    if math_input.startswith(("Integral(", "Sum(")):
        warnings.append("识别到了完整的积分或求和结构，请确认当前工具是否需要完整表达式。")
    return HandwritingResult(
        latex=str(latex),
        math_input=math_input,
        status="ready",
        warnings=tuple(warnings),
        source=source,
    )
