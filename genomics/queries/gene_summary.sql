CREATE TABLE genomics_core__gene_summary AS
SELECT m.gene,
    count(DISTINCT m.sample_id) AS sample_count,
    count(DISTINCT m.vrs_id) AS variant_count
FROM genomics_core__calls AS m
GROUP BY m.gene
ORDER BY sample_count