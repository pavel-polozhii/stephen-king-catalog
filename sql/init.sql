-- Makes the helpers and the two collecting tables every later file writes into.
CREATE MACRO month_index(m) AS CAST(substr(m, 1, 4) AS INTEGER) * 12 + CAST(substr(m, 6, 2) AS INTEGER);
CREATE TABLE problems (text VARCHAR);
CREATE TABLE candidates (kind VARCHAR, "key" VARCHAR, detail VARCHAR);
