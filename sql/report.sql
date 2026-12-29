-- One statement gives the public gallery a consistent snapshot.
SELECT COUNT(*) AS labels, COALESCE(SUM(words), 0) AS words,
       COALESCE(SUM(sentences), 0) AS sentences,
       ROUND(SAFE_DIVIDE(SUM(words), SUM(sentences)), 2) AS mean,
       COUNTIF(peak >= 20) AS lengthy,
       ARRAY(
         SELECT AS STRUCT x.term, COUNT(*) AS labels, SUM(x.hits) AS hits
         FROM `__DATA__.labels`, UNNEST(terms) AS x
         GROUP BY x.term ORDER BY labels DESC, hits DESC, x.term LIMIT 8
       ) AS terms,
       ARRAY(
         SELECT AS STRUCT x.term, COUNT(*) AS labels, SUM(x.hits) AS hits
         FROM `__DATA__.labels`, UNNEST(openings) AS x
         GROUP BY x.term ORDER BY labels DESC, hits DESC, x.term LIMIT 8
       ) AS openings,
       ARRAY(
         SELECT AS STRUCT run_id,
                FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%SZ', published) AS published,
                cause AS `trigger`, added
         FROM `__DATA__.editions`
         ORDER BY published DESC, run_id DESC LIMIT 8
       ) AS runs
FROM `__DATA__.labels`;
