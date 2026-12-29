-- BigQuery script. The client binds @items, @run, @stamp and @cause.
DECLARE new_rows INT64 DEFAULT 0;
BEGIN TRANSACTION;
MERGE `__DATA__.labels` AS destination
USING (
  SELECT JSON_VALUE(j, '$.digest') AS digest,
         JSON_VALUE(j, '$.original_name') AS original_name,
         TIMESTAMP(JSON_VALUE(j, '$.received')) AS received,
         CAST(JSON_VALUE(j, '$.words') AS INT64) AS words,
         CAST(JSON_VALUE(j, '$.sentences') AS INT64) AS sentences,
         CAST(JSON_VALUE(j, '$.mean_words') AS FLOAT64) AS mean_words,
         CAST(JSON_VALUE(j, '$.median_words') AS FLOAT64) AS median_words,
         CAST(JSON_VALUE(j, '$.sd') AS FLOAT64) AS sd,
         CAST(JSON_VALUE(j, '$.peak') AS INT64) AS peak,
         ARRAY(SELECT AS STRUCT JSON_VALUE(e, '$.term') AS term,
                      CAST(JSON_VALUE(e, '$.count') AS INT64) AS hits
               FROM UNNEST(JSON_QUERY_ARRAY(j, '$.terms')) AS e) AS terms,
         ARRAY(SELECT AS STRUCT JSON_VALUE(e, '$.term') AS term,
                      CAST(JSON_VALUE(e, '$.count') AS INT64) AS hits
               FROM UNNEST(JSON_QUERY_ARRAY(j, '$.openings')) AS e) AS openings
  FROM UNNEST(JSON_QUERY_ARRAY(@items)) AS j
) AS source
ON destination.digest = source.digest
WHEN NOT MATCHED THEN
  INSERT (digest, original_name, received, words, sentences, mean_words,
          median_words, sd, peak, terms, openings, run_id)
  VALUES (source.digest, source.original_name, source.received, source.words,
          source.sentences, source.mean_words, source.median_words,
          source.sd, source.peak, source.terms, source.openings, @run);
SET new_rows = @@row_count;
INSERT INTO `__DATA__.editions` (run_id, published, cause, added)
VALUES (@run, TIMESTAMP(@stamp), @cause, new_rows);
COMMIT TRANSACTION;
SELECT new_rows AS added;
