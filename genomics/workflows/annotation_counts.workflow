config_type = "counts"

# Internal summaries retain small groups, as the SQL summaries did.
# Counts are distinct primary IDs within each bucket, including cube subtotals.
[tables.annotation_summary]
source_table = "genomics_core__annotation_records"
description = "Distinct variants by impact, ClinVar significance, and gnomAD frequency category"
primary_id = "vrs_id"
table_cols = ["impact", "clinvar_significance", "gnomad_af_text"]
min_subject = 1

[tables.annotation_disease_summary]
source_table = "genomics_core__annotation_records"
description = "Distinct variants by disease gene set, impact, ClinVar significance, and gnomAD frequency category"
primary_id = "vrs_id"
table_cols = ["impact", "clinvar_significance", "gnomad_af_text"]
secondary_table = "genomics_core__disease_genes"
alt_secondary_join_id = "gene"
secondary_cols = ["disease_id"]
min_subject = 1

[tables.annotation_call_summary]
source_table = "genomics_core__annotation_call_records"
description = "Distinct sample IDs by impact, ClinVar significance, and gnomAD frequency category"
primary_id = "sample_id"
table_cols = ["impact", "clinvar_significance", "gnomad_af_text"]
min_subject = 1

[tables.annotation_call_disease_summary]
source_table = "genomics_core__annotation_call_records"
description = "Distinct sample IDs by disease gene set, impact, ClinVar significance, and gnomAD frequency category"
primary_id = "sample_id"
table_cols = ["impact", "clinvar_significance", "gnomad_af_text"]
secondary_table = "genomics_core__disease_genes"
alt_secondary_join_id = "gene"
secondary_cols = ["disease_id"]
min_subject = 1
