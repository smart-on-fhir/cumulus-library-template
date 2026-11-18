CREATE TABLE genomics_core__calls AS
SELECT
    v.gene, sv.vrs_id, s.sample_id, sv.genotype
FROM variant v
    INNER JOIN sample_variant sv ON sv.vrs_id = v.vrs_id
    JOIN genomics_core__samples s ON contains(sv.sample_ids, s.sample_index)
WHERE sv.genotype NOT IN ('-1/-1', '-1/0', '0/-1')