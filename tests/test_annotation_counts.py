"""Check distinct variant and sample workflow counts against duplicate records."""

import tomllib
import unittest
from pathlib import Path

import duckdb
import sqlglot

from cumulus_library import study_manifest
from cumulus_library.builders.counts_builder import CountsBuilder

STUDY = Path(__file__).resolve().parents[1] / "genomics_core"
WORKFLOW = "workflows/annotation_counts.workflow"


class AnnotationCountsTest(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        self.db.execute("""
            CREATE TABLE genomics_core__annotation_records (
                vrs_id VARCHAR, gene VARCHAR, impact VARCHAR,
                clinvar_significance VARCHAR, gnomad_af_text VARCHAR
            );
            INSERT INTO genomics_core__annotation_records VALUES
                ('v1', 'G1', 'HIGH', 'Pathogenic', 'RARE'),
                ('v1', 'G1', 'HIGH', 'Pathogenic', 'RARE'),
                ('v1', 'G2', 'HIGH', 'Pathogenic', 'RARE'),
                ('v1', 'G1', 'LOW', 'Benign', 'COMMON'),
                ('v1', 'OUTSIDE', 'MODERATE', 'Uncertain', 'RARE'),
                ('v2', 'G1', 'HIGH', 'Pathogenic', 'RARE'),
                ('v3', 'OUTSIDE', NULL, NULL, 'NOT IN GNOMAD');
            CREATE TABLE genomics_facts__disease_genes (gene VARCHAR, disease_id VARCHAR);
            INSERT INTO genomics_facts__disease_genes VALUES
                ('G1', 'd1'), ('G2', 'd1'), ('G1', 'd2');
            CREATE TABLE genomics_core__calls (vrs_id VARCHAR, sample_id VARCHAR);
            INSERT INTO genomics_core__calls VALUES
                ('v1', 's1'), ('v1', 's1'), ('v2', 's1'),
                ('v1', 's2'), ('v2', 's3'), ('v3', 's4'),
                ('unannotated', 's5'), ('v1', NULL);
        """)
        query = (STUDY / "queries/annotation_call_records.sql").read_text()
        self.db.execute(sqlglot.transpile(query, read="trino", write="duckdb")[0])
        for study in (STUDY, STUDY.parent / "genomics_disease"):
            manifest = study_manifest.StudyManifest(study)
            builder = CountsBuilder(manifest, toml_config_path=study / WORKFLOW)
            builder.prepare_queries(config=None, manifest=manifest)
            for query in builder.queries:
                self.db.execute(sqlglot.transpile(query, read="trino", write="duckdb")[0])

    def test_distinct_variants_and_subtotals(self):
        self.assertEqual(
            self.db.execute("""
                SELECT cnt FROM genomics_core__annotation_summary
                WHERE impact = 'HIGH' AND clinvar_significance = 'Pathogenic'
                    AND gnomad_af_text = 'RARE'
            """).fetchone(),
            (2,),
        )
        # Multiple categories for v1 must not inflate the grand total.
        self.assertEqual(
            self.db.execute("""
                SELECT cnt FROM genomics_core__annotation_summary
                WHERE impact IS NULL AND clinvar_significance IS NULL
                    AND gnomad_af_text IS NULL
            """).fetchone(),
            (3,),
        )
        # Small groups and missing annotations remain visible.
        self.assertEqual(
            self.db.execute("""
                SELECT cnt FROM genomics_core__annotation_summary
                WHERE impact = 'cumulus__none'
                    AND clinvar_significance = 'cumulus__none'
                    AND gnomad_af_text = 'NOT IN GNOMAD'
            """).fetchone(),
            (1,),
        )

    def test_disease_join_deduplicates_genes_and_diseases(self):
        self.assertEqual(
            self.db.execute("""
                SELECT disease_id, cnt FROM genomics_disease__annotation_disease_summary
                WHERE impact = 'HIGH' AND clinvar_significance = 'Pathogenic'
                    AND gnomad_af_text = 'RARE' AND disease_id IS NOT NULL
                ORDER BY disease_id
            """).fetchall(),
            [('d1', 2), ('d2', 2)],
        )
        # Outside genes are excluded; cross-disease membership is counted once.
        self.assertEqual(
            self.db.execute("""
                SELECT cnt FROM genomics_disease__annotation_disease_summary
                WHERE impact IS NULL AND clinvar_significance IS NULL
                    AND gnomad_af_text IS NULL AND disease_id IS NULL
            """).fetchone(),
            (2,),
        )

    def test_distinct_samples_and_subtotals(self):
        self.assertEqual(
            self.db.execute("""
                SELECT cnt FROM genomics_core__annotation_call_summary
                WHERE impact = 'HIGH' AND clinvar_significance = 'Pathogenic'
                    AND gnomad_af_text = 'RARE'
            """).fetchone(),
            (3,),
        )
        # s1 and s2 occur in multiple categories; count each once in the total.
        # The inner join excludes unannotated calls, and NULL sample IDs don't count.
        self.assertEqual(
            self.db.execute("""
                SELECT cnt FROM genomics_core__annotation_call_summary
                WHERE impact IS NULL AND clinvar_significance IS NULL
                    AND gnomad_af_text IS NULL
            """).fetchone(),
            (4,),
        )
        self.assertEqual(
            self.db.execute("""
                SELECT cnt FROM genomics_core__annotation_call_summary
                WHERE impact = 'cumulus__none'
                    AND clinvar_significance = 'cumulus__none'
                    AND gnomad_af_text = 'NOT IN GNOMAD'
            """).fetchone(),
            (1,),
        )

    def test_distinct_samples_by_disease(self):
        self.assertEqual(
            self.db.execute("""
                SELECT disease_id, cnt FROM genomics_disease__annotation_call_disease_summary
                WHERE impact = 'HIGH' AND clinvar_significance = 'Pathogenic'
                    AND gnomad_af_text = 'RARE' AND disease_id IS NOT NULL
                ORDER BY disease_id
            """).fetchall(),
            [('d1', 3), ('d2', 3)],
        )
        # Multiple variants, genes, diseases, and annotations still count a sample once.
        # The sample with only an out-of-set variant is excluded from the total.
        self.assertEqual(
            self.db.execute("""
                SELECT cnt FROM genomics_disease__annotation_call_disease_summary
                WHERE impact IS NULL AND clinvar_significance IS NULL
                    AND gnomad_af_text IS NULL AND disease_id IS NULL
            """).fetchone(),
            (3,),
        )
        # Effects on an out-of-set gene must not acquire another gene's disease.
        self.assertEqual(
            self.db.execute("""
                SELECT count(*) FROM genomics_disease__annotation_call_disease_summary
                WHERE impact = 'MODERATE'
            """).fetchone(),
            (0,),
        )

    def test_manifest_uses_workflow(self):
        manifest = tomllib.loads((STUDY / "manifest.toml").read_text())
        files = [
            name for action in manifest["stages"]["default"]
            for name in action.get("files", [])
        ]
        self.assertEqual(files.count(WORKFLOW), 1)
        self.assertLess(files.index("queries/annotation_records.sql"), files.index(WORKFLOW))
        self.assertLess(files.index("queries/calls.sql"), files.index(WORKFLOW))
        helper = "queries/annotation_call_records.sql"
        self.assertLess(files.index("queries/annotation_records.sql"), files.index(helper))
        self.assertLess(files.index("queries/calls.sql"), files.index(helper))
        self.assertNotIn("workflows/genomic_facts.workflow", files)
        self.assertLess(files.index(helper), files.index(WORKFLOW))
        exports = [
            table["name"] if isinstance(table, dict) else table
            for action in manifest["stages"]["default"]
            if action["type"] == "export:counts" for table in action["tables"]
        ]
        self.assertNotIn("genomics_disease__annotation_call_disease_summary", exports)
        for path in STUDY.rglob("*"):
            if path.is_file():
                self.assertNotIn("disease", path.read_text().lower(), str(path))
        disease = STUDY.parent / "genomics_disease"
        disease_manifest = tomllib.loads((disease / "manifest.toml").read_text())
        self.assertEqual(disease_manifest["study_prefix"], "genomics_disease")
        disease_exports = [table["name"] for action in disease_manifest["stages"]["default"]
                           if action["type"] == "export:counts" for table in action["tables"]]
        self.assertIn("genomics_disease__annotation_call_disease_summary", disease_exports)
        for action in disease_manifest["stages"]["default"]:
            for name in action.get("files", []):
                self.assertTrue((disease / name).is_file(), name)
        self.assertNotIn("queries/annotation_summary.sql", files)
        self.assertNotIn("queries/annotation_disease_summary.sql", files)
        for name in files:
            self.assertTrue((STUDY / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
