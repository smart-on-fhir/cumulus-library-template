# Genomics Studies

This repo has three studies in it:

- `genomics_facts`: static tables of various genomic knowledge bases
- `genomics_core`
- `genomics_disease`


## Building Studies

```shell
cumulus-library build --database cumulus_sim_ibd_v2_db --study-dir ./genomics_facts --target genomics_facts
cumulus-library build --database cumulus_sim_ibd_v2_db --study-dir ./genomics_core --target genomics_core
cumulus-library build --database cumulus_sim_ibd_v2_db --study-dir ./genomics_disease --target genomics_disease

```