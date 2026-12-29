CREATE TABLE IF NOT EXISTS labels (
    digest VARCHAR PRIMARY KEY, original_name VARCHAR, received TIMESTAMPTZ,
    words INTEGER, sentences INTEGER, mean_words DOUBLE, median_words DOUBLE,
    sd DOUBLE, peak INTEGER, terms JSON, openings JSON, run_id VARCHAR
);
CREATE TABLE IF NOT EXISTS editions (
    run_id VARCHAR PRIMARY KEY, published TIMESTAMPTZ,
    cause VARCHAR, added INTEGER
);
INSERT INTO labels
SELECT f.*, $run FROM unnest(from_json($items::JSON, '[
  {"digest":"VARCHAR","original_name":"VARCHAR","received":"TIMESTAMPTZ",
   "words":"INTEGER","sentences":"INTEGER","mean_words":"DOUBLE",
   "median_words":"DOUBLE","sd":"DOUBLE","peak":"INTEGER",
   "terms":"JSON","openings":"JSON"}]')) AS source(f)
ON CONFLICT DO NOTHING;
INSERT INTO editions
SELECT $run, $stamp::TIMESTAMPTZ, $cause, count(*)
FROM labels WHERE run_id = $run;
