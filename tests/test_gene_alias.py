"""Check the HGNC alias snapshot and its upload configuration."""

import csv
import tomllib
import unittest
from pathlib import Path


class GeneAliasTest(unittest.TestCase):
    def test_alias_snapshot(self):
        study = Path(__file__).resolve().parents[1] / "genomic_facts"
        manifest = tomllib.loads((study / "manifest.toml").read_text())
        workflow_path = study / manifest["stages"]["default"][0]["files"][0]
        workflow = tomllib.loads(workflow_path.read_text())
        self.assertEqual(workflow["config_type"], "file_upload")
        files = workflow["tables"]["gene_alias"]["files"]
        self.assertEqual(len(files), 1)
        with (workflow_path.parent / files[0]).open(newline="", encoding="utf-8") as source:
            reader = csv.DictReader(source)
            self.assertEqual(reader.fieldnames, ["gene", "alias"])
            rows = [(row["gene"], row["alias"]) for row in reader]
        self.assertEqual(len(rows), len(set(rows)))
        self.assertTrue(all(gene and alias and gene != alias for gene, alias in rows))
        self.assertIn(("BRCA1", "RNF53"), rows)
        self.assertIn(("TP53", "p53"), rows)


if __name__ == "__main__":
    unittest.main()
