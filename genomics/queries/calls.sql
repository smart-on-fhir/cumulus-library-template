CREATE TABLE genomics__calls AS
SELECT gene_sets.disease_id, v.gene, sv.vrs_id, s.sample_id, sv.genotype
FROM
    genomics__disease_genes gene_sets
    INNER JOIN variant v ON v.gene = gene_sets.gene
    INNER JOIN sample_variant sv ON sv.vrs_id = v.vrs_id
    JOIN genomics__samples s ON contains(sv.sample_ids, s.sample_index)
WHERE sv.genotype NOT IN ('-1/-1', '-1/0', '0/-1')