# Disease gene set selection

The SQL in `genomics/queries/disease_genes.sql` creates the ten gene sets locally
at study build time. There are no network calls or extra database dependencies
in the study. Each disease has at most 100 distinct normalized gene symbols.

## Evidence sources

The original three sourced genes per disease are retained. Additions use a capped
association snapshot from the
[GWAS Catalog REST API v2](https://www.ebi.ac.uk/gwas/docs/programmatic-access/rest-api/),
Catalog release **2026-10-29**, retrieved **2026-11-10**. Gene names are validated
against the [HGNC complete approved gene set](https://www.genenames.org/download/archive/).
Canonical HGNC symbols are preserved in the provenance file; the SQL uppercases
them to match the study's existing symbol normalization.

The machine-readable snapshot is
`genomics/data/disease_gene_provenance.json`. It contains the exact selected
trait IDs, request URLs and pagination metadata, candidate counts, selected
genes, HGNC IDs, supporting publication/association IDs, and the strongest
association record for each added gene. The SQL also retains a source URL and
selection notes on each gene–disease row.

## Selection rules

1. Query exact disease ontology terms with `show_child_trait=false` and
   `extended_geneset=false`. Alzheimer's includes both the generic disease term
   and explicitly late-onset disease. No related phenotypes or rare subtypes are
   automatically included through ontology descendants.
2. Retain associations at **P ≤ 5 × 10⁻⁸**. Use mantissa/exponent fields so very
   small P values are not lost through floating-point underflow. Exclude SNP
   interactions and multi-SNP haplotype associations.
3. Exclude reported traits containing `familial`, `monogenic`, or `mendelian`.
   For Alzheimer's, Parkinson's, and osteoporosis, also exclude reported traits
   containing `early-onset`, `juvenile`, or `autosomal`. Also exclude proxy and
   family-history outcomes, polygenic risk-score studies, pleiotropic/composite
   outcomes, case-versus-case contrasts, interactions, treatment/response outcomes,
   progression, onset-age, survival, biomarker, and medication endpoints.
4. Use the Catalog's mapped genes: genes overlapping the associated variant, or
   the nearest upstream/downstream genes for intergenic variants. Retain HGNC
   approved symbols, including approved noncoding genes. Convert unambiguous
   previous HGNC symbols to current names; do not guess ambiguous aliases.
5. Gather P-value-sorted association pages until enough eligible genes support the
   cap, or the selected trait data is exhausted. Previously retrieved pages may
   also contribute. This is a source-backed capped snapshot, not an exhaustive
   Catalog-wide ranking. Retain the original three genes, then add candidates
   within that snapshot ranked by the number
   of distinct supporting PubMed publications (descending), strongest P value
   (ascending), then canonical gene symbol (ascending), stopping at 100.
   Publication support counts refer only to the retrieved snapshot. Multiple
   Catalog studies from the same publication do not increase its publication count. Supporting publications are not necessarily independent
   cohorts or independent replications.
6. Do not pad sets with unsupported genes when fewer than 100 qualify.

A gene can cause a rare inherited disease and still qualify if it also has
common-disease GWAS evidence. Being known only from a rare inherited form does
not qualify it as an addition. These filters apply to association evidence, not
to the variants counted by the study: **all carried variants** in the selected
genes remain eligible for disease/gene summaries.

## Interpretation

These are expanded **GWAS-mapped susceptibility-locus gene sets**, not a catalog
of proven causal genes, a diagnostic panel, or a polygenic risk score. Nearby
mapping can implicate more than one gene at a locus. Gene-based joins also do
not capture every intergenic disease-associated variant. Evidence can vary by
ancestry, disease subtype, and study design; no ancestry-specific risk inference
is performed. Original trait-based anchor genes for blood pressure and
osteoporotic fracture remain documented in their original sources.

Expanding the sets changes `genes_in_set`, `genes_with_variants`, disease-level
counts, and the available disease/gene filters. It does not change the cohort,
the genotype rules, or the HIGH / ClinVar / rare definitions.

## Snapshot membership and coverage

"All pages" below refers to the selected exact disease terms, not all potentially
related phenotypes. Associations are deduplicated by Catalog association ID.
Only the eligible genes surviving the stated filters enter the candidate pool.

| Disease | Selected genes | Eligible candidate genes in snapshot | Selected trait pages all retrieved |
|---|---:|---:|---|
| Type 2 diabetes | 100 | 1069 | No; capped snapshot |
| Coronary artery disease | 100 | 120 | No; capped snapshot |
| Hypertension | 100 | 135 | Yes |
| Asthma | 100 | 318 | No; capped snapshot |
| Alzheimer's disease | 100 | 102 | No; capped snapshot |
| Parkinson's disease | 100 | 204 | No; capped snapshot |
| Rheumatoid arthritis | 100 | 130 | No; capped snapshot |
| Psoriatic arthritis | 69 | 67 | Yes |
| Age-related macular degeneration | 100 | 117 | No; capped snapshot |
| Osteoporosis | 84 | 82 | Yes |

Candidate counts exclude original anchor genes without qualifying GWAS mapping
in this snapshot. Thus the retained anchors can make a final set slightly larger
than the eligible GWAS candidate pool, while never exceeding the 100-gene cap.
The query uses 77,699 UTF-8 bytes, below Athena's 262,144-byte query limit.
