"""Validate expanded disease membership, evidence, and the per-disease cap."""

import json
import unittest
from decimal import Decimal
from pathlib import Path

import duckdb
import sqlglot

ROOT = Path(__file__).resolve().parents[1]


class DiseaseGeneSetTest(unittest.TestCase):
    def test_membership_and_evidence(self):
        provenance = json.loads(
            (ROOT / "genomics/data/disease_gene_provenance.json").read_text()
        )
        sql = (ROOT / "genomics/queries/disease_genes.sql").read_text()
        # Athena limits a query string to 262,144 UTF-8 bytes.
        self.assertLess(len(sql.encode()), 262144)
        with duckdb.connect() as db:
            db.execute(sqlglot.transpile(sql, read="trino", write="duckdb")[0])
            actual = db.execute(
                "SELECT disease_id, gene, source_url FROM genomics__disease_genes"
            ).fetchall()
        memberships = {(disease, gene) for disease, gene, _ in actual}
        self.assertEqual(len(memberships), len(actual))
        evidence = provenance["associations"]
        self.assertEqual(
            memberships, {(row["disease_id"], row["gene"].upper()) for row in evidence}
        )
        self.assertEqual(len(provenance["counts"]), 10)
        for disease, expected_count in provenance["counts"].items():
            self.assertGreater(expected_count, 3)
            self.assertLessEqual(expected_count, 100)
            self.assertEqual(
                sum(d == disease for d, _ in memberships), expected_count
            )
            self.assertEqual(
                sum(row["disease_id"] == disease and row["retained_starter_gene"]
                    for row in evidence),
                3,
            )
        for row in evidence:
            self.assertTrue(row["hgnc_id"].startswith("HGNC:"))
            if row["evidence_type"] == "gwas_mapped_susceptibility_locus":
                association = row["strongest_association"]
                p_value = Decimal(str(association["pvalue_mantissa"])) * (
                    Decimal(10) ** association["pvalue_exponent"]
                )
                self.assertGreater(p_value, 0)
                self.assertLessEqual(p_value, Decimal("5e-8"))
                self.assertTrue(row["supporting_pubmed_ids"])
                self.assertTrue(
                    set(provenance["queries"][row["disease_id"]]["trait_ids"])
                    & {trait["efo_id"] for trait in association["efo_traits"]}
                )
            else:
                self.assertTrue(row["retained_starter_gene"])
        self.assertTrue(all(url.startswith("https://") for _, _, url in actual))


if __name__ == "__main__":
    unittest.main()
