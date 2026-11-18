"""Validate cohort membership with nested sample records and duplicate identifiers."""
import unittest
from pathlib import Path

import duckdb

STUDY = Path(__file__).resolve().parents[1] / "genomics_core"


class CohortTest(unittest.TestCase):
    def test_sample_cohort(self):
        with duckdb.connect() as connection:
            connection.execute("""
                CREATE TABLE sample (
                    identifier STRUCT(value VARCHAR)[],
                    subject STRUCT(reference VARCHAR)
                )
            """)
            connection.executemany(
                "INSERT INTO sample VALUES (?, ?)",
                [
                    ([{"value": "s1"}, {"value": "1"}], {"reference": "Patient/a"}),
                    ([{"value": "s1"}, {"value": "1"}], {"reference": "Patient/a"}),
                    # Same written name, distinct numeric sample: count both.
                    ([{"value": "s1"}, {"value": "2"}], {"reference": "Patient/a"}),
                    ([{"value": None}, {"value": "3"}], {"reference": "Patient/b"}),
                    ([{"value": "s4"}, {"value": None}], {"reference": "Patient/c"}),
                    ([{"value": " "}, {"value": "4"}], {"reference": "Patient/d"}),
                    ([], {"reference": "Patient/excluded-empty"}),
                    (None, {"reference": "Patient/excluded-null"}),
                    ([{"value": "name-only"}], {"reference": "Patient/excluded-short"}),
                    ([{"value": "s5"}, {"value": "5"}], {"reference": None}),
                    ([{"value": "s6"}, {"value": "6"}], {"reference": " "}),
                ],
            )
            for name in ["samples.sql", "patients.sql"]:
                sql = (STUDY / "queries" / name).read_text()
                # Athena cardinality(array) is DuckDB array_length(array).
                connection.execute(sql.replace("cardinality(", "array_length("))
            self.assertEqual(
                connection.execute(
                    "SELECT * FROM genomics_core__patients ORDER BY subject_ref"
                ).fetchall(),
                [("Patient/a", 2, 0), ("Patient/b", 1, 0),
                 ("Patient/c", 0, 1), ("Patient/d", 1, 0)],
            )
            self.assertEqual(
                connection.execute("SELECT count(*) FROM genomics_core__samples").fetchone()[0],
                5,
            )


if __name__ == "__main__":
    unittest.main()
