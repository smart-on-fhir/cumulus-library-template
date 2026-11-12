CREATE TABLE genomics__annotation_disease_summary AS
SELECT count(*) as count,
    disease_id,
    impact,
    clinvar_significance,
    gnomad_af_text
FROM genomics__annotation_records
    JOIN genomics__disease_genes AS d ON genomics__annotation_records.gene = d.gene
GROUP BY disease_id, impact, clinvar_significance, gnomad_af_text
ORDER BY disease_id, impact, clinvar_significance, gnomad_af_text;
