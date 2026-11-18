config_type = "counts"

[tables.genotypes]
source_table = "genomics_core__calls"
description = "Genotype counts for variants"
primary_id = "gene"
table_cols = ["genotype"]
min_subject = 1
