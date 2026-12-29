WITH vocabulary AS (
  SELECT 'terms' AS kind, digest, unnest(terms::JSON[]) AS pair FROM labels
  UNION ALL
  SELECT 'openings', digest, unnest(openings::JSON[]) FROM labels
), ranked AS (
  SELECT kind, pair->>'term' AS term, count(DISTINCT digest) AS labels,
         sum((pair->>'count')::INTEGER)::BIGINT AS hits
  FROM vocabulary GROUP BY kind, term
), summary AS (
  SELECT count(*) AS labels, coalesce(sum(words),0)::BIGINT AS words,
         coalesce(sum(sentences),0)::BIGINT AS sentences,
         round(sum(words)/nullif(sum(sentences),0),2) AS mean,
         count(*) FILTER (WHERE peak >= 20) AS lengthy
  FROM labels
)
SELECT summary.*,
  ARRAY(SELECT {term:term, labels:r.labels, hits:hits} FROM ranked r
        WHERE kind='terms' ORDER BY r.labels DESC, hits DESC, term LIMIT 8) AS terms,
  ARRAY(SELECT {term:term, labels:r.labels, hits:hits} FROM ranked r
        WHERE kind='openings' ORDER BY r.labels DESC, hits DESC, term LIMIT 8) AS openings,
  ARRAY(SELECT {run_id:run_id, added:added, "trigger":cause,
        published:strftime(published AT TIME ZONE 'UTC','%Y-%m-%dT%H:%M:%SZ')}
        FROM editions ORDER BY published DESC,run_id DESC LIMIT 8) AS runs
FROM summary;
