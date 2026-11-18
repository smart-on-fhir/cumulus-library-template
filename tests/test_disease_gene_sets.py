"""Validate the disease CSV's memberships, evidence, and per-disease cap."""

import csv
import re
import tomllib
import unittest
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]


class DiseaseGeneSetTest(unittest.TestCase):
    def test_membership_and_evidence(self):
        study = ROOT / "genomic_facts"
        manifest = tomllib.loads((study / "manifest.toml").read_text())
        self.assertEqual(manifest["study_prefix"], "genomic_facts")
        self.assertEqual(manifest["stages"]["default"][0]["type"], "build:serial")
        workflow_path = study / manifest["stages"]["default"][0]["files"][0]
        workflow = tomllib.loads(workflow_path.read_text())
        self.assertEqual(workflow["config_type"], "file_upload")
        rows = []
        for filename in workflow["tables"]["disease_genes"]["files"]:
            with (workflow_path.parent / filename).open(newline="") as source:
                reader = csv.DictReader(source)
                self.assertEqual(
                    reader.fieldnames,
                    ["disease_id", "disease_name", "gene", "evidence_type",
                     "curated_date", "source_url", "notes"],
                )
                rows.extend(reader)

        memberships = {(row["disease_id"], row["gene"]) for row in rows}
        self.assertEqual(len(memberships), len(rows))
        expected_counts = dict.fromkeys(
            ["type_2_diabetes", "coronary_artery_disease", "hypertension", "asthma",
             "alzheimers_disease", "parkinsons_disease", "rheumatoid_arthritis",
             "age_related_macular_degeneration"],
            100,
        )
        expected_counts.update(psoriatic_arthritis=69, osteoporosis=84)
        self.assertEqual(Counter(row["disease_id"] for row in rows), expected_counts)
        disease_names = {}
        for row in rows:
            with self.subTest(disease=row["disease_id"], gene=row["gene"]):
                self.assertTrue(row["gene"])
                self.assertEqual(row["gene"], row["gene"].strip().upper())
                self.assertTrue(row["disease_name"])
                self.assertEqual(
                    disease_names.setdefault(row["disease_id"], row["disease_name"]),
                    row["disease_name"],
                )
                date.fromisoformat(row["curated_date"])
                source = urlparse(row["source_url"])
                self.assertEqual(source.scheme, "https")
                self.assertTrue(source.netloc)
                self.assertTrue(row["notes"])
                self.assertIn(
                    row["evidence_type"],
                    {"gwas_mapped_susceptibility_locus", "susceptibility_locus"},
                )
                if row["evidence_type"] == "gwas_mapped_susceptibility_locus":
                    self.assertEqual(source.netloc, "www.ebi.ac.uk")
                    self.assertRegex(source.path, r"/gwas/rest/api/v2/associations/\d+$")
                    match = re.search(r"P=([^;]+); PMID=(\d+);", row["notes"])
                    self.assertIsNotNone(match)
                    p_value = Decimal(match[1])
                    self.assertGreater(p_value, 0)
                    self.assertLessEqual(p_value, Decimal("5e-8"))
                    self.assertRegex(row["notes"], r"supporting publications \(snapshot\)=[1-9]\d*")


if __name__ == "__main__":
    unittest.main()
