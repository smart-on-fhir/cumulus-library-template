CREATE TABLE genomics_core__annotation_records AS
WITH annotation_values AS (
    SELECT a.vrs_id, a.key, u.annotation_index, u.annotation_value
    FROM annotation AS a
    CROSS JOIN UNNEST(
        CASE WHEN cardinality(a.val_arr_str) > 0 THEN a.val_arr_str
            ELSE transform(a.val_arr_num, x -> cast(x AS varchar)) END
    ) WITH ORDINALITY AS u(annotation_value, annotation_index)
    WHERE a.key IN (
        'IHL_ANN__impact', 'IHL_ANN__clinvar_significance', 'IHL_ANN__gnomad_af'
    )
    AND EXISTS (
        SELECT 1 FROM genomics_core__calls AS c
        WHERE c.vrs_id = a.vrs_id
    )
), pivoted AS (
    SELECT
        annotation_values.vrs_id,
        v.gene,
        max(CASE WHEN key = 'IHL_ANN__impact' THEN annotation_value END) AS impact,
        max(CASE WHEN key = 'IHL_ANN__clinvar_significance' THEN annotation_value END)
            AS clinvar_significance,
        max(CASE WHEN key = 'IHL_ANN__gnomad_af' THEN annotation_value END) AS gnomad_af_text
    FROM annotation_values
        JOIN variant AS v ON v.vrs_id = annotation_values.vrs_id
    GROUP BY annotation_values.vrs_id, v.gene, annotation_index
)
SELECT vrs_id, gene, impact, clinvar_significance,
    try_cast(nullif(trim(gnomad_af_text), '.') AS double) AS gnomad_af,
    CASE
        WHEN try_cast(nullif(trim(gnomad_af_text), '.') AS double) IS NULL THEN 'NOT IN GNOMAD'
        WHEN try_cast(nullif(trim(gnomad_af_text), '.') AS double) < 0.01 THEN 'RARE'
        WHEN try_cast(nullif(trim(gnomad_af_text), '.') AS double) < 0.5 THEN 'LOW FREQUENCY'
    ELSE 'COMMON'
  END AS gnomad_af_text
FROM pivoted;
