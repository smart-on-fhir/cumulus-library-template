-- All 10 diseases are retained, including those with no observed carriers.
-- Disease membership means variants in these genes, not a diagnosis or risk estimate.
CREATE TABLE genomics_disease__disease_summary AS
SELECT gene_sets.disease_id AS disease_id,
    count(DISTINCT v.gene) AS genes_with_variants,
    count(DISTINCT sv.vrs_id) AS variant_count,
    count(DISTINCT s.sample_id) AS sample_count
FROM
    genomics_facts__disease_genes gene_sets
    INNER JOIN variant v ON v.gene = gene_sets.gene
    INNER JOIN sample_variant sv ON sv.vrs_id = v.vrs_id
    JOIN genomics_core__samples s ON contains(sv.sample_ids, s.sample_index)
WHERE sv.genotype NOT IN ('-1/-1', '-1/0', '0/-1')
GROUP BY disease_id
ORDER BY sample_count DESC;
