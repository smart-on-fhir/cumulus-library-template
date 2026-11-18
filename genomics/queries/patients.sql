CREATE TABLE genomics_core__patients AS
SELECT
    subject_ref,
    count(DISTINCT sample_index) AS sample_count,
    max(CASE WHEN sample_index IS NULL THEN 1 ELSE 0 END) AS has_missing_sample_index
FROM genomics_core__samples
GROUP BY subject_ref;
