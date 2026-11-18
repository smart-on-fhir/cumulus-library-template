"""Execute Athena SQL through SQLGlot/DuckDB against adversarial synthetic records."""

import tomllib
import unittest
from pathlib import Path

import duckdb
import sqlglot

from cumulus_library import study_manifest
from cumulus_library.builders.counts_builder import CountsBuilder

STUDY = Path(__file__).resolve().parents[1] / "genomics_core"


class SummaryTest(unittest.TestCase):
    def setUp(self):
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
        for study in (STUDY, STUDY.parent / "genomics_disease"):
            if study != STUDY:
                facts = STUDY.parent / "genomic_facts"
                facts_config = tomllib.loads((facts / "manifest.toml").read_text())
                workflow_path = facts / facts_config["stages"]["default"][0]["files"][0]
                workflow = tomllib.loads(workflow_path.read_text())
                for name, table in workflow["tables"].items():
                    self.db.read_csv(
                        [str(workflow_path.parent / file) for file in table["files"]],
                        all_varchar=True,
                    ).create(f"{facts_config['study_prefix']}__{name}")
            manifest = study_manifest.StudyManifest(study)
            config = tomllib.loads((study / "manifest.toml").read_text())
            for stage in config["stages"]["default"]:
                for filename in stage.get("files", []):
                    path = study / filename
                    if path.suffix == ".sql":
                        queries = [path.read_text()]
                    else:
                        builder = CountsBuilder(manifest, toml_config_path=path)
                        builder.prepare_queries(config=None, manifest=manifest)
                        queries = builder.queries
                    for query in queries:
                        self.db.execute(sqlglot.transpile(query, read="trino", write="duckdb")[0])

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

    def test_counts_deduplication(self):
        self.seed()
        self.build()
        self.assertEqual(
            self.db.execute(
                "SELECT gene, sample_count, variant_count FROM genomics_core__gene_summary "
                "ORDER BY gene"
            ).fetchall(),
            [("IL33", 1, 3), ("TCF7L2", 4, 2), ("UNLISTED", 1, 1)],
        )
        self.assertEqual(
            self.db.execute(
                "SELECT genes_with_variants, variant_count, sample_count "
                "FROM genomics_disease__disease_summary WHERE disease_id='type_2_diabetes'"
            ).fetchone(),
            (1, 2, 4),
        )

    def test_annotation_alignment_and_frequency_buckets(self):
        self.seed()
        self.build()
        self.assertEqual(
            self.db.execute(
                "SELECT gene, impact, clinvar_significance, gnomad_af_text "
                "FROM genomics_core__annotation_records WHERE vrs_id='v1' ORDER BY impact"
            ).fetchall(),
            [("TCF7L2", "HIGH", "Likely_pathogenic", "RARE"),
             ("TCF7L2", "LOW", "Benign", "RARE")],
        )
        self.assertEqual(
            self.db.execute(
                "SELECT vrs_id, gnomad_af_text FROM genomics_core__annotation_records "
                "WHERE vrs_id IN ('v2', 'v3', 'v5') ORDER BY vrs_id, gnomad_af"
            ).fetchall(),
            [("v2", "LOW FREQUENCY"), ("v3", "NOT IN GNOMAD"),
             ("v5", "RARE"), ("v5", "LOW FREQUENCY")],
        )
        # Out-of-set genes still contribute to the cohort annotation cube.
        self.assertEqual(
            self.db.execute(
                "SELECT cnt FROM genomics_core__annotation_summary "
                "WHERE impact IS NULL AND clinvar_significance IS NULL AND gnomad_af_text IS NULL"
            ).fetchone(),
            (6,),
        )

    def test_call_filter_and_missing_variant(self):
        self.seed()
        self.db.execute("""
            INSERT INTO variant VALUES ('1', 100, 'A', ['T'], 'filtered', 'TCF7L2');
            INSERT INTO sample_variant VALUES
                ('filtered', '-1/-1', [1], 'file1'),
                ('filtered', '-1/0', [1], 'file1'),
                ('filtered', '0/-1', [1], 'file1');
        """)
        self.build()
        self.assertEqual(
            self.db.execute(
                "SELECT DISTINCT vrs_id FROM genomics_core__calls ORDER BY vrs_id"
            ).fetchall(),
            [("v1",), ("v2",), ("v3",), ("v4",), ("v5",), ("v6",)],
        )
        # Calls require a matching variant row as well as a cohort sample index.
        self.assertEqual(
            self.db.execute(
                "SELECT count(*) FROM genomics_core__calls WHERE vrs_id IN ('v7', 'outside')"
            ).fetchone(),
            (0,),
        )

    def test_joins_use_numeric_indices_and_counts_use_sample_ids(self):
        self.seed()
        self.build()
        self.assertEqual(
            self.db.execute(
                "SELECT DISTINCT sample_id FROM genomics_core__calls ORDER BY sample_id"
            ).fetchall(),
            [("sample-a",), ("sample-b",), ("sample-f",), ("sample-g",)],
        )
        self.assertEqual(
            self.db.execute(
                "SELECT sample_count FROM genomics_core__patients WHERE subject_ref='Patient/a'"
            ).fetchone(),
            (2,),
        )
        # Repeated calls and two numeric indices sharing sample-a count once.
        self.assertEqual(
            self.db.execute(
                "SELECT cnt FROM genomics_core__annotation_call_summary "
                "WHERE impact IS NULL AND clinvar_significance IS NULL AND gnomad_af_text IS NULL"
            ).fetchone(),
            (4,),
        )

    def test_empty_cohort_and_zero_count_gene_memberships(self):
        self.build()
        for table in ("gene_summary", "annotation_summary", "annotation_call_summary"):
            with self.subTest(table=table):
                self.assertEqual(
                    self.db.execute(f"SELECT count(*) FROM genomics_core__{table}").fetchone(),
                    (0,),
                )
        for table in ("disease_summary", "annotation_disease_summary",
                      "annotation_call_disease_summary"):
            with self.subTest(table=table):
                self.assertEqual(
                    self.db.execute(f"SELECT count(*) FROM genomics_disease__{table}").fetchone(),
                    (0,),
                )
        # The gene/disease membership table retains unobserved memberships.
        self.assertEqual(
            self.db.execute(
                "SELECT count(*), max(variant_count), max(patient_count) "
                "FROM genomics_disease__gene_disease"
            ).fetchone(),
            (953, 0, 0),
        )


if __name__ == "__main__":
    unittest.main()
