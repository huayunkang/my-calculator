"""Additional practical calculation helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import base64
import hashlib
import json
import math
import re
from urllib.parse import quote, unquote

import sympy as sp

from calculator_core import InputParseError, parse_math_expr


@dataclass(frozen=True)
class BudgetItem:
    name: str
    percent: float
    amount: float


ATOMIC_WEIGHTS = {
    "H": 1.008,
    "C": 12.011,
    "N": 14.007,
    "O": 15.999,
    "Na": 22.990,
    "Mg": 24.305,
    "Al": 26.982,
    "Si": 28.085,
    "P": 30.974,
    "S": 32.06,
    "Cl": 35.45,
    "K": 39.098,
    "Ca": 40.078,
    "Fe": 55.845,
    "Cu": 63.546,
    "Zn": 65.38,
    "Ag": 107.8682,
    "I": 126.904,
    "Ba": 137.327,
}


def limit_value(expression: str, variable: str, point: str, direction: str = "+-") -> sp.Expr:
    symbol = sp.Symbol(variable)
    expr = parse_math_expr(expression, {variable: symbol})
    target = sp.oo if point.strip().lower() in {"oo", "inf", "∞"} else parse_math_expr(point, {variable: symbol})
    dir_value = "+-" if direction == "双侧" else ("+" if direction == "右极限" else "-")
    return sp.limit(expr, symbol, target, dir=dir_value)


def taylor_series(expression: str, variable: str, center: float, order: int) -> sp.Expr:
    if not 0 <= order <= 12:
        raise InputParseError("阶数请控制在 0 到 12 之间。")
    symbol = sp.Symbol(variable)
    expr = parse_math_expr(expression, {variable: symbol})
    return sp.series(expr, symbol, center, order + 1).removeO()


def implicit_derivative(equation: str) -> sp.Expr:
    if "=" not in equation:
        raise InputParseError("隐函数方程需要包含等号。")
    x, y = sp.symbols("x y")
    left, right = equation.split("=", 1)
    relation = parse_math_expr(left, {"x": x, "y": y}) - parse_math_expr(right, {"x": x, "y": y})
    derivative = -sp.diff(relation, x) / sp.diff(relation, y)
    return sp.simplify(derivative)


def gradient(expression: str, variables: tuple[str, ...] = ("x", "y", "z")) -> tuple[sp.Expr, ...]:
    symbols = {name: sp.Symbol(name) for name in variables}
    expr = parse_math_expr(expression, symbols)
    return tuple(sp.diff(expr, symbols[name]) for name in variables)


def expressions_equivalent(first: str, second: str) -> bool:
    symbols = {name: sp.Symbol(name) for name in ("x", "y", "z", "t")}
    return sp.simplify(parse_math_expr(first, symbols) - parse_math_expr(second, symbols)) == 0


def trig_simplify(expression: str) -> sp.Expr:
    x = sp.Symbol("x")
    expr = parse_math_expr(expression, {"x": x})
    return sp.trigsimp(expr)


def conic_analysis(a: float, b: float, c: float, d: float, e: float, f: float) -> dict[str, str]:
    discriminant = b * b - 4 * a * c
    if a == b == c == 0:
        raise InputParseError("二次项不能全为 0。")
    if abs(discriminant) < 1e-12:
        kind = "抛物线"
    elif discriminant < 0:
        kind = "椭圆 / 圆" if abs(a - c) > 1e-12 or abs(b) > 1e-12 else "圆"
    else:
        kind = "双曲线"
    return {
        "类型": kind,
        "判别式": f"{discriminant:.10g}",
        "一般式": f"{a:g}x² + {b:g}xy + {c:g}y² + {d:g}x + {e:g}y + {f:g} = 0",
    }


def budget_split(total: float, wants: float = 30, savings: float = 20) -> tuple[BudgetItem, ...]:
    if total < 0:
        raise InputParseError("总预算不能为负数。")
    needs = 100 - wants - savings
    if min(needs, wants, savings) < 0:
        raise InputParseError("比例之和不能超过 100%。")
    return tuple(
        BudgetItem(name, percent, total * percent / 100)
        for name, percent in (("必要支出", needs), ("弹性消费", wants), ("储蓄/投资", savings))
    )


def saving_goal(target: float, current: float, monthly: float) -> tuple[int, float]:
    if target <= current:
        return 0, current
    if monthly <= 0:
        raise InputParseError("每月储蓄必须大于 0。")
    months = math.ceil((target - current) / monthly)
    return months, current + months * monthly


def annual_subscription_cost(monthly: float, yearly: float | None = None) -> dict[str, float]:
    if monthly < 0 or (yearly is not None and yearly < 0):
        raise InputParseError("订阅费用不能为负数。")
    monthly_total = monthly * 12
    result = {"月付年成本": monthly_total}
    if yearly is not None:
        result["年付成本"] = yearly
        result["年付节省"] = monthly_total - yearly
    return result


def countdown_days(target: date, today: date | None = None) -> int:
    return (target - (today or date.today())).days


def fuel_cost(distance: float, consumption_per_100: float, price: float) -> tuple[float, float]:
    if min(distance, consumption_per_100, price) < 0:
        raise InputParseError("距离、能耗和单价不能为负数。")
    used = distance * consumption_per_100 / 100
    return used, used * price


def compare_unit_prices(options: list[tuple[str, float, float]]) -> list[dict[str, float | str]]:
    rows = []
    for name, price, quantity in options:
        if price < 0 or quantity <= 0:
            raise InputParseError("价格不能为负，数量必须大于 0。")
        rows.append({"名称": name, "总价": price, "数量": quantity, "单价": price / quantity})
    return sorted(rows, key=lambda row: float(row["单价"]))


def installment_cost(price: float, months: int, fee_percent: float = 0) -> dict[str, float]:
    if price < 0 or months <= 0 or fee_percent < 0:
        raise InputParseError("价格和期数必须有效，手续费不能为负。")
    fee = price * fee_percent / 100
    total = price + fee
    return {"总成本": total, "手续费": fee, "每期": total / months}


def base64_transform(text: str, mode: str) -> str:
    if mode == "编码":
        return base64.b64encode(text.encode("utf-8")).decode("ascii")
    if mode == "解码":
        try:
            return base64.b64decode(text.encode("ascii"), validate=True).decode("utf-8")
        except Exception as error:
            raise InputParseError("Base64 内容无法解码为 UTF-8 文本。") from error
    raise InputParseError("未知 Base64 操作。")


def url_transform(text: str, mode: str) -> str:
    if mode == "编码":
        return quote(text, safe="")
    if mode == "解码":
        return unquote(text)
    raise InputParseError("未知 URL 操作。")


def hash_digest(text: str, algorithm: str) -> str:
    allowed = {"md5", "sha1", "sha256", "sha512"}
    if algorithm not in allowed:
        raise InputParseError("不支持该哈希算法。")
    return hashlib.new(algorithm, text.encode("utf-8")).hexdigest()


def color_convert(value: str) -> dict[str, str]:
    text = value.strip()
    if text.startswith("#"):
        hex_value = text[1:]
        if len(hex_value) == 3:
            hex_value = "".join(ch * 2 for ch in hex_value)
        if not re.fullmatch(r"[0-9A-Fa-f]{6}", hex_value):
            raise InputParseError("HEX 颜色格式应类似 #3366ff。")
        r, g, b = (int(hex_value[i:i+2], 16) for i in (0, 2, 4))
    else:
        parts = [int(item) for item in re.findall(r"\d+", text)]
        if len(parts) != 3 or any(not 0 <= item <= 255 for item in parts):
            raise InputParseError("RGB 格式应类似 51,102,255。")
        r, g, b = parts
    rf, gf, bf = r / 255, g / 255, b / 255
    max_c, min_c = max(rf, gf, bf), min(rf, gf, bf)
    light = (max_c + min_c) / 2
    if max_c == min_c:
        hue = saturation = 0
    else:
        delta = max_c - min_c
        saturation = delta / (2 - max_c - min_c) if light > .5 else delta / (max_c + min_c)
        if max_c == rf:
            hue = ((gf - bf) / delta + (6 if gf < bf else 0)) / 6
        elif max_c == gf:
            hue = ((bf - rf) / delta + 2) / 6
        else:
            hue = ((rf - gf) / delta + 4) / 6
    return {
        "HEX": f"#{r:02X}{g:02X}{b:02X}",
        "RGB": f"rgb({r}, {g}, {b})",
        "HSL": f"hsl({round(hue*360)}, {round(saturation*100)}%, {round(light*100)}%)",
    }


def json_format(text: str) -> str:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise InputParseError(f"JSON 格式错误：第 {error.lineno} 行第 {error.colno} 列。") from error
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)


def regex_matches(pattern: str, text: str) -> list[str]:
    try:
        return [match.group(0) for match in re.finditer(pattern, text)]
    except re.error as error:
        raise InputParseError(f"正则表达式错误：{error}") from error


def parse_formula(formula: str) -> dict[str, int]:
    tokens = re.findall(r"([A-Z][a-z]?|\(|\)|\d+)", formula)
    if not tokens or "".join(tokens) != formula:
        raise InputParseError("化学式只能包含元素符号、括号和数字。")
    stack: list[dict[str, int]] = [{}]
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token == "(":
            stack.append({})
        elif token == ")":
            if len(stack) == 1:
                raise InputParseError("括号不匹配。")
            group = stack.pop()
            multiplier = 1
            if index + 1 < len(tokens) and tokens[index + 1].isdigit():
                multiplier = int(tokens[index + 1])
                index += 1
            for element, count in group.items():
                stack[-1][element] = stack[-1].get(element, 0) + count * multiplier
        elif token.isdigit():
            raise InputParseError("数字必须跟在元素或右括号后。")
        else:
            if token not in ATOMIC_WEIGHTS:
                raise InputParseError(f"暂不支持元素 {token}。")
            multiplier = 1
            if index + 1 < len(tokens) and tokens[index + 1].isdigit():
                multiplier = int(tokens[index + 1])
                index += 1
            stack[-1][token] = stack[-1].get(token, 0) + multiplier
        index += 1
    if len(stack) != 1:
        raise InputParseError("括号不匹配。")
    return stack[0]


def molar_mass(formula: str) -> float:
    return sum(ATOMIC_WEIGHTS[element] * count for element, count in parse_formula(formula).items())


def amount_from_mass(mass: float, formula: str) -> float:
    if mass < 0:
        raise InputParseError("质量不能为负数。")
    return mass / molar_mass(formula)


def mass_fraction(solute_mass: float, solution_mass: float) -> float:
    if solute_mass < 0 or solution_mass <= 0 or solute_mass > solution_mass:
        raise InputParseError("溶质质量和溶液质量不合理。")
    return solute_mass / solution_mass * 100


def molarity(moles: float, volume_l: float) -> float:
    if moles < 0 or volume_l <= 0:
        raise InputParseError("物质的量不能为负，体积必须大于 0。")
    return moles / volume_l


def dilution(c1: float, v1: float | None, c2: float, v2: float | None) -> float:
    if c1 <= 0 or c2 <= 0:
        raise InputParseError("浓度必须大于 0。")
    if v1 is None and v2 is not None:
        return c2 * v2 / c1
    if v2 is None and v1 is not None:
        return c1 * v1 / c2
    raise InputParseError("请只留一个体积未知。")
