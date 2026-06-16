"""Pure calculation helpers for the extended practical tool pages."""

from __future__ import annotations

from dataclasses import dataclass
import math
import unicodedata

import sympy as sp

from calculator_core import InputParseError, parse_math_expr


X = sp.Symbol("x", real=True)


@dataclass(frozen=True)
class TriangleResult:
    a: float
    b: float
    c: float
    angle_a: float
    angle_b: float
    angle_c: float
    area: float
    perimeter: float


@dataclass(frozen=True)
class LoanSummary:
    monthly_payment: float
    total_payment: float
    total_interest: float
    schedule: tuple[tuple[int, float, float, float], ...]


@dataclass(frozen=True)
class IntegerRepresentation:
    original: int
    bits: int
    signed_value: int
    unsigned_value: int
    binary: str
    hexadecimal: str
    overflowed: bool


def solve_inequality(text: str, variable: str = "x") -> tuple[sp.Rel, sp.Set]:
    expression = (text or "").strip().replace("≤", "<=").replace("≥", ">=")
    operators = ("<=", ">=", "!=", "<", ">", "=")
    operator = next((item for item in operators if item in expression), None)
    if operator is None:
        raise InputParseError("请输入带有 <、>、≤ 或 ≥ 的一元不等式。")
    left_text, right_text = expression.split(operator, 1)
    symbol = sp.Symbol(variable, real=True)
    symbols = {variable: symbol}
    left = parse_math_expr(left_text, symbols)
    right = parse_math_expr(right_text, symbols)
    relation_map = {
        "<": sp.Lt,
        ">": sp.Gt,
        "<=": sp.Le,
        ">=": sp.Ge,
        "=": sp.Eq,
        "!=": sp.Ne,
    }
    relation = relation_map[operator](left, right)
    try:
        solution = sp.solve_univariate_inequality(
            relation,
            symbol,
            relational=False,
        )
    except (NotImplementedError, ValueError) as error:
        raise InputParseError("暂时无法求解这个不等式，请尝试移项或化简后重试。") from error
    return relation, solution


def polynomial_analysis(
    expression: str,
    *,
    divisor: str | None = None,
    variable: str = "x",
) -> dict[str, sp.Expr]:
    symbol = sp.Symbol(variable)
    value = parse_math_expr(expression, {variable: symbol})
    try:
        polynomial = sp.Poly(value, symbol)
    except sp.PolynomialError as error:
        raise InputParseError(f"请输入关于 {variable} 的多项式。") from error
    result: dict[str, sp.Expr] = {
        "expanded": sp.expand(polynomial.as_expr()),
        "factored": sp.factor(polynomial.as_expr()),
    }
    if divisor and divisor.strip():
        divisor_expr = parse_math_expr(divisor, {variable: symbol})
        try:
            quotient, remainder = sp.div(polynomial.as_expr(), divisor_expr, symbol)
        except sp.PolynomialError as error:
            raise InputParseError("除式也必须是同一变量的多项式。") from error
        result["quotient"] = sp.expand(quotient)
        result["remainder"] = sp.expand(remainder)
    return result


def _triangle_result(a: float, b: float, c: float) -> TriangleResult:
    if min(a, b, c) <= 0:
        raise InputParseError("三角形边长必须大于 0。")
    if a + b <= c or a + c <= b or b + c <= a:
        raise InputParseError("这些边长不能组成三角形。")
    angle_a = math.degrees(math.acos((b * b + c * c - a * a) / (2 * b * c)))
    angle_b = math.degrees(math.acos((a * a + c * c - b * b) / (2 * a * c)))
    angle_c = 180 - angle_a - angle_b
    semiperimeter = (a + b + c) / 2
    area = math.sqrt(
        max(
            0.0,
            semiperimeter
            * (semiperimeter - a)
            * (semiperimeter - b)
            * (semiperimeter - c),
        )
    )
    return TriangleResult(
        a,
        b,
        c,
        angle_a,
        angle_b,
        angle_c,
        area,
        a + b + c,
    )


def solve_triangle_sss(a: float, b: float, c: float) -> TriangleResult:
    return _triangle_result(float(a), float(b), float(c))


def solve_triangle_sas(a: float, b: float, angle_c: float) -> TriangleResult:
    if a <= 0 or b <= 0:
        raise InputParseError("边长必须大于 0。")
    if not 0 < angle_c < 180:
        raise InputParseError("夹角必须在 0° 到 180° 之间。")
    radians = math.radians(angle_c)
    c = math.sqrt(a * a + b * b - 2 * a * b * math.cos(radians))
    return _triangle_result(float(a), float(b), c)


def solve_triangle_asa(
    angle_a: float,
    angle_b: float,
    side_c: float,
) -> TriangleResult:
    angle_c = 180 - angle_a - angle_b
    if side_c <= 0:
        raise InputParseError("已知边长必须大于 0。")
    if min(angle_a, angle_b, angle_c) <= 0:
        raise InputParseError("三个内角必须都大于 0°，且总和为 180°。")
    scale = side_c / math.sin(math.radians(angle_c))
    a = scale * math.sin(math.radians(angle_a))
    b = scale * math.sin(math.radians(angle_b))
    return _triangle_result(a, b, float(side_c))


def coordinate_line(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
) -> dict[str, float | tuple[float, float] | None]:
    if x1 == x2 and y1 == y2:
        raise InputParseError("两个点不能完全重合。")
    dx, dy = x2 - x1, y2 - y1
    return {
        "distance": math.hypot(dx, dy),
        "midpoint": ((x1 + x2) / 2, (y1 + y2) / 2),
        "slope": None if dx == 0 else dy / dx,
        "a": dy,
        "b": -dx,
        "c": dx * y1 - dy * x1,
    }


def circle_from_three_points(
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
) -> tuple[float, float, float]:
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    determinant = 2 * (
        x1 * (y2 - y3)
        + x2 * (y3 - y1)
        + x3 * (y1 - y2)
    )
    if abs(determinant) < 1e-12:
        raise InputParseError("三个点共线，无法确定唯一的圆。")
    ux = (
        (x1 * x1 + y1 * y1) * (y2 - y3)
        + (x2 * x2 + y2 * y2) * (y3 - y1)
        + (x3 * x3 + y3 * y3) * (y1 - y2)
    ) / determinant
    uy = (
        (x1 * x1 + y1 * y1) * (x3 - x2)
        + (x2 * x2 + y2 * y2) * (x1 - x3)
        + (x3 * x3 + y3 * y3) * (x2 - x1)
    ) / determinant
    return ux, uy, math.hypot(ux - x1, uy - y1)


def simple_interest(principal: float, annual_rate: float, years: float) -> tuple[float, float]:
    if principal < 0 or annual_rate < 0 or years < 0:
        raise InputParseError("本金、利率和年数不能为负数。")
    interest = principal * annual_rate / 100 * years
    return interest, principal + interest


def compound_interest(
    principal: float,
    annual_rate: float,
    years: float,
    compounds_per_year: int,
) -> tuple[float, float]:
    if principal < 0 or annual_rate < 0 or years < 0:
        raise InputParseError("本金、利率和年数不能为负数。")
    if compounds_per_year <= 0:
        raise InputParseError("每年计息次数必须大于 0。")
    total = principal * (
        1 + annual_rate / 100 / compounds_per_year
    ) ** (compounds_per_year * years)
    return total - principal, total


def loan_payment(
    principal: float,
    annual_rate: float,
    years: float,
) -> LoanSummary:
    if principal <= 0 or years <= 0 or annual_rate < 0:
        raise InputParseError("贷款金额和年数必须大于 0，利率不能为负数。")
    months = round(years * 12)
    monthly_rate = annual_rate / 100 / 12
    if monthly_rate == 0:
        payment = principal / months
    else:
        payment = principal * monthly_rate * (1 + monthly_rate) ** months / (
            (1 + monthly_rate) ** months - 1
        )
    balance = principal
    schedule: list[tuple[int, float, float, float]] = []
    for month in range(1, months + 1):
        interest = balance * monthly_rate
        principal_paid = min(payment - interest, balance)
        balance = max(0.0, balance - principal_paid)
        schedule.append((month, principal_paid, interest, balance))
    total = payment * months
    return LoanSummary(payment, total, total - principal, tuple(schedule))


def checkout_total(
    subtotal: float,
    *,
    discount_percent: float = 0,
    tax_percent: float = 0,
    tip_percent: float = 0,
    people: int = 1,
) -> dict[str, float]:
    if subtotal < 0:
        raise InputParseError("原价不能为负数。")
    if not 0 <= discount_percent <= 100:
        raise InputParseError("折扣比例必须在 0% 到 100% 之间。")
    if min(tax_percent, tip_percent) < 0:
        raise InputParseError("税率和小费比例不能为负数。")
    if people <= 0:
        raise InputParseError("分摊人数必须大于 0。")
    discounted = subtotal * (1 - discount_percent / 100)
    tax = discounted * tax_percent / 100
    tip = discounted * tip_percent / 100
    total = discounted + tax + tip
    return {
        "discounted": discounted,
        "tax": tax,
        "tip": tip,
        "total": total,
        "per_person": total / people,
    }


def bitwise_operation(left: int, right: int, operation: str) -> int:
    operations = {
        "AND": lambda: left & right,
        "OR": lambda: left | right,
        "XOR": lambda: left ^ right,
        "左移": lambda: left << right,
        "右移": lambda: left >> right,
    }
    if operation not in operations:
        raise InputParseError("不支持该位运算。")
    if operation in {"左移", "右移"} and right < 0:
        raise InputParseError("移位位数不能为负数。")
    return operations[operation]()


def integer_representation(value: int, bits: int) -> IntegerRepresentation:
    if bits not in {8, 16, 32, 64}:
        raise InputParseError("位宽只能选择 8、16、32 或 64。")
    modulus = 1 << bits
    unsigned = int(value) % modulus
    signed = unsigned if unsigned < (1 << (bits - 1)) else unsigned - modulus
    minimum, maximum = -(1 << (bits - 1)), (1 << (bits - 1)) - 1
    return IntegerRepresentation(
        original=int(value),
        bits=bits,
        signed_value=signed,
        unsigned_value=unsigned,
        binary=format(unsigned, f"0{bits}b"),
        hexadecimal=format(unsigned, f"0{bits // 4}X"),
        overflowed=not minimum <= int(value) <= maximum,
    )


def unicode_details(text: str) -> tuple[dict[str, str], ...]:
    if not text:
        raise InputParseError("请输入至少一个字符。")
    if len(text) > 32:
        raise InputParseError("一次最多查询 32 个字符。")
    rows = []
    for character in text:
        codepoint = ord(character)
        rows.append(
            {
                "字符": character,
                "Unicode": f"U+{codepoint:04X}",
                "十进制": str(codepoint),
                "UTF-8": character.encode("utf-8").hex(" ").upper(),
                "名称": unicodedata.name(character, "未命名字符"),
            }
        )
    return tuple(rows)
