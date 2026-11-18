CREATE TABLE genomics_core__annotation_call_records AS
SELECT DISTINCT c.sample_id, a.vrs_id, a.gene, a.impact,
    a.clinvar_significance, a.gnomad_af_text
FROM genomics_core__calls AS c
INNER JOIN genomics_core__annotation_records AS a ON a.vrs_id = c.vrs_id;
