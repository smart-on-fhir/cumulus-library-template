"""Execute Athena SQL through SQLGlot/DuckDB against adversarial synthetic records."""

import json
import tomllib
import unittest
from pathlib import Path

import duckdb
import sqlglot

STUDY = Path(__file__).resolve().parents[1] / "genomics"


class SummaryTest(unittest.TestCase):
    def setUp(self):
        self.gene_set_counts = json.loads(
            (STUDY / "data/disease_gene_provenance.json").read_text()
        )["counts"]
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        self.db.execute("""
            CREATE TABLE sample (
                identifier STRUCT(value VARCHAR)[], subject STRUCT(reference VARCHAR)
            );
            CREATE TABLE sample_variant (
                vrs_id VARCHAR, genotype VARCHAR, sample_ids INTEGER[], vcf_id VARCHAR
            );
            CREATE TABLE variant (
                chrom VARCHAR, start INTEGER, ref VARCHAR, alleles VARCHAR[],
                vrs_id VARCHAR, gene VARCHAR
            );
            CREATE TABLE annotation (
                vrs_id VARCHAR, key VARCHAR, val_arr_str VARCHAR[], val_arr_num FLOAT[]
            );
        """)

    def build(self):
        manifest = tomllib.loads((STUDY / "manifest.toml").read_text())
        for stage in manifest["stages"]["default"]:
            for filename in stage.get("files", []):
                if filename.endswith(".sql"):
                    sql = sqlglot.transpile(
                        (STUDY / filename).read_text(), read="trino", write="duckdb"
                    )[0]
                    self.db.execute(sql)

    def seed(self):
        self.db.executemany(
            "INSERT INTO sample VALUES (?, ?)",
            [
                ([{"value": "sample-a"}, {"value": "1"}], {"reference": "Patient/a"}),
                ([{"value": "sample-a"}, {"value": "2"}], {"reference": "Patient/a"}),
                ([{"value": "sample-b"}, {"value": "3"}], {"reference": "Patient/b"}),
                ([{"value": "sample-c"}, {"value": "4"}], {"reference": "Patient/c"}),
                ([{"value": "sample-d"}, {"value": None}], {"reference": "Patient/d"}),
                ([{"value": "bad-id"}, {"value": None}], {"reference": "Patient/e"}),
                ([{"value": "sample-f"}, {"value": "9"}], {"reference": "Patient/f"}),
                ([{"value": "sample-g"}, {"value": "9"}], {"reference": "Patient/g"}),
            ],
        )
        self.db.executemany(
            "INSERT INTO sample_variant VALUES (?, ?, ?, ?)",
            [
                ("v1", "0/1", [1, 2, 3, 999, 9], "file1"),
                ("v1", "0/1", [1, 2, 3], "file2"),
                ("v2", "1|1", [1], "file1"),
                ("v3", "1", [3], "file1"),
                ("v4", "0/2", [1], "file1"),
                ("v5", "1/2", [3], "file1"),
                ("v6", "0/1", [3], "file1"),
                ("v7", "0/1", [3], "file1"),
                ("unknown", "./.", [4], "file1"),
                ("partial", "1/.", [4], "file1"),
                ("reference", "0|0", [4], "file1"),
                ("outside", "0/1", [999], "file1"),
            ],
        )
        self.db.executemany(
            "INSERT INTO variant VALUES ('1', 100, 'A', ['T'], ?, ?)",
            [("v1", "TCF7L2"), ("v2", "TCF7L2"), ("v3", "IL33"),
             ("v4", "UNLISTED"), ("v5", "IL33"), ("v6", "IL33")],
        )
        annotations = {
            "v1": {
                "gene_symbol": ["TCF7L2", "IL33"],
                "impact": ["LOW", "HIGH"],
                "clinvar_significance": ["Benign", "Likely_pathogenic"],
                "gnomad_af": ["0.001", "0.002"],
            },
            "v2": {
                "gene_symbol": ["TCF7L2"], "impact": ["HIGH"],
                "clinvar_significance": ["Pathogenic%2FLikely_pathogenic"],
                "gnomad_af": ["0.01"],
            },
            "v3": {
                "gene_symbol": ["IL33"], "impact": ["MODERATE"],
                "clinvar_significance": ["Conflicting_interpretations_of_pathogenicity"],
                "gnomad_af": ["."],
            },
            "v4": {
                "gene_symbol": ["UNLISTED"], "impact": ["HIGH"],
                "clinvar_significance": ["Pathogenic"], "gnomad_af": ["0"],
            },
            "v5": {
                "gene_symbol": ["IL33", "IL33"], "impact": ["LOW", "LOW"],
                "gnomad_af": ["0.001", "0.1"],
            },
            "v6": {
                "gene_symbol": ["IL33"], "gnomad_af": ["-0.1"],
            },
        }
        for vrs_id, fields in annotations.items():
            for key, values in fields.items():
                self.db.execute(
                    "INSERT INTO annotation VALUES (?, ?, ?, NULL)",
                    [vrs_id, "IHL_ANN__" + key, values],
                )

    def categories(self, scope_type="cohort", scope_id="all"):
        return {
            category: (variants, patients)
            for category, variants, patients in self.db.execute(
                "SELECT category, variant_count, patient_count "
                "FROM genomics__variant_summary WHERE scope_type=? AND scope_id=?",
                [scope_type, scope_id],
            ).fetchall()
        }

    def test_counts_deduplication_and_thresholds(self):
        self.seed()
        self.build()
        counts = self.categories()
        self.assertEqual(counts["all_variants"], (7, 2))
        self.assertEqual(counts["high_consequence"], (3, 2))
        self.assertEqual(counts["pathogenic_or_likely_pathogenic"], (3, 2))
        self.assertEqual(counts["rare"], (2, 2))
        self.assertEqual(counts["frequency_unknown"], (3, 1))
        self.assertEqual(counts["high_and_significant_and_rare"], (2, 2))
        self.assertEqual(
            self.db.execute(
                "SELECT patient_count, variant_count, genes_with_variants, "
                "genes_in_set, cohort_patient_count FROM genomics__disease_summary "
                "WHERE disease_id='type_2_diabetes'"
            ).fetchone(),
            (2, 2, 1, self.gene_set_counts["type_2_diabetes"], 7),
        )

    def test_annotation_alignment_and_unfiltered_cohort(self):
        self.seed()
        self.build()
        # HIGH/P-LP in v1's second transcript belongs to IL33, not TCF7L2.
        self.assertEqual(self.categories("gene", "TCF7L2")["high_consequence"], (1, 1))
        self.assertEqual(self.categories("gene", "TCF7L2")["high_and_rare"], (0, 0))
        self.assertEqual(self.categories("gene", "IL33")["high_and_rare"], (1, 2))
        # Variants in genes outside the starter sets still enter cohort summaries.
        self.assertEqual(self.categories("gene", "UNLISTED")["rare"], (1, 1))

    def test_no_calls_and_quality(self):
        self.seed()
        self.build()
        self.assertEqual(
            self.db.execute(
                "SELECT variant_count, patient_count FROM genomics__call_summary "
                "WHERE call_status='no_call'"
            ).fetchone(),
            (2, 1),
        )
        quality = dict(self.db.execute("SELECT * FROM genomics__data_quality_summary").fetchall())
        self.assertEqual(quality["ambiguous_sample_indexes"], 1)
        self.assertEqual(quality["unusable_cohort_sample_index_rows"], 2)
        self.assertEqual(quality["unmapped_call_sample_indexes"], 2)
        self.assertEqual(quality["invalid_frequency_annotation_records"], 1)
        self.assertEqual(quality["carried_variants_missing_variant_row"], 1)
        self.assertEqual(quality["unequal_annotation_array_lengths"], 0)

    def test_joins_and_sample_counts_use_numeric_indices(self):
        self.seed()
        self.build()
        self.assertEqual(
            self.db.execute(
                "SELECT DISTINCT sample_index FROM genomics__calls ORDER BY sample_index"
            ).fetchall(),
            [(1,), (2,), (3,), (4,)],
        )
        self.assertEqual(
            self.db.execute(
                "SELECT sample_count FROM genomics__patients WHERE subject_ref='Patient/a'"
            ).fetchone()[0],
            2,
        )
        self.assertEqual(
            self.db.execute(
                "SELECT sample_count FROM genomics__call_summary WHERE call_status='alternate'"
            ).fetchone()[0],
            3,
        )

    def test_empty_cohort_and_zero_count_sets(self):
        self.build()
        self.assertEqual(self.categories()["all_variants"], (0, 0))
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM genomics__disease_summary").fetchone()[0], 10
        )
        self.assertEqual(
            self.db.execute("SELECT count(*) FROM genomics__gene_summary").fetchone()[0],
            sum(self.gene_set_counts.values()),
        )
        self.assertIsNone(
            self.db.execute("SELECT patient_percent FROM genomics__variant_summary LIMIT 1")
            .fetchone()[0]
        )


if __name__ == "__main__":
    unittest.main()
