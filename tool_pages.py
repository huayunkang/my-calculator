"""Additional calculator pages kept separate from the main Streamlit entrypoint."""

from __future__ import annotations

import base64
import math
import re
from datetime import date
from statistics import NormalDist

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
import sympy as sp

from advanced_tools import (
    bitwise_operation,
    checkout_total,
    circle_from_three_points,
    compound_interest,
    coordinate_line,
    integer_representation,
    loan_payment,
    polynomial_analysis,
    simple_interest,
    solve_inequality,
    solve_triangle_asa,
    solve_triangle_sas,
    solve_triangle_sss,
    unicode_details,
)
from engagement_core import (
    BADGES,
    ProgressSnapshot,
    apply_challenge_result,
    default_progress,
    export_progress,
    generate_challenges,
    grade_challenge,
    import_progress,
)
from extended_tools import (
    amount_from_mass,
    annual_subscription_cost,
    base64_transform,
    budget_split,
    color_convert,
    compare_unit_prices,
    conic_analysis,
    countdown_days,
    dilution,
    expressions_equivalent,
    fuel_cost,
    gradient,
    hash_digest,
    implicit_derivative,
    installment_cost,
    json_format,
    limit_value,
    mass_fraction,
    molar_mass,
    molarity,
    regex_matches,
    saving_goal,
    taylor_series,
    trig_simplify,
    url_transform,
)
from beginner_tools import (
    MATH_CONSTANTS,
    common_denominator,
    date_difference,
    geometry_value,
    parse_fraction,
    percentage_change,
    percentage_value,
    scientific_notation,
    solve_quadratic,
)
from calculator_core import (
    InputParseError,
    parse_math_expr,
    parse_numeric,
    repair_math_input,
    user_error_message,
)
from physics_core import (
    PhysicsCalculationError,
    calculate_physics,
    categories,
    tools_for_category,
)
from ui_components import (
    add_calculation_history,
    format_quantity,
    render_formula_input,
    render_quantity_input,
)
from units_core import UNIT_CATEGORIES, convert_value, unit_names


X = sp.Symbol("x", real=True)
Y = sp.Symbol("y", real=True)
Z = sp.Symbol("z", real=True)


def _style_plot(dark_mode: bool):
    plt.style.use("dark_background" if dark_mode else "default")


def _beginner_intro(message: str) -> None:
    if st.session_state.get("beginner_mode", True):
        st.info(message, icon="🧭")


def _result_card(title: str, message: str, xp: int = 0, badges: list[str] | None = None) -> None:
    badge_text = ""
    if badges:
        badge_names = "、".join(BADGES[key][0] for key in badges if key in BADGES)
        badge_text = f"<p><strong>解锁徽章：</strong>{badge_names}</p>"
    st.markdown(
        f"""
        <div style="border:1px solid rgba(128,128,128,.25);border-radius:14px;
        padding:1rem;margin:.75rem 0;background:rgba(255,255,255,.16);">
        <h4 style="margin:.1rem 0 .45rem 0;">{title}</h4>
        <p>{message}</p>
        <p><strong>本次获得经验：</strong>{xp}</p>
        {badge_text}
        <p style="opacity:.8;">下一关推荐：去任务中心继续随机练习，或者把本题载入对应工具复盘。</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _progress_from_state() -> ProgressSnapshot:
    current = st.session_state.get("challenge_progress")
    if isinstance(current, ProgressSnapshot):
        return current
    if isinstance(current, dict):
        try:
            return ProgressSnapshot(**current)
        except TypeError:
            pass
    progress = default_progress()
    st.session_state.challenge_progress = progress
    return progress


def _save_progress(progress: ProgressSnapshot) -> None:
    st.session_state.challenge_progress = progress


def render_challenge_center() -> None:
    st.markdown("### 🎮 任务中心")
    _beginner_intro("挑战只是辅助练习，不会影响计算器结果。进度只在当前会话中保存，想留存就导出 JSON。")
    progress = _progress_from_state()
    metrics = st.columns(4)
    metrics[0].metric("等级", f"Lv.{progress.level}")
    metrics[1].metric("经验", progress.xp)
    metrics[2].metric("徽章", len(progress.badges))
    metrics[3].metric("连续天数", progress.streak_days)

    with st.expander("进度导入 / 导出"):
        exported = export_progress(progress)
        st.download_button(
            "下载进度 JSON",
            data=exported,
            file_name="calculator_progress.json",
            mime="application/json",
            use_container_width=True,
        )
        uploaded = st.file_uploader("上传进度 JSON", type=["json"], key="progress_upload")
        if uploaded is not None:
            try:
                restored = import_progress(uploaded.getvalue().decode("utf-8"))
                _save_progress(restored)
                st.success("进度已恢复。")
                st.rerun()
            except (UnicodeDecodeError, InputParseError) as error:
                st.error(str(error))

    badges = [BADGES[key] for key in progress.badges if key in BADGES]
    if badges:
        st.write("已解锁徽章")
        st.write(" · ".join(f"**{name}**（{desc}）" for name, desc in badges))
    else:
        st.caption("还没有徽章。完成第一个挑战就会解锁。")

    challenges = generate_challenges()
    mode = st.radio("挑战模式", ("每日挑战", "随机练习"), horizontal=True)
    if mode == "随机练习":
        index = st.number_input("题号", min_value=1, max_value=len(challenges), value=1, step=1) - 1
        challenge = challenges[int(index)]
    else:
        challenge = challenges[date.today().toordinal() % len(challenges)]

    st.info(f"【{challenge.category}】{challenge.prompt}")
    answer = st.text_input("你的答案", challenge.example, key=f"challenge_answer_{challenge.id}")
    hint_col, grade_col = st.columns(2)
    if hint_col.button("查看提示", key=f"challenge_hint_{challenge.id}", use_container_width=True):
        st.info(challenge.hint or "这题没有额外提示。")
    if grade_col.button("提交答案", key=f"challenge_submit_{challenge.id}", use_container_width=True, type="primary"):
        grade = grade_challenge(answer, challenge)
        if grade.correct:
            updated, unlocked = apply_challenge_result(progress, challenge, grade)
            _save_progress(updated)
            _result_card("挑战完成", grade.message, grade.earned_xp, unlocked)
        elif grade.status == "skipped":
            st.warning(grade.message)
        else:
            st.error(grade.message)
    st.caption(f"目标工具：{challenge.target_tool}，标准答案用于本地评分，不会上传。")


def render_function_analysis(dark_mode: bool) -> None:
    st.markdown("### 📈 函数分析实验室")
    _beginner_intro("输入一个关于 x 的函数，可以一次看到图像、导数、零点、驻点和指定位置的切线。")
    expression_text = render_formula_input(
        "函数 f(x)",
        key="function_analysis_expr",
        default="x^3 - 3x",
        allowed_symbols={"x": X},
        examples=("x^3 - 3*x", "sin(x)", "exp(-x^2)", "1/(x-1)"),
        extra_tokens=(("x", "x"), ("exp", "exp(")),
    )
    range_left, range_right, tangent_col = st.columns(3)
    start = range_left.number_input("绘图区间起点", value=-5.0)
    end = range_right.number_input("绘图区间终点", value=5.0)
    tangent_x = tangent_col.number_input("切点 x₀", value=1.0)

    if st.button("分析函数", key="analyze_function"):
        try:
            if start >= end:
                raise InputParseError("绘图区间起点必须小于终点。")
            function = parse_math_expr(expression_text, {"x": X})
            derivative = sp.simplify(sp.diff(function, X))
            antiderivative = sp.integrate(function, X)
            zeros = sp.solve(sp.Eq(function, 0), X)
            critical_points = sp.solve(sp.Eq(derivative, 0), X)
            try:
                domain = sp.calculus.util.continuous_domain(function, X, sp.S.Reals)
            except (NotImplementedError, ValueError):
                domain = "无法自动判定"

            tangent_value = sp.simplify(function.subs(X, tangent_x))
            tangent_slope = sp.simplify(derivative.subs(X, tangent_x))
            tangent = sp.expand(tangent_slope * (X - tangent_x) + tangent_value)

            st.success("分析完成")
            result_cols = st.columns(3)
            result_cols[0].metric("实数零点数量", len([z for z in zeros if z.is_real is not False]))
            result_cols[1].metric("驻点数量", len(critical_points))
            result_cols[2].metric("切线斜率", f"{float(sp.N(tangent_slope)):.6g}")
            st.latex(f"f'(x)={sp.latex(derivative)}")
            st.latex(f"F(x)={sp.latex(antiderivative)}+C")
            st.latex(f"y_{{tangent}}={sp.latex(tangent)}")
            st.write("**连续定义域：**", domain)
            st.write("**零点：**", zeros or "未找到解析零点")
            st.write("**驻点：**", critical_points or "未找到解析驻点")

            values = np.linspace(start, end, 800)
            function_np = sp.lambdify(X, function, "numpy")
            derivative_np = sp.lambdify(X, derivative, "numpy")
            with np.errstate(all="ignore"):
                y_values = np.asarray(function_np(values), dtype=float)
                dy_values = np.asarray(derivative_np(values), dtype=float)
            if y_values.ndim == 0:
                y_values = np.full_like(values, float(y_values))
            if dy_values.ndim == 0:
                dy_values = np.full_like(values, float(dy_values))
            y_values[~np.isfinite(y_values)] = np.nan
            dy_values[~np.isfinite(dy_values)] = np.nan

            _style_plot(dark_mode)
            fig, ax = plt.subplots(figsize=(8, 4.5))
            ax.plot(values, y_values, label="f(x)", linewidth=2)
            ax.plot(values, dy_values, label="f'(x)", linestyle="--")
            tangent_np = sp.lambdify(X, tangent, "numpy")
            tangent_values = np.asarray(tangent_np(values), dtype=float)
            if tangent_values.ndim == 0:
                tangent_values = np.full_like(values, float(tangent_values))
            ax.plot(values, tangent_values, label="切线", alpha=0.75)
            ax.axhline(0, color="gray", linewidth=1)
            ax.axvline(0, color="gray", linewidth=1)
            ax.set_xlim(start, end)
            ax.grid(alpha=0.25)
            ax.legend()
            st.pyplot(fig)
            plt.close(fig)
            add_calculation_history(
                "函数分析",
                expression_text,
                f"f'(x)={derivative}",
                input_key="function_analysis_expr",
            )
        except Exception as error:
            st.error(user_error_message(error, "函数分析失败，请检查表达式和绘图区间。"))


def _parse_number_list(text: str) -> np.ndarray:
    entries = [entry for entry in re.split(r"[\s,，;；]+", text.strip()) if entry]
    if not entries:
        raise InputParseError("请输入至少一个数值。")
    return np.array([parse_numeric(entry) for entry in entries], dtype=float)


def render_statistics_probability(dark_mode: bool) -> None:
    st.markdown("### 📊 统计与概率")
    _beginner_intro("先选择任务，再按示例输入数据。数据之间可以使用空格、英文逗号或中文逗号。")
    mode = st.selectbox("选择工具", ["描述统计", "线性回归", "排列组合", "二项分布", "正态分布"])

    if mode == "描述统计":
        text = st.text_area("输入数据（逗号、空格或换行分隔）", "1, 2, 2, 3, 4, 5, 8")
        if st.button("计算统计量"):
            try:
                data = _parse_number_list(text)
                unique, counts = np.unique(data, return_counts=True)
                modes = unique[counts == counts.max()]
                q1, median, q3 = np.percentile(data, [25, 50, 75])
                metrics = st.columns(4)
                metrics[0].metric("样本数", len(data))
                metrics[1].metric("均值", f"{np.mean(data):.6g}")
                metrics[2].metric("中位数", f"{median:.6g}")
                metrics[3].metric("标准差", f"{np.std(data, ddof=1) if len(data)>1 else 0:.6g}")
                st.write(f"众数：{', '.join(f'{v:g}' for v in modes)}")
                st.write(f"方差：{np.var(data, ddof=1) if len(data)>1 else 0:.6g}")
                st.write(f"四分位数：Q1={q1:.6g}，Q2={median:.6g}，Q3={q3:.6g}")
                _style_plot(dark_mode)
                fig, axes = plt.subplots(1, 2, figsize=(9, 3.5))
                axes[0].hist(data, bins="auto", alpha=0.8)
                axes[0].set_title("直方图")
                axes[1].boxplot(data, vert=True)
                axes[1].set_title("箱线图")
                st.pyplot(fig)
                plt.close(fig)
                add_calculation_history("描述统计", text, f"均值={np.mean(data):.6g}")
            except Exception as error:
                st.error(user_error_message(error, "数据解析失败。"))

    elif mode == "线性回归":
        c1, c2 = st.columns(2)
        x_text = c1.text_area("X 数据", "1,2,3,4,5")
        y_text = c2.text_area("Y 数据", "2.1,4.2,5.9,8.2,10.1")
        if st.button("拟合直线"):
            try:
                xs, ys = _parse_number_list(x_text), _parse_number_list(y_text)
                if len(xs) != len(ys) or len(xs) < 2:
                    raise InputParseError("X、Y 数据必须等长且至少有两个点。")
                slope, intercept = np.polyfit(xs, ys, 1)
                correlation = np.corrcoef(xs, ys)[0, 1]
                st.latex(f"y={slope:.6g}x+({intercept:.6g})")
                st.metric("决定系数 R²", f"{correlation**2:.6f}")
                _style_plot(dark_mode)
                fig, ax = plt.subplots(figsize=(7, 4))
                ax.scatter(xs, ys, label="数据")
                line_x = np.linspace(xs.min(), xs.max(), 100)
                ax.plot(line_x, slope * line_x + intercept, label="回归线")
                ax.grid(alpha=0.25)
                ax.legend()
                st.pyplot(fig)
                plt.close(fig)
            except Exception as error:
                st.error(user_error_message(error, "线性回归失败。"))

    elif mode == "排列组合":
        c1, c2 = st.columns(2)
        n_value = c1.number_input("n", min_value=0, value=10, step=1)
        r_value = c2.number_input("r", min_value=0, value=3, step=1)
        if r_value <= n_value:
            permutation = math.factorial(n_value) // math.factorial(n_value - r_value)
            combination = math.comb(n_value, r_value)
            st.latex(f"P({n_value},{r_value})={permutation}")
            st.latex(f"C({n_value},{r_value})={combination}")
        else:
            st.warning("r 不能大于 n。")

    elif mode == "二项分布":
        c1, c2, c3 = st.columns(3)
        trials = c1.number_input("试验次数 n", min_value=1, value=10, step=1)
        probability = c2.number_input("成功概率 p", min_value=0.0, max_value=1.0, value=0.5)
        successes = c3.number_input("成功次数 k", min_value=0, value=5, step=1)
        if successes <= trials:
            exact = math.comb(trials, successes) * probability**successes * (1-probability)**(trials-successes)
            st.latex(rf"P(X={successes})={exact:.8g}")
            st.write(f"期望：{trials*probability:.6g}，方差：{trials*probability*(1-probability):.6g}")
        else:
            st.warning("k 不能大于 n。")

    else:
        c1, c2, c3 = st.columns(3)
        mean = c1.number_input("均值 μ", value=0.0)
        std = c2.number_input("标准差 σ", min_value=1e-12, value=1.0)
        value = c3.number_input("上界 x", value=1.96)
        distribution = NormalDist(mean, std)
        probability = distribution.cdf(value)
        st.latex(rf"P(X\le {value:g})={probability:.8g}")
        st.write(f"右尾概率：{1-probability:.8g}")


def _parse_complex(text: str) -> complex:
    normalized = text.replace("j", "I").replace("i", "I")
    repaired = repair_math_input(normalized, {}).repaired
    expression = parse_math_expr(repaired, {}, numeric_only=True)
    return complex(expression.evalf())


def render_complex_calculator(dark_mode: bool) -> None:
    st.markdown("### 🌀 复数计算")
    _beginner_intro("复数可以写成 3+4i。这里能完成四则运算、求模、辐角、共轭和复数根。")
    c1, c2 = st.columns(2)
    a_text = c1.text_input("复数 A", "3+4i")
    b_text = c2.text_input("复数 B", "1-2i")
    operation = st.selectbox("运算", ["A+B", "A-B", "A×B", "A÷B", "分析 A", "A 的 n 次根"])
    root_n = st.number_input("根次数 n", min_value=1, value=3, step=1) if "n 次根" in operation else 1
    if st.button("计算复数"):
        try:
            a, b = _parse_complex(a_text), _parse_complex(b_text)
            if operation == "A+B":
                results = [a + b]
            elif operation == "A-B":
                results = [a - b]
            elif operation == "A×B":
                results = [a * b]
            elif operation == "A÷B":
                if b == 0:
                    raise InputParseError("除数 B 不能为 0。")
                results = [a / b]
            elif operation == "A 的 n 次根":
                radius, angle = abs(a), math.atan2(a.imag, a.real)
                results = [
                    radius ** (1 / root_n) * np.exp(1j * (angle + 2 * math.pi * k) / root_n)
                    for k in range(root_n)
                ]
            else:
                results = [a]

            for index, value in enumerate(results, start=1):
                label = f"结果 {index}" if len(results) > 1 else "结果"
                st.write(f"**{label}：** `{value.real:.8g} {value.imag:+.8g}i`")
                st.write(f"模：`{abs(value):.8g}`，辐角：`{math.degrees(math.atan2(value.imag, value.real)):.8g}°`")
                st.latex(
                    rf"{abs(value):.6g}\left(\cos({math.atan2(value.imag,value.real):.6g})"
                    rf"+i\sin({math.atan2(value.imag,value.real):.6g})\right)"
                )
            st.write(f"A 的共轭：`{a.conjugate().real:.8g} {a.conjugate().imag:+.8g}i`")
            _style_plot(dark_mode)
            fig, ax = plt.subplots(figsize=(5, 5))
            for index, value in enumerate(results):
                ax.arrow(0, 0, value.real, value.imag, head_width=max(abs(value)*0.04, 0.05), length_includes_head=True)
                ax.text(value.real, value.imag, f" z{index+1}")
            ax.axhline(0, color="gray")
            ax.axvline(0, color="gray")
            ax.set_aspect("equal", adjustable="datalim")
            ax.grid(alpha=0.25)
            ax.set_xlabel("实部")
            ax.set_ylabel("虚部")
            st.pyplot(fig)
            plt.close(fig)
            add_calculation_history("复数", f"{operation}: {a_text}, {b_text}", str(results[0]))
        except Exception as error:
            st.error(user_error_message(error, "复数格式错误，请使用 3+4i 这类格式。"))


def render_unit_converter() -> None:
    st.markdown("### 🔁 单位换算")
    _beginner_intro("选择物理量、原单位和目标单位，结果会自动按统一的国际单位换算。")
    category = st.selectbox("物理量", tuple(UNIT_CATEGORIES))
    units = unit_names(category)
    c1, c2, c3 = st.columns([2, 1, 1])
    value = c1.number_input("数值", value=1.0)
    from_unit = c2.selectbox("从", units, key="unit_from")
    to_unit = c3.selectbox("换算到", units, index=min(1, len(units)-1), key="unit_to")
    result = convert_value(value, category, from_unit, to_unit)
    st.metric("换算结果", f"{result:.12g} {to_unit}")
    st.latex(rf"{value:g}\ {from_unit}={result:.12g}\ {to_unit}")
    if st.button("保存本次换算"):
        add_calculation_history("单位换算", f"{value:g} {from_unit}", f"{result:.8g} {to_unit}")
        st.success("已加入最近计算。")


def render_physics_toolbox(dark_mode: bool) -> None:
    st.markdown("### 🧪 实用物理工具箱")
    _beginner_intro("先选物理分类和公式，再输入带单位的已知量。计算器会展示公式代入步骤。")
    category = st.selectbox("物理分类", categories(), key="physics_tool_category")
    tools = tools_for_category(category)
    tool = st.selectbox("计算工具", tools, format_func=lambda item: item.name, key="physics_tool")
    st.info(tool.description or f"公式：${tool.formula}$")
    st.latex(tool.formula)

    values_si: dict[str, float] = {}
    input_units: dict[str, str] = {}
    for input_spec in tool.inputs:
        value_si, selected_unit = render_quantity_input(
            input_spec.label,
            key=f"physics_{tool.name}_{input_spec.key}",
            default=input_spec.default,
            quantity=input_spec.quantity,
            default_unit=input_spec.unit,
        )
        values_si[input_spec.key] = value_si
        input_units[input_spec.key] = selected_unit

    if st.button("计算并显示步骤", key=f"calculate_{tool.name}"):
        try:
            results = calculate_physics(tool, values_si)
            st.success("计算完成")
            with st.expander("公式代入步骤", expanded=True):
                st.latex(tool.formula)
                values_text = ", ".join(
                    f"{item.label}={values_si[item.key]:.8g} {item.unit}"
                    for item in tool.inputs
                )
                st.write("统一换算为 SI 后：", values_text)

            result_strings = []
            for index, result in enumerate(results):
                if result.quantity:
                    output_units = unit_names(result.quantity)
                    default_index = output_units.index(result.unit) if result.unit in output_units else 0
                    output_unit = st.selectbox(
                        f"{result.label}输出单位",
                        output_units,
                        index=default_index,
                        key=f"output_{tool.name}_{index}",
                    )
                    display_value = format_quantity(result.value_si, result.quantity, output_unit)
                else:
                    output_unit = result.unit
                    display_value = result.value_si
                st.metric(result.label, f"{display_value:.10g} {output_unit}")
                result_strings.append(f"{result.label}={display_value:.6g}{output_unit}")

            if tool.plot_input and results:
                base_value = values_si[tool.plot_input]
                if base_value != 0:
                    x_values = np.linspace(base_value * 0.5, base_value * 1.5, 100)
                else:
                    x_values = np.linspace(0, 1, 100)
                y_values = []
                for x_value in x_values:
                    sample = dict(values_si)
                    sample[tool.plot_input] = x_value
                    try:
                        y_values.append(calculate_physics(tool, sample)[0].value_si)
                    except (PhysicsCalculationError, ValueError, ZeroDivisionError):
                        y_values.append(np.nan)
                _style_plot(dark_mode)
                fig, ax = plt.subplots(figsize=(7, 3.8))
                ax.plot(x_values, y_values)
                ax.scatter([base_value], [results[0].value_si], zorder=3)
                ax.set_xlabel(next(item.label for item in tool.inputs if item.key == tool.plot_input))
                ax.set_ylabel(results[0].label)
                ax.grid(alpha=0.25)
                st.pyplot(fig)
                plt.close(fig)

            add_calculation_history(
                f"物理-{tool.name}",
                ", ".join(f"{key}={value:.5g}" for key, value in values_si.items()),
                "；".join(result_strings),
            )
        except (PhysicsCalculationError, InputParseError, ValueError, ZeroDivisionError) as error:
            st.error(str(error))


def render_beginner_toolkit() -> None:
    st.markdown("### 🧰 新手实用工具")
    _beginner_intro("这里集中放置生活计算和中学数学工具。选择任务后，只需填写当前出现的输入框。")
    tool = st.selectbox(
        "我想计算",
        (
            "分数化简与通分",
            "比例与百分比",
            "二次方程",
            "平面与立体几何",
            "科学计数法",
            "常数查询",
            "日期时间差",
        ),
        key="beginner_tool_choice",
    )

    if tool == "分数化简与通分":
        operation = st.radio("选择操作", ("化简一个分数", "多个分数通分"), horizontal=True)
        if operation == "化简一个分数":
            text = st.text_input("分数", "18/24", help="可以使用中文或英文斜杠输入。")
            if st.button("化简分数", key="simplify_fraction"):
                try:
                    result = parse_fraction(text)
                    st.success(f"最简分数：{result.numerator}/{result.denominator}")
                    st.latex(
                        rf"{text}=\frac{{{result.numerator}}}{{{result.denominator}}}"
                    )
                    add_calculation_history("分数化简", text, str(result))
                except InputParseError as error:
                    st.error(str(error))
        else:
            text = st.text_input("输入多个分数", "1/2，2/3，5/6")
            if st.button("开始通分", key="common_denominator"):
                try:
                    fractions, denominator, numerators = common_denominator(text)
                    converted = [
                        f"{numerator}/{denominator}" for numerator in numerators
                    ]
                    st.success("通分结果：" + "，".join(converted))
                    st.write("原分数：", "，".join(str(item) for item in fractions))
                    add_calculation_history("分数通分", text, "，".join(converted))
                except InputParseError as error:
                    st.error(str(error))

    elif tool == "比例与百分比":
        operation = st.radio(
            "选择问题",
            ("求一个数的百分比", "计算增长或下降百分比"),
            horizontal=True,
        )
        first, second = st.columns(2)
        if operation == "求一个数的百分比":
            base = first.number_input("原数值", value=200.0)
            percent = second.number_input("百分比 (%)", value=15.0)
            result = percentage_value(base, percent)
            st.metric("结果", f"{result:.10g}")
            st.caption(f"{base:g} × {percent:g}% = {result:g}")
        else:
            original = first.number_input("原数值", value=80.0)
            current = second.number_input("新数值", value=100.0)
            try:
                change = percentage_change(original, current)
                direction = "增长" if change >= 0 else "下降"
                st.metric(f"{direction}百分比", f"{abs(change):.6g}%")
            except InputParseError as error:
                st.error(str(error))

    elif tool == "二次方程":
        _beginner_intro("对应方程 ax²+bx+c=0。先计算判别式 Δ=b²-4ac，再代入求根公式。")
        col_a, col_b, col_c = st.columns(3)
        a = col_a.number_input("a", value=1.0)
        b = col_b.number_input("b", value=-5.0)
        c = col_c.number_input("c", value=6.0)
        if st.button("求解二次方程", key="solve_quadratic"):
            try:
                discriminant, roots = solve_quadratic(a, b, c)
                st.latex(rf"{a:g}x^2+({b:g})x+({c:g})=0")
                st.latex(rf"\Delta=b^2-4ac={sp.latex(discriminant)}")
                st.latex(
                    rf"x=\frac{{-b\pm\sqrt{{\Delta}}}}{{2a}}"
                    rf"\Rightarrow x_1={sp.latex(roots[0])},\ x_2={sp.latex(roots[1])}"
                )
                add_calculation_history(
                    "二次方程",
                    f"{a}x²+{b}x+{c}=0",
                    str(roots),
                )
            except InputParseError as error:
                st.error(str(error))

    elif tool == "平面与立体几何":
        shape = st.selectbox(
            "选择图形",
            ("矩形面积", "三角形面积", "圆面积", "长方体体积", "圆柱体积", "球体积"),
        )
        values: dict[str, float] = {}
        if shape in {"矩形面积", "长方体体积"}:
            values["length"] = st.number_input("长度 (m)", min_value=0.0, value=5.0)
            values["width"] = st.number_input("宽度 (m)", min_value=0.0, value=3.0)
        if shape == "三角形面积":
            values["base"] = st.number_input("底边 (m)", min_value=0.0, value=5.0)
        if shape in {"三角形面积", "长方体体积", "圆柱体积"}:
            values["height"] = st.number_input("高度 (m)", min_value=0.0, value=2.0)
        if shape in {"圆面积", "圆柱体积", "球体积"}:
            values["radius"] = st.number_input("半径 (m)", min_value=0.0, value=2.0)
        label, result, unit = geometry_value(shape, values)
        st.metric(label, f"{result:.10g} {unit}")

    elif tool == "科学计数法":
        text = st.text_input("输入数值", "0.0000123")
        if st.button("转换科学计数法", key="scientific_notation"):
            try:
                coefficient, exponent, notation = scientific_notation(text)
                st.latex(rf"{coefficient:.10g}\times10^{{{exponent}}}")
                st.code(notation)
            except InputParseError as error:
                st.error(str(error))

    elif tool == "常数查询":
        name = st.selectbox("选择常数", tuple(MATH_CONSTANTS))
        value, description = MATH_CONSTANTS[name]
        st.metric(name, f"{sp.N(value, 12)}")
        st.info(description)
        st.latex(sp.latex(value))

    else:
        today = date.today()
        first, second = st.columns(2)
        start = first.date_input("开始日期", value=today, key="date_start")
        end = second.date_input("结束日期", value=today, key="date_end")
        days, whole_weeks = date_difference(start, end)
        st.metric("相差天数", f"{abs(days)} 天")
        st.caption(f"约为 {whole_weeks} 个完整星期；方向：{'之后' if days >= 0 else '之前'}。")


def _render_triangle_result(result) -> None:
    metrics = st.columns(4)
    metrics[0].metric("边 a", f"{result.a:.8g}")
    metrics[1].metric("边 b", f"{result.b:.8g}")
    metrics[2].metric("边 c", f"{result.c:.8g}")
    metrics[3].metric("面积", f"{result.area:.8g}")
    st.latex(
        rf"A={result.angle_a:.6g}^\circ,\quad "
        rf"B={result.angle_b:.6g}^\circ,\quad "
        rf"C={result.angle_c:.6g}^\circ"
    )
    st.caption(f"周长：{result.perimeter:.8g}")


def render_school_math_tools(dark_mode: bool) -> None:
    st.markdown("### 📐 中学数学应用")
    _beginner_intro("选择题型后按提示填写。结果会同时给出符号形式、步骤或图形解释。")
    tool = st.selectbox(
        "选择工具",
        ("一元不等式", "多项式工具", "三角形求解", "坐标几何"),
        key="school_math_mode",
    )

    if tool == "一元不等式":
        text = st.text_input(
            "输入关于 x 的不等式",
            "2x + 1 <= 5",
            key="inequality_input",
            help="支持 <、>、<=、>=，中文的 ≤ 和 ≥ 也可以。",
        )
        if st.button("求解并画数轴", key="solve_inequality"):
            try:
                relation, solution = solve_inequality(text)
                st.latex(sp.latex(relation))
                st.success(f"解集：{solution}")
                st.latex(sp.latex(solution))
                _style_plot(dark_mode)
                fig, ax = plt.subplots(figsize=(8, 1.8))
                ax.axhline(0, color="gray", linewidth=1)
                ax.set_yticks([])
                ax.set_xlabel("x")
                if isinstance(solution, sp.Interval):
                    left = -10 if solution.start == -sp.oo else float(solution.start)
                    right = 10 if solution.end == sp.oo else float(solution.end)
                    ax.plot([left, right], [0, 0], linewidth=6)
                    if solution.start != -sp.oo:
                        ax.scatter(
                            [left],
                            [0],
                            s=70,
                            facecolors="none" if solution.left_open else None,
                            edgecolors="C0",
                            zorder=3,
                        )
                    if solution.end != sp.oo:
                        ax.scatter(
                            [right],
                            [0],
                            s=70,
                            facecolors="none" if solution.right_open else None,
                            edgecolors="C0",
                            zorder=3,
                        )
                    span = max(2, right - left)
                    ax.set_xlim(left - span * .15, right + span * .15)
                else:
                    ax.text(.5, .6, str(solution), ha="center", transform=ax.transAxes)
                    ax.set_xlim(-5, 5)
                st.pyplot(fig)
                plt.close(fig)
                add_calculation_history("一元不等式", text, str(solution))
            except Exception as error:
                st.error(user_error_message(error, "不等式求解失败，请检查变量和不等号。"))

    elif tool == "多项式工具":
        expression = render_formula_input(
            "多项式",
            key="polynomial_expression",
            default="x^3 - x",
            allowed_symbols={"x": X},
            examples=("x^3-x", "x^2-5*x+6", "2*x^3+3*x^2-x-1"),
            extra_tokens=(("x", "x"),),
        )
        divisor = st.text_input("除式（可留空）", "x-1", key="polynomial_divisor")
        if st.button("展开、因式分解并做除法", key="analyze_polynomial"):
            try:
                result = polynomial_analysis(expression, divisor=divisor)
                st.write("展开式")
                st.latex(sp.latex(result["expanded"]))
                st.write("因式分解")
                st.latex(sp.latex(result["factored"]))
                if "quotient" in result:
                    st.latex(
                        rf"\text{{商}}={sp.latex(result['quotient'])},\quad"
                        rf"\text{{余数}}={sp.latex(result['remainder'])}"
                    )
                add_calculation_history("多项式", expression, str(result["factored"]))
            except Exception as error:
                st.error(user_error_message(error, "多项式计算失败。"))

    elif tool == "三角形求解":
        mode = st.radio(
            "已知条件",
            ("三边 SSS", "两边及夹角 SAS", "两角及夹边 ASA"),
            horizontal=True,
        )
        try:
            if mode == "三边 SSS":
                c1, c2, c3 = st.columns(3)
                a = c1.number_input("边 a", min_value=0.0, value=3.0)
                b = c2.number_input("边 b", min_value=0.0, value=4.0)
                c = c3.number_input("边 c", min_value=0.0, value=5.0)
                result = solve_triangle_sss(a, b, c)
            elif mode == "两边及夹角 SAS":
                c1, c2, c3 = st.columns(3)
                a = c1.number_input("边 a", min_value=0.0, value=3.0, key="sas_a")
                b = c2.number_input("边 b", min_value=0.0, value=4.0, key="sas_b")
                angle = c3.number_input("夹角 C (°)", value=90.0)
                result = solve_triangle_sas(a, b, angle)
            else:
                c1, c2, c3 = st.columns(3)
                angle_a = c1.number_input("角 A (°)", value=30.0)
                angle_b = c2.number_input("角 B (°)", value=60.0)
                side_c = c3.number_input("夹边 c", min_value=0.0, value=10.0)
                result = solve_triangle_asa(angle_a, angle_b, side_c)
            _render_triangle_result(result)
        except InputParseError as error:
            st.error(str(error))

    else:
        mode = st.radio("选择任务", ("两点距离与直线", "三点确定圆"), horizontal=True)
        if mode == "两点距离与直线":
            c1, c2, c3, c4 = st.columns(4)
            x1 = c1.number_input("x₁", value=0.0)
            y1 = c2.number_input("y₁", value=0.0)
            x2 = c3.number_input("x₂", value=3.0)
            y2 = c4.number_input("y₂", value=4.0)
            try:
                line = coordinate_line(x1, y1, x2, y2)
                st.metric("两点距离", f"{line['distance']:.10g}")
                st.write(f"中点：{line['midpoint']}")
                st.latex(
                    rf"{line['a']:.8g}x+({line['b']:.8g})y+({line['c']:.8g})=0"
                )
                st.caption("斜率：" + ("不存在（竖直线）" if line["slope"] is None else f"{line['slope']:.8g}"))
            except InputParseError as error:
                st.error(str(error))
        else:
            columns = st.columns(6)
            values = [
                columns[0].number_input("x₁", value=1.0, key="circle_x1"),
                columns[1].number_input("y₁", value=0.0, key="circle_y1"),
                columns[2].number_input("x₂", value=0.0, key="circle_x2"),
                columns[3].number_input("y₂", value=1.0, key="circle_y2"),
                columns[4].number_input("x₃", value=-1.0, key="circle_x3"),
                columns[5].number_input("y₃", value=0.0, key="circle_y3"),
            ]
            try:
                h, k, radius = circle_from_three_points(
                    (values[0], values[1]),
                    (values[2], values[3]),
                    (values[4], values[5]),
                )
                st.latex(
                    rf"(x-({h:.8g}))^2+(y-({k:.8g}))^2={radius**2:.8g}"
                )
                st.caption(f"圆心：({h:.8g}, {k:.8g})，半径：{radius:.8g}")
            except InputParseError as error:
                st.error(str(error))


def render_finance_tools() -> None:
    st.markdown("### 💰 生活金融计算")
    _beginner_intro("利率统一按年利率百分数填写，例如 4.2 表示 4.2%。结果仅供估算。")
    tool = st.selectbox(
        "选择工具",
        ("单利与复利", "贷款月供", "折扣税费与分摊"),
        key="finance_mode",
    )

    if tool == "单利与复利":
        c1, c2, c3 = st.columns(3)
        principal = c1.number_input("本金", min_value=0.0, value=10000.0)
        rate = c2.number_input("年利率 (%)", min_value=0.0, value=3.0)
        years = c3.number_input("年数", min_value=0.0, value=5.0)
        frequency = st.selectbox(
            "复利频率",
            (1, 2, 4, 12, 365),
            format_func=lambda value: {
                1: "每年",
                2: "每半年",
                4: "每季度",
                12: "每月",
                365: "每天",
            }[value],
        )
        simple_gain, simple_total = simple_interest(principal, rate, years)
        compound_gain, compound_total = compound_interest(
            principal,
            rate,
            years,
            frequency,
        )
        metrics = st.columns(4)
        metrics[0].metric("单利利息", f"{simple_gain:,.2f}")
        metrics[1].metric("单利本息", f"{simple_total:,.2f}")
        metrics[2].metric("复利收益", f"{compound_gain:,.2f}")
        metrics[3].metric("复利本息", f"{compound_total:,.2f}")
        st.latex(r"A=P(1+\frac{r}{n})^{nt}")

    elif tool == "贷款月供":
        c1, c2, c3 = st.columns(3)
        principal = c1.number_input("贷款金额", min_value=1.0, value=500000.0)
        rate = c2.number_input("年利率 (%)", min_value=0.0, value=4.2)
        years = c3.number_input("贷款年数", min_value=0.1, value=20.0)
        try:
            result = loan_payment(principal, rate, years)
            metrics = st.columns(3)
            metrics[0].metric("每月还款", f"{result.monthly_payment:,.2f}")
            metrics[1].metric("总还款", f"{result.total_payment:,.2f}")
            metrics[2].metric("总利息", f"{result.total_interest:,.2f}")
            with st.expander("查看前 12 个月还款表"):
                rows = [
                    {
                        "月份": month,
                        "偿还本金": round(principal_paid, 2),
                        "支付利息": round(interest, 2),
                        "剩余本金": round(balance, 2),
                    }
                    for month, principal_paid, interest, balance in result.schedule[:12]
                ]
                st.dataframe(rows, use_container_width=True, hide_index=True)
        except InputParseError as error:
            st.error(str(error))

    else:
        c1, c2, c3 = st.columns(3)
        subtotal = c1.number_input("原价或账单金额", min_value=0.0, value=300.0)
        discount = c2.number_input("折扣 (%)", min_value=0.0, max_value=100.0, value=10.0)
        tax = c3.number_input("税率 (%)", min_value=0.0, value=5.0)
        c4, c5 = st.columns(2)
        tip = c4.number_input("小费 (%)", min_value=0.0, value=0.0)
        people = c5.number_input("分摊人数", min_value=1, value=2, step=1)
        result = checkout_total(
            subtotal,
            discount_percent=discount,
            tax_percent=tax,
            tip_percent=tip,
            people=people,
        )
        metrics = st.columns(4)
        metrics[0].metric("折后金额", f"{result['discounted']:,.2f}")
        metrics[1].metric("税费", f"{result['tax']:,.2f}")
        metrics[2].metric("总计", f"{result['total']:,.2f}")
        metrics[3].metric("每人", f"{result['per_person']:,.2f}")


def render_programmer_tools() -> None:
    st.markdown("### 💻 程序员计算工具")
    _beginner_intro("整数可直接输入十进制算式；补码工具会明确显示位宽和溢出结果。")
    tool = st.selectbox(
        "选择工具",
        ("进制转换", "位运算", "补码与溢出", "ASCII / Unicode"),
        key="programmer_mode",
    )

    if tool == "进制转换":
        text = st.text_input("整数或算式", "2^8-1", key="programmer_integer")
        try:
            value_expr = parse_math_expr(text, {}, numeric_only=True)
            if not value_expr.is_integer:
                raise InputParseError("请输入结果为整数的算式。")
            value = int(value_expr)
            columns = st.columns(4)
            columns[0].metric("十进制", str(value))
            columns[1].metric("二进制", bin(value))
            columns[2].metric("八进制", oct(value))
            columns[3].metric("十六进制", hex(value))
        except Exception as error:
            st.error(user_error_message(error, "无法转换该输入。"))

    elif tool == "位运算":
        c1, c2, c3 = st.columns(3)
        left = c1.number_input("左操作数", value=12, step=1)
        right = c2.number_input("右操作数 / 移位数", value=10, step=1)
        operation = c3.selectbox("运算", ("AND", "OR", "XOR", "左移", "右移"))
        try:
            result = bitwise_operation(int(left), int(right), operation)
            st.metric("结果", str(result))
            st.code(
                f"{int(left):b}\n{int(right):b}\n= {result:b}",
                language="text",
            )
        except InputParseError as error:
            st.error(str(error))

    elif tool == "补码与溢出":
        c1, c2 = st.columns(2)
        value = c1.number_input("整数", value=-1, step=1)
        bits = c2.selectbox("位宽", (8, 16, 32, 64))
        result = integer_representation(int(value), bits)
        if result.overflowed:
            st.warning(
                f"{result.original} 超出 {bits} 位有符号整数范围，"
                f"截断后解释为 {result.signed_value}。"
            )
        metrics = st.columns(3)
        metrics[0].metric("有符号值", str(result.signed_value))
        metrics[1].metric("无符号值", str(result.unsigned_value))
        metrics[2].metric("十六进制", "0x" + result.hexadecimal)
        st.code(" ".join(
            result.binary[index : index + 8]
            for index in range(0, len(result.binary), 8)
        ))

    else:
        text = st.text_input("输入字符", "A中🙂", key="unicode_query")
        try:
            st.dataframe(
                unicode_details(text),
                use_container_width=True,
                hide_index=True,
            )
        except InputParseError as error:
            st.error(str(error))


def render_learning_lab() -> None:
    st.markdown("### 🧠 学习实验室")
    _beginner_intro("这里放更偏学习探索的工具：极限、泰勒展开、隐函数求导、偏导和等价判断。")
    tool = st.selectbox(
        "选择工具",
        ("极限", "泰勒展开", "隐函数求导", "偏导 / 梯度", "表达式等价判断", "三角恒等式化简", "圆锥曲线分析"),
        key="learning_lab_mode",
    )
    try:
        if tool == "极限":
            expr = render_formula_input("表达式", key="limit_expr", default="sin(x)/x", allowed_symbols={"x": X}, examples=("sin(x)/x", "(1+1/x)^x", "1/x"))
            c1, c2 = st.columns(2)
            point = c1.text_input("趋近点", "0")
            direction = c2.selectbox("方向", ("双侧", "左极限", "右极限"))
            if st.button("计算极限", key="calc_limit"):
                result = limit_value(expr, "x", point, direction)
                st.latex(rf"\lim_{{x\to {point}}} {sp.latex(parse_math_expr(expr, {'x': X}))}={sp.latex(result)}")
                _result_card("极限完成", f"结果：{sp.sstr(result)}", 5)

        elif tool == "泰勒展开":
            expr = render_formula_input("函数", key="taylor_expr", default="sin(x)", allowed_symbols={"x": X}, examples=("sin(x)", "exp(x)", "log(1+x)"))
            c1, c2 = st.columns(2)
            center = c1.number_input("展开中心", value=0.0)
            order = c2.number_input("阶数", min_value=0, max_value=12, value=5, step=1)
            if st.button("展开泰勒式", key="calc_taylor"):
                result = taylor_series(expr, "x", center, int(order))
                st.latex(sp.latex(result))
                _result_card("泰勒展开完成", "可以用它近似函数在展开点附近的取值。", 6)

        elif tool == "隐函数求导":
            equation = st.text_input("方程 F(x,y)=0", "x^2 + y^2 = 1")
            if st.button("求 dy/dx", key="calc_implicit"):
                result = implicit_derivative(equation)
                st.latex(rf"\frac{{dy}}{{dx}}={sp.latex(result)}")
                _result_card("隐函数求导完成", f"dy/dx = {sp.sstr(result)}", 6)

        elif tool == "偏导 / 梯度":
            expr = render_formula_input("函数 f(x,y,z)", key="gradient_expr", default="x^2+y^2+z^2", allowed_symbols={"x": X, "y": Y, "z": Z}, examples=("x^2+y^2", "x*y+z^2", "sin(x*y)"))
            if st.button("计算梯度", key="calc_gradient"):
                result = gradient(expr)
                st.latex(rf"\nabla f=({', '.join(sp.latex(item) for item in result)})")
                _result_card("梯度计算完成", "梯度方向是函数增长最快的方向。", 6)

        elif tool == "表达式等价判断":
            c1, c2 = st.columns(2)
            first = c1.text_input("表达式 A", "sin(x)^2 + cos(x)^2")
            second = c2.text_input("表达式 B", "1")
            if st.button("判断是否等价", key="calc_equiv"):
                st.success("等价" if expressions_equivalent(first, second) else "不等价")

        elif tool == "三角恒等式化简":
            expr = render_formula_input("三角表达式", key="trig_expr", default="sin(x)^2+cos(x)^2", allowed_symbols={"x": X}, examples=("sin(x)^2+cos(x)^2", "tan(x)*cos(x)", "sin(2*x)"))
            if st.button("化简三角式", key="calc_trig"):
                result = trig_simplify(expr)
                st.latex(sp.latex(result))

        else:
            st.caption("输入二次曲线一般式：Ax² + Bxy + Cy² + Dx + Ey + F = 0")
            cols = st.columns(6)
            values = [
                cols[0].number_input("A", value=1.0),
                cols[1].number_input("B", value=0.0),
                cols[2].number_input("C", value=1.0),
                cols[3].number_input("D", value=0.0),
                cols[4].number_input("E", value=0.0),
                cols[5].number_input("F", value=-1.0),
            ]
            result = conic_analysis(*values)
            st.metric("类型", result["类型"])
            st.write(result)
    except Exception as error:
        st.error(user_error_message(error, "学习工具计算失败，请检查输入。"))


def render_life_planner() -> None:
    st.markdown("### 🗓️ 生活规划工具")
    _beginner_intro("这些工具用于估算预算、订阅、倒计时、能耗和分期成本，不保存个人数据。")
    tool = st.selectbox(
        "选择工具",
        ("预算分配", "储蓄目标", "订阅年成本", "倒计时 / 日期规划", "油耗电耗", "购物比价", "分期真实成本"),
        key="life_planner_mode",
    )
    try:
        if tool == "预算分配":
            c1, c2, c3 = st.columns(3)
            total = c1.number_input("总预算", min_value=0.0, value=5000.0)
            wants = c2.number_input("弹性消费 %", min_value=0.0, max_value=100.0, value=30.0)
            savings = c3.number_input("储蓄 %", min_value=0.0, max_value=100.0, value=20.0)
            rows = budget_split(total, wants, savings)
            st.dataframe([item.__dict__ for item in rows], use_container_width=True, hide_index=True)

        elif tool == "储蓄目标":
            c1, c2, c3 = st.columns(3)
            target = c1.number_input("目标金额", min_value=0.0, value=20000.0)
            current = c2.number_input("已有金额", min_value=0.0, value=3000.0)
            monthly = c3.number_input("每月储蓄", min_value=0.0, value=1500.0)
            months, final = saving_goal(target, current, monthly)
            st.metric("预计需要", f"{months} 个月")
            st.caption(f"到达时约有 {final:.2f}")

        elif tool == "订阅年成本":
            c1, c2 = st.columns(2)
            monthly = c1.number_input("月付价格", min_value=0.0, value=18.0)
            yearly = c2.number_input("年付价格", min_value=0.0, value=168.0)
            st.write(annual_subscription_cost(monthly, yearly))

        elif tool == "倒计时 / 日期规划":
            target = st.date_input("目标日期", value=date.today())
            days = countdown_days(target)
            st.metric("相差天数", f"{days} 天")

        elif tool == "油耗电耗":
            c1, c2, c3 = st.columns(3)
            distance = c1.number_input("距离 km", min_value=0.0, value=120.0)
            consumption = c2.number_input("每 100km 能耗", min_value=0.0, value=6.5)
            price = c3.number_input("单价", min_value=0.0, value=8.0)
            used, cost = fuel_cost(distance, consumption, price)
            st.metric("消耗", f"{used:.4g}")
            st.metric("费用", f"{cost:.4g}")

        elif tool == "购物比价":
            text = st.text_area("每行：名称,总价,数量", "A,29.9,500\nB,18.8,300")
            if st.button("比较单价", key="compare_prices"):
                options = []
                for line in text.splitlines():
                    name, price, quantity = [part.strip() for part in line.split(",")]
                    options.append((name, float(price), float(quantity)))
                st.dataframe(compare_unit_prices(options), use_container_width=True, hide_index=True)

        else:
            c1, c2, c3 = st.columns(3)
            price = c1.number_input("商品价格", min_value=0.0, value=6000.0)
            months = c2.number_input("期数", min_value=1, value=12, step=1)
            fee = c3.number_input("手续费 %", min_value=0.0, value=3.0)
            st.write(installment_cost(price, int(months), fee))
    except Exception as error:
        st.error(user_error_message(error, "生活规划计算失败，请检查输入。"))


def render_programmer_plus() -> None:
    st.markdown("### 🧩 程序员增强工具")
    tool = st.selectbox("选择工具", ("Base64", "URL 编码", "哈希摘要", "颜色转换", "JSON 格式化", "正则匹配"), key="programmer_plus_mode")
    try:
        if tool == "Base64":
            mode = st.radio("操作", ("编码", "解码"), horizontal=True)
            text = st.text_area("文本", "Hello, 世界")
            st.code(base64_transform(text, mode))
        elif tool == "URL 编码":
            mode = st.radio("操作", ("编码", "解码"), horizontal=True, key="url_mode")
            text = st.text_input("文本", "a=1&关键词=数学")
            st.code(url_transform(text, mode))
        elif tool == "哈希摘要":
            text = st.text_area("文本", "hello")
            algorithm = st.selectbox("算法", ("md5", "sha1", "sha256", "sha512"))
            st.code(hash_digest(text, algorithm))
        elif tool == "颜色转换":
            color = st.text_input("HEX 或 RGB", "#3366ff")
            converted = color_convert(color)
            st.write(converted)
            st.color_picker("颜色预览", converted["HEX"])
        elif tool == "JSON 格式化":
            text = st.text_area("JSON", '{"b":2,"a":1}')
            if st.button("格式化 JSON", key="format_json"):
                st.code(json_format(text), language="json")
        else:
            pattern = st.text_input("正则", r"\d+")
            text = st.text_area("待匹配文本", "订单 123，金额 45")
            st.write(regex_matches(pattern, text))
    except Exception as error:
        st.error(user_error_message(error, "程序员增强工具失败，请检查输入。"))


def render_chemistry_tools() -> None:
    st.markdown("### ⚗️ 化学轻工具")
    _beginner_intro("只做基础公式计算，不提供实验操作或危险化学建议。")
    tool = st.selectbox("选择工具", ("摩尔质量", "物质的量", "质量分数", "溶液浓度", "稀释计算"), key="chemistry_mode")
    try:
        if tool == "摩尔质量":
            formula = st.text_input("化学式", "H2O")
            mass = molar_mass(formula)
            st.metric("摩尔质量", f"{mass:.5g} g/mol")
        elif tool == "物质的量":
            c1, c2 = st.columns(2)
            mass = c1.number_input("质量 g", min_value=0.0, value=18.0)
            formula = c2.text_input("化学式", "H2O")
            st.metric("物质的量", f"{amount_from_mass(mass, formula):.6g} mol")
        elif tool == "质量分数":
            c1, c2 = st.columns(2)
            solute = c1.number_input("溶质质量 g", min_value=0.0, value=5.0)
            solution = c2.number_input("溶液质量 g", min_value=0.0001, value=100.0)
            st.metric("质量分数", f"{mass_fraction(solute, solution):.6g}%")
        elif tool == "溶液浓度":
            c1, c2 = st.columns(2)
            moles = c1.number_input("物质的量 mol", min_value=0.0, value=0.5)
            volume = c2.number_input("体积 L", min_value=0.0001, value=1.0)
            st.metric("浓度", f"{molarity(moles, volume):.6g} mol/L")
        else:
            c1, c2, c3 = st.columns(3)
            c_initial = c1.number_input("C1", min_value=0.0001, value=2.0)
            c_final = c2.number_input("C2", min_value=0.0001, value=0.5)
            known_volume = c3.number_input("已知体积", min_value=0.0001, value=1.0)
            unknown = st.radio("要求", ("求 V1", "求 V2"), horizontal=True)
            value = dilution(c_initial, None if unknown == "求 V1" else known_volume, c_final, known_volume if unknown == "求 V1" else None)
            st.metric(unknown, f"{value:.6g}")
    except Exception as error:
        st.error(user_error_message(error, "化学轻工具计算失败，请检查输入。"))
