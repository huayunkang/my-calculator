"""Challenge progress, grading, and import/export helpers."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
import json
import math
import random
from typing import Any

import sympy as sp

from calculator_core import InputParseError, parse_math_expr


PROGRESS_VERSION = 1
MAX_PROGRESS_BYTES = 80_000


@dataclass(frozen=True)
class Challenge:
    id: str
    category: str
    prompt: str
    example: str
    answer: str
    tolerance: float = 1e-9
    hint: str = ""
    target_tool: str = "📚 微积分"
    xp: int = 10


@dataclass(frozen=True)
class GradeResult:
    status: str
    message: str
    earned_xp: int = 0
    normalized_answer: str = ""

    @property
    def correct(self) -> bool:
        return self.status in {"correct", "approx"}


@dataclass
class ProgressSnapshot:
    version: int = PROGRESS_VERSION
    xp: int = 0
    level: int = 1
    badges: list[str] = field(default_factory=list)
    completed: list[str] = field(default_factory=list)
    streak_days: int = 0
    last_completed_date: str | None = None
    exported_at: str | None = None


BADGES: dict[str, tuple[str, str]] = {
    "first_step": ("第一步", "完成第 1 个挑战"),
    "five_clear": ("小试身手", "累计完成 5 个挑战"),
    "ten_clear": ("越算越顺", "累计完成 10 个挑战"),
    "streak_3": ("三日连击", "连续 3 天完成挑战"),
    "level_3": ("Lv.3 探索者", "等级达到 3"),
    "math_runner": ("数学跑者", "完成至少 3 个数学挑战"),
}


def level_from_xp(xp: int) -> int:
    return max(1, int(math.sqrt(max(0, xp) / 50)) + 1)


def default_progress() -> ProgressSnapshot:
    return ProgressSnapshot()


def generate_challenges(day: date | None = None) -> list[Challenge]:
    current = day or date.today()
    seed = current.toordinal()
    rng = random.Random(seed)
    a = rng.randint(2, 6)
    b = rng.randint(1, 8)
    c = rng.randint(1, 4)
    number = rng.choice([64, 81, 125, 216, 343])
    root = round(number ** (1 / 3))
    return [
        Challenge(
            id=f"{current.isoformat()}-derivative",
            category="微积分",
            prompt=f"求导：f(x) = {a}x^3 + {b}x",
            example=f"{a}*x^3+{b}*x",
            answer=f"{3*a}*x^2+{b}",
            hint="幂函数求导：x^n 的导数是 n*x^(n-1)。",
            target_tool="📚 微积分",
            xp=15,
        ),
        Challenge(
            id=f"{current.isoformat()}-equation",
            category="方程",
            prompt=f"解方程：{a}x + {b} = {a*c + b}",
            example=f"{a}*x+{b}={a*c+b}",
            answer=str(c),
            hint="先移项，再除以 x 的系数。",
            target_tool="🔍 解方程",
            xp=12,
        ),
        Challenge(
            id=f"{current.isoformat()}-percent",
            category="生活",
            prompt=f"{number} 打 {10-a} 折后是多少？",
            example=f"{number} * {(10-a)*10}%",
            answer=str(number * (10 - a) / 10),
            tolerance=1e-6,
            hint="打 8 折就是乘以 0.8。",
            target_tool="💰 生活金融",
            xp=10,
        ),
        Challenge(
            id=f"{current.isoformat()}-programmer",
            category="程序员",
            prompt=f"{number} 的十六进制是多少？",
            example=str(number),
            answer=hex(number),
            hint="可以用程序员工具的进制转换。",
            target_tool="💻 程序员",
            xp=10,
        ),
        Challenge(
            id=f"{current.isoformat()}-chemistry",
            category="化学",
            prompt=f"{number} g 水约等于多少 mol？只填数字，取摩尔质量 18 g/mol。",
            example=f"{number}/18",
            answer=str(number / 18),
            tolerance=0.02,
            hint="物质的量 n = m / M。",
            target_tool="⚗️ 化学轻工具",
            xp=10,
        ),
        Challenge(
            id=f"{current.isoformat()}-cube",
            category="心算",
            prompt=f"{root}^3 等于多少？",
            example=f"{root}^3",
            answer=str(number),
            hint="也可以用普通计算确认。",
            target_tool="🧰 新手实用工具",
            xp=8,
        ),
    ]


def grade_challenge(answer: str, challenge: Challenge) -> GradeResult:
    raw = (answer or "").strip()
    if not raw:
        return GradeResult("skipped", "还没有填写答案。")

    expected = challenge.answer.strip()
    if raw.lower() == expected.lower():
        return GradeResult("correct", "完全正确。", challenge.xp, raw)

    # Hex answers are common in programmer challenges.
    if expected.lower().startswith("0x"):
        try:
            if int(raw, 0) == int(expected, 16):
                return GradeResult("correct", "数值正确。", challenge.xp, raw)
        except ValueError:
            return GradeResult("format_error", "请输入十进制整数或 0x 开头的十六进制。")

    try:
        expected_expr = parse_math_expr(expected, {"x": sp.Symbol("x")})
        answer_expr = parse_math_expr(raw, {"x": sp.Symbol("x")})
        if sp.simplify(expected_expr - answer_expr) == 0:
            return GradeResult("correct", "符号等价，正确。", challenge.xp, str(answer_expr))
        if not expected_expr.free_symbols and not answer_expr.free_symbols:
            diff = abs(float(expected_expr.evalf()) - float(answer_expr.evalf()))
            if diff <= challenge.tolerance:
                return GradeResult("approx", "在允许误差内。", challenge.xp, str(answer_expr))
            return GradeResult("wrong", f"差值约 {diff:.6g}，再检查一下。", 0, str(answer_expr))
    except (InputParseError, TypeError, ValueError, OverflowError) as error:
        return GradeResult("format_error", f"答案格式暂时无法解析：{error}")

    return GradeResult("wrong", "答案还不等价，可以看看提示再试。", 0, raw)


def apply_challenge_result(
    snapshot: ProgressSnapshot,
    challenge: Challenge,
    grade: GradeResult,
    today: date | None = None,
) -> tuple[ProgressSnapshot, list[str]]:
    if not grade.correct or challenge.id in snapshot.completed:
        return snapshot, []

    current = today or date.today()
    previous_last = snapshot.last_completed_date
    completed = [*snapshot.completed, challenge.id]
    xp = snapshot.xp + grade.earned_xp
    streak = snapshot.streak_days
    if previous_last:
        try:
            last_date = date.fromisoformat(previous_last)
            delta = (current - last_date).days
            if delta == 1:
                streak += 1
            elif delta > 1:
                streak = 1
        except ValueError:
            streak = 1
    else:
        streak = 1

    badges = list(snapshot.badges)
    unlocked: list[str] = []
    challenge_categories = [item.split("-")[-1] for item in completed]
    candidates = []
    if len(completed) >= 1:
        candidates.append("first_step")
    if len(completed) >= 5:
        candidates.append("five_clear")
    if len(completed) >= 10:
        candidates.append("ten_clear")
    if streak >= 3:
        candidates.append("streak_3")
    if level_from_xp(xp) >= 3:
        candidates.append("level_3")
    if sum(1 for item in challenge_categories if item == "derivative") >= 3:
        candidates.append("math_runner")
    for badge in candidates:
        if badge not in badges:
            badges.append(badge)
            unlocked.append(badge)

    return (
        ProgressSnapshot(
            version=PROGRESS_VERSION,
            xp=xp,
            level=level_from_xp(xp),
            badges=badges,
            completed=completed[-200:],
            streak_days=streak,
            last_completed_date=current.isoformat(),
        ),
        unlocked,
    )


def export_progress(snapshot: ProgressSnapshot) -> str:
    data = asdict(snapshot)
    data["version"] = PROGRESS_VERSION
    data["level"] = level_from_xp(int(data.get("xp", 0)))
    data["exported_at"] = datetime.now(timezone.utc).isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)


def import_progress(text: str) -> ProgressSnapshot:
    if not text or not text.strip():
        raise InputParseError("进度文件是空的。")
    if len(text.encode("utf-8")) > MAX_PROGRESS_BYTES:
        raise InputParseError("进度文件过大，请确认没有上传错文件。")
    try:
        data: Any = json.loads(text)
    except json.JSONDecodeError as error:
        raise InputParseError("进度文件不是有效 JSON。") from error
    if not isinstance(data, dict):
        raise InputParseError("进度文件格式不正确。")
    if data.get("version") != PROGRESS_VERSION:
        raise InputParseError("进度文件版本不兼容。")

    xp = _bounded_int(data.get("xp", 0), 0, 1_000_000, "经验值")
    badges = _string_list(data.get("badges", []), 80, "徽章")
    completed = _string_list(data.get("completed", []), 500, "完成记录")
    streak = _bounded_int(data.get("streak_days", 0), 0, 3650, "连续天数")
    last_completed = data.get("last_completed_date")
    if last_completed is not None:
        if not isinstance(last_completed, str):
            raise InputParseError("最后完成日期格式不正确。")
        date.fromisoformat(last_completed)
    return ProgressSnapshot(
        version=PROGRESS_VERSION,
        xp=xp,
        level=level_from_xp(xp),
        badges=badges,
        completed=completed[-200:],
        streak_days=streak,
        last_completed_date=last_completed,
        exported_at=str(data.get("exported_at") or "") or None,
    )


def _bounded_int(value: Any, minimum: int, maximum: int, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InputParseError(f"{label}必须是整数。")
    if not minimum <= value <= maximum:
        raise InputParseError(f"{label}超出允许范围。")
    return value


def _string_list(value: Any, maximum: int, label: str) -> list[str]:
    if not isinstance(value, list):
        raise InputParseError(f"{label}必须是列表。")
    if len(value) > maximum:
        raise InputParseError(f"{label}数量过多。")
    result = []
    for item in value:
        if not isinstance(item, str) or len(item) > 120:
            raise InputParseError(f"{label}包含无效条目。")
        result.append(item)
    return list(dict.fromkeys(result))
