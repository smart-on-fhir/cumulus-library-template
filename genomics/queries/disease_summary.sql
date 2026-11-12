-- All 10 diseases are retained, including those with no observed carriers.
-- Disease membership means variants in these genes, not a diagnosis or risk estimate.
CREATE TABLE genomics__disease_summary AS
WITH matches AS (
    SELECT gene_sets.disease_id, v.gene, sv.vrs_id, s.sample_id
    FROM
        genomics__disease_genes gene_sets
        INNER JOIN variant v ON v.gene = gene_sets.gene
        INNER JOIN sample_variant sv ON sv.vrs_id = v.vrs_id
        JOIN genomics__samples s ON contains(sv.sample_ids, s.sample_index)
    WHERE sv.genotype NOT IN ('-1/-1', '-1/0', '0/-1')
), gene_sets AS (
    SELECT disease_id, disease_name, count(DISTINCT gene) AS genes_in_set
    FROM genomics__disease_genes GROUP BY disease_id, disease_name
)
SELECT d.disease_id, d.genes_in_set,
    count(DISTINCT m.gene) AS genes_with_variants,
    count(DISTINCT m.vrs_id) AS variant_count,
    count(DISTINCT m.sample_id) AS patient_count
FROM gene_sets AS d
LEFT JOIN genomics__calls AS m ON d.disease_id = m.disease_id
GROUP BY d.disease_id, d.disease_name, d.genes_in_set;
