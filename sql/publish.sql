CREATE TABLE IF NOT EXISTS labels (
  digest TEXT PRIMARY KEY, original_name TEXT, received TEXT,
  words INTEGER, sentences INTEGER, mean_words REAL, median_words REAL,
  sd REAL, peak INTEGER, terms TEXT, openings TEXT, run_id TEXT
);
CREATE TABLE IF NOT EXISTS editions (
  run_id TEXT PRIMARY KEY, published TEXT, cause TEXT, added INTEGER
);
INSERT OR IGNORE INTO labels
SELECT value->>'digest',value->>'original_name',value->>'received',
       value->>'words',value->>'sentences',value->>'mean_words',
       value->>'median_words',value->>'sd',value->>'peak',
       value->'terms',value->'openings',$run
FROM json_each($items);
INSERT INTO editions VALUES ($run,$stamp,$cause,changes());
