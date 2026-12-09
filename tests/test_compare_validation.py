import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).parents[1] / "tools" / "compare-validation.py"
SPEC = importlib.util.spec_from_file_location("compare_validation", MODULE)
COMPARE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COMPARE)


class ValidationComparatorTests(unittest.TestCase):
    def write_case(self, manifest, observed, modeled):
        root = Path(self.temp.name)
        (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        for name, rows in (("observed.csv", observed), ("modeled.csv", modeled)):
            (root / name).write_text(
                "start_time_h,end_time_h,mean_flow_m3s\n"
                + "".join(f"{a},{b},{q}\n" for a, b, q in rows),
                encoding="utf-8",
            )
        return root

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.manifest = {
            "flow_semantics": "interval_mean",
            "time_step_h": 1,
            "expected_peak_mean_flow_m3s": 2,
            "expected_peak_interval_start_h": 1,
            "expected_volume_m3": 10800,
            "acceptance_peak_relative_error": 0.2,
            "acceptance_volume_relative_error": 0.2,
        }

    def test_reports_separate_errors(self):
        root = self.write_case(
            self.manifest,
            [(0, 1, 1), (1, 2, 2), (2, 3, 0)],
            [(0, 1, 1), (1, 2, 2.2), (2, 3, 0)],
        )
        result = COMPARE.compare(
            self.manifest, root / "observed.csv", root / "modeled.csv"
        )
        self.assertAlmostEqual(result["errors"]["peak_flow_relative_error"], 0.1)
        self.assertAlmostEqual(result["errors"]["volume_relative_error"], 1.0 / 15.0)
        self.assertEqual(result["errors"]["peak_time_error_h"], 0)
        self.assertTrue(result["passed"])

    def test_rejects_point_observation_reference(self):
        manifest = dict(self.manifest, flow_semantics="point_observation_or_unresolved")
        with self.assertRaisesRegex(ValueError, "interval_mean"):
            COMPARE.validate_manifest(manifest)

    def test_rejects_misaligned_grids(self):
        root = self.write_case(
            self.manifest,
            [(0, 1, 1), (1, 2, 2), (2, 3, 0)],
            [(0.25, 1.25, 1), (1.25, 2.25, 2), (2.25, 3.25, 0)],
        )
        with self.assertRaisesRegex(ValueError, "grids do not align"):
            COMPARE.compare(self.manifest, root / "observed.csv", root / "modeled.csv")

    def test_rejects_invalid_acceptance_tolerances(self):
        for key, value in (
            ("acceptance_peak_relative_error", -0.1),
            ("acceptance_volume_relative_error", float("nan")),
            ("acceptance_volume_relative_error", float("inf")),
            ("acceptance_peak_time_error_h", -1),
        ):
            manifest = dict(self.manifest)
            manifest[key] = value
            with self.subTest(key=key), self.assertRaisesRegex(
                ValueError, "finite and non-negative"
            ):
                COMPARE.validate_manifest(manifest)

    def test_rejects_nonfinite_time_step(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            manifest = dict(self.manifest, time_step_h=value)
            with self.subTest(value=value), self.assertRaisesRegex(
                ValueError, "time_step_h must be finite and positive"
            ):
                COMPARE.validate_manifest(manifest)

    def test_rejects_incomplete_manifest(self):
        manifest = dict(self.manifest)
        del manifest["expected_volume_m3"]
        with self.assertRaisesRegex(ValueError, "incomplete manifest"):
            COMPARE.validate_manifest(manifest)


if __name__ == "__main__":
    unittest.main()
