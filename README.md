# Genomics showcase study

SQL summary tables describing the genomic data available in `cumulus_sim_ibd_v2_db`.
No visualizations or individual variant listings are produced.

## Run

With the local Cumulus Library environment activated and Athena settings configured:

```sh
cd /home/luke/code/cumulus/cumulus-library-template
cumulus-library build \
  --database cumulus_sim_ibd_v2_db \
  --study-dir ./genomics \
  --target genomics
```

Append `--profile`, `--region`, and `--workgroup` if those are not configured.
Queries use unqualified source names so the selected database supplies both source
and destination tables. No core study tables are required. The manifest orders
intermediate tables before the summaries that depend on them.

## Summary outputs

| Table | One row per | Measures |
|---|---|---|
| `genomics__disease_summary` | Disease gene set | Patients, patient percent, distinct variants, genes with variants, genes in set |
| `genomics__gene_summary` | Disease and gene | Patients, patient percent, distinct variants |
| `genomics__variant_summary` | Scope and category | Distinct variants, patients, percentages, denominators |
| `genomics__call_summary` | Explicit call status | Distinct variants, patients, samples |
| `genomics__data_quality_summary` | Quality check | Record count |

Disease/gene summaries include every observed non-reference variant in the sets,
without consequence, significance, or frequency filtering. Zero-count diseases and
genes remain visible. These describe data availability, not diagnoses or risk.

Variant summaries cover the **entire cohort**, including variants outside all
disease sets and variants without an assigned gene. `scope_type = 'cohort'` and
`scope_id = 'all'` selects this overview. `scope_type = 'disease'` selects a disease
ID, and `scope_type = 'gene'` selects a gene symbol. Gene scopes include all observed
symbols plus zero-count starter-set genes. The variant categories remain in this
separate table; the gene drilldown table contains only patient/variant counts.

Categories are inclusive and can overlap:

- `all_variants`: all distinct carried VRS IDs within the scope.
- `high_consequence`: at least one annotation record has `impact = HIGH`.
- `pathogenic_or_likely_pathogenic`: at least one record has an exact ClinVar
  pathogenic, likely pathogenic, or combined pathogenic/likely pathogenic label.
  Case, underscores, percent encoding, and common combined-label separators are
  normalized. Conflicting interpretations and other labels do not qualify.
- `rare`: maximum valid supplied gnomAD AF across records is strictly below `0.01`.
- `frequency_unknown`: no valid AF is available. Missing, malformed, nonfinite,
  and out-of-range values are not treated as zero or rare.
- `high_and_significant`, `high_and_rare`, `significant_and_rare`, and
  `high_and_significant_and_rare`: the same variant meets all named criteria.

A variant qualifies when any relevant annotation has the HIGH or ClinVar label;
these may be different transcript records of the same variant. For disease/gene
filters, these labels must belong to annotation records for matching genes.
AF is variant-wide and uses the maximum valid value across records as a conservative
rule when values differ. A gene supplied only by `variant.gene` contributes gene
membership; annotation effects for another gene are never assigned to it.

`patient_percent` always uses the full sample-defined cohort as denominator,
including patients with only no-calls or null numeric sample indices.
`variant_percent` uses the scope's distinct carried variants. Percentages with a
zero denominator are NULL. Counts across genes, diseases, or categories are not
additive because their memberships can overlap.

These new summary tables contain exact aggregates with no small-group suppression.
They are built as internal SQL tables, not added to the export manifest. The older
`genomics__count_patient_samples` workflow remains configured for aggregate export
and retains Cumulus's default minimum of 10 patients per published group.

## Source and counting rules

- The cohort is every distinct nonblank `sample.subject.reference` from source
  rows with at least two identifiers, without age, condition, encounter, or date
  restrictions, following `samples.sql`.
- `sample.identifier[1].value` becomes `sample_id`, the written sample name.
  `sample.identifier[2].value` is cast to integer as `sample_index` and joins to
  entries in `sample_variant.sample_ids`. Written names need not be numeric or
  unique. Sample counts use distinct numeric indices.
- Numeric sample indices are assumed globally scoped across VCFs. An index
  mapping to more than one patient is excluded from call joins and flagged. Null
  indices are also flagged; their patients remain in the cohort denominator.
  The source query uses strict `cast`, so a nonnumeric second identifier fails
  the build rather than becoming a null index.
- The patient completeness flag is `has_missing_sample_index`; a missing or blank
  written name does not prevent a valid numeric index from joining calls.
- `vrs_id` joins calls to variants and annotations and is the distinct-variant key.
  Duplicate rows, VCFs, samples for one patient, genes, and transcripts cannot
  inflate a distinct patient or variant count.
- Fully called numeric genotypes with at least one nonzero allele establish
  carriers, including phased, haploid, and multiallelic genotypes. Explicit missing
  or partial genotypes (including `1/.`) do not establish a carrier.
- Missing sample/variant pairs mean `0/0` under the supplied source convention.
  They are not materialized. The `reference` row in `call_summary` counts **only
  explicit stored reference calls**, not inferred reference pairs.
- Annotation keys are pivoted by `(vrs_id, array position)`, preserving the supplied
  alignment. The selected keys must have unique rows per VRS ID, and the relevant
  arrays must be aligned. String arrays are used first; numeric arrays are a fallback.
- Annotation `gene_symbol` takes priority over annotation `gene`. `variant.gene`
  supplies additional memberships. Symbols are trimmed and uppercased; no identifier
  conversion or alias inference is performed. `GBA` will not automatically match
  the current `GBA1` symbol.

Check `genomics__data_quality_summary` before interpreting results. Duplicate keys
or unequal array lengths require source investigation: SQL cannot reconstruct
missing alignment, and duplicate-key values otherwise collapse using `max`.
Other checks report missing/unusable mappings, invalid frequency values, and
carried variants lacking a row in `variant`.

## Disease gene sets

`genomics__disease_genes` contains **953 gene–disease memberships**, capped at 100
unique symbols per disease. The original three sourced genes in each set are
retained. Additions use genome-wide significant associations from exact common-
disease traits in the [GWAS Catalog](https://www.ebi.ac.uk/gwas/docs/programmatic-access/rest-api/),
with HGNC-approved gene names and provenance for every addition.

| Disease | Genes |
|---|---:|
| Type 2 diabetes | 100 |
| Coronary artery disease | 100 |
| Hypertension | 100 |
| Asthma | 100 |
| Alzheimer's disease | 100 |
| Parkinson's disease | 100 |
| Rheumatoid arthritis | 100 |
| Psoriatic arthritis | 69 |
| Age-related macular degeneration | 100 |
| Osteoporosis | 84 |

Psoriatic arthritis and osteoporosis have fewer than 100 supported genes in the
selected evidence pool; the sets are not padded. The snapshot includes approved
noncoding genes. Rankings and publication counts refer to the retrieved evidence
pool, not an exhaustive Catalog-wide ranking.

These are susceptibility-locus sets: GWAS mapping can identify nearby genes
without establishing causality. They are not diagnostic panels, and counting all
variants in these genes does not assert that each variant changes disease risk.
No genes are added solely on evidence for rare inherited forms.

See [selection rules and source coverage](docs/disease-gene-sets.md) and the
[machine-readable evidence snapshot](genomics/data/disease_gene_provenance.json).
Every SQL row retains a source URL, curation date, and evidence notes.

## Inspect results in Athena

```sql
SELECT * FROM genomics__data_quality_summary;
SELECT * FROM genomics__disease_summary ORDER BY disease_name;
SELECT * FROM genomics__gene_summary
WHERE disease_id = 'type_2_diabetes' ORDER BY gene;
SELECT * FROM genomics__variant_summary
WHERE scope_type = 'cohort' AND scope_id = 'all' ORDER BY category;
```

The source database must be selected in the Athena query editor.

## Validation

Synthetic tests execute the manifest's SQL in DuckDB after SQLGlot translates
Trino/Athena syntax. They cover sample/VCF deduplication, multiple samples per
patient, annotation alignment, unknown/invalid AF, the 1% boundary, out-of-set
variants, missing variants, no-calls, partial genotypes, ambiguous mappings, and
zero-count/empty cohorts. SQLGlot and DuckDB are dependencies of the local library.

```sh
python -m unittest discover -s tests -v
```

The expanded SQL has not yet been executed against Athena. Parser and translated
execution checks cannot prove Athena execution compatibility or actual data values.
