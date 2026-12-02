"""Unit tests for Subtask 2.5: Benchmark Dataset Generation & End-to-End Pipeline."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from ml_engine.preprocessing import MPLADSBenchmarkGenerator


class TestBenchmarkGenerator(unittest.TestCase):
    def test_end_to_end_benchmark_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = Path(tmpdir)
            gen = MPLADSBenchmarkGenerator(seed=42)
            p_pq, p_csv, e_pq, e_csv = gen.run_and_export(out_dir, n_projects=100)

            self.assertTrue(p_pq.exists())
            self.assertTrue(p_csv.exists())
            self.assertTrue(e_pq.exists())
            self.assertTrue(e_csv.exists())

            df = pd.read_parquet(p_pq)
            self.assertEqual(len(df), 104)  # 100 synthetic + 4 edge cases
            for col in [
                "expenditure_to_progress_ratio",
                "time_elapsed_ratio",
                "expenditure_velocity",
                "contractor_concentration_index",
                "monsoon_overlap_months",
                "is_sc_mandate",
                "is_st_mandate",
                "geo_within_india",
            ]:
                self.assertIn(col, df.columns)

            edge_df = pd.read_parquet(e_pq)
            self.assertEqual(len(edge_df), 4)


if __name__ == "__main__":
    unittest.main()
