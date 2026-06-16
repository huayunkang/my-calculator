import math
import unittest

from calculator_core import analyze_formula, repair_math_input
from physics_core import PHYSICS_TOOLS, calculate_physics
from units_core import convert_value, to_si


class FormulaRepairTests(unittest.TestCase):
    def test_repairs_implicit_multiplication_and_parentheses(self):
        result = repair_math_input("2x + 3(x+1", {"x": None})
        self.assertEqual(result.repaired, "2*x + 3*(x+1)")
        self.assertTrue(result.automatic_changes)

    def test_repairs_function_argument_and_decimal(self):
        result = repair_math_input("sin x + .5", {"x": None})
        self.assertEqual(result.repaired, "sin(x) + 0.5")

    def test_typo_is_suggestion_not_automatic_rewrite(self):
        result = repair_math_input("sni(x)", {"x": None})
        self.assertEqual(result.repaired, "sni(x)")
        self.assertTrue(result.suggestions)

    def test_analysis_completions(self):
        analysis = analyze_formula("sq", {"x": None})
        self.assertIn("sqrt", analysis.completions)


class UnitConversionTests(unittest.TestCase):
    def test_speed_temperature_energy(self):
        self.assertAlmostEqual(convert_value(36, "速度", "km/h", "m/s"), 10)
        self.assertAlmostEqual(convert_value(0, "温度", "℃", "K"), 273.15)
        self.assertAlmostEqual(convert_value(1, "能量", "kWh", "J"), 3.6e6)

    def test_round_trip(self):
        mph = convert_value(100, "速度", "km/h", "mph")
        self.assertAlmostEqual(convert_value(mph, "速度", "mph", "km/h"), 100)


class PhysicsRegistryTests(unittest.TestCase):
    def test_all_default_tools_return_finite_results(self):
        for tool in PHYSICS_TOOLS:
            with self.subTest(tool=tool.name):
                values = {}
                for input_spec in tool.inputs:
                    if input_spec.quantity:
                        values[input_spec.key] = to_si(
                            input_spec.default,
                            input_spec.quantity,
                            input_spec.unit,
                        )
                    else:
                        values[input_spec.key] = input_spec.default
                results = calculate_physics(tool, values)
                self.assertTrue(results)
                self.assertTrue(all(math.isfinite(result.value_si) for result in results))

    def test_known_ohm_result(self):
        tool = next(tool for tool in PHYSICS_TOOLS if tool.name == "欧姆定律与电功率")
        results = calculate_physics(tool, {"voltage": 12, "resistance": 6})
        self.assertAlmostEqual(results[0].value_si, 2)
        self.assertAlmostEqual(results[1].value_si, 24)


if __name__ == "__main__":
    unittest.main()
