WITH vocabulary AS (
  SELECT 'terms' kind, digest, value pair FROM labels, json_each(terms)
  UNION ALL
  SELECT 'openings', digest, value FROM labels, json_each(openings)
), ranked AS (
  SELECT kind, pair->>'term' term, count(DISTINCT digest) reach,
         sum(pair->>'count') hits
  FROM vocabulary GROUP BY kind,term
), results AS (
  SELECT kind, json_object('term',term,'labels',reach,'hits',hits) item,
         row_number() OVER (PARTITION BY kind ORDER BY reach DESC,hits DESC,term) pos
  FROM ranked
), history AS (
  SELECT json_object('run_id',run_id,'added',added,'trigger',cause,
                     'published',published) item
  FROM editions ORDER BY published DESC,run_id DESC LIMIT 8
)
SELECT count(*) labels, coalesce(sum(words),0) words,
       coalesce(sum(sentences),0) sentences,
       round(sum(words)*1.0/nullif(sum(sentences),0),2) mean,
       count(*) FILTER (WHERE peak>=20) lengthy,
       (SELECT json_group_array(json(item)) FROM
         (SELECT item FROM results WHERE kind='terms' AND pos<=8 ORDER BY pos)) terms,
       (SELECT json_group_array(json(item)) FROM
         (SELECT item FROM results WHERE kind='openings' AND pos<=8 ORDER BY pos)) openings,
       (SELECT json_group_array(json(item)) FROM history) runs
FROM labels;
