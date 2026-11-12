CREATE TABLE genomics__annotation_summary AS
SELECT count(*) AS count,
  impact,
  clinvar_significance,
  gnomad_af_text
FROM genomics__annotation_records
GROUP BY impact, clinvar_significance, gnomad_af_text
ORDER BY impact, clinvar_significance, gnomad_af_text;
