-- Drop the IVFFlat indexes and fall back to exact nearest-neighbour search.
--
-- Both indexes were created on empty tables with lists = 100. IVFFlat learns its
-- lists from the rows present at creation, and each query scans only one list by
-- default, so searches silently missed most of the true neighbours. These tables
-- hold hundreds of rows: a full scan is exact and takes milliseconds.
DROP INDEX IF EXISTS threat_patterns_embedding_idx;
DROP INDEX IF EXISTS threat_report_summaries_embedding_idx;
