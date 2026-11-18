CREATE TABLE genomics_disease__gene_disease AS
SELECT d.disease_id, d.gene,
    count(DISTINCT m.vrs_id) AS variant_count,
    count(DISTINCT m.sample_id) AS patient_count
FROM genomics_facts__disease_genes AS d
LEFT JOIN genomics_core__calls AS m ON d.gene = m.gene
GROUP BY d.disease_id, d.disease_name, d.gene;
