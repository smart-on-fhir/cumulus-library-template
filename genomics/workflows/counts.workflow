config_type = "counts"

[tables.count_patient_samples]
source_table = "genomics__patients"
description = "Distinct patients by number of numeric genomic sample indices and missing indices"
table_cols = ["sample_count", "has_missing_sample_index"]
