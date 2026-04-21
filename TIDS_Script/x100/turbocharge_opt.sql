-- Increase the max number of workers (set this based on your CPU cores)
SET max_parallel_workers_per_gather = 8;

-- Tell the optimizer that firing up parallel workers is practically free
SET parallel_setup_cost = 10;
SET parallel_tuple_cost = 0.001;

-- Force parallelism even on smaller tables
SET min_parallel_table_scan_size = '1MB';

-- Crank up work_mem to ensure Hash operations don't spill to disk
SET work_mem = '1GB';

-- Tell the optimizer how brand and container correlate
CREATE STATISTICS part_brand_container_stats (dependencies) ON p_brand, p_container FROM part;
SET random_page_cost = 1.0;

-- Give the optimizer a realistic view of available RAM for caching
-- (Set this to about 75% of your total system RAM)
SET effective_cache_size = '12GB';
