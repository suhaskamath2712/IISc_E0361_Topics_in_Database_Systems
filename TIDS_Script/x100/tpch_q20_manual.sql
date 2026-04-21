-- =================================================================
-- Query ID: TPCH20
-- =================================================================
WITH filtered_part AS (SELECT p_partkey FROM part WHERE p_name like 'forest%'),
filtered_lineitem AS (
    SELECT l_partkey, l_suppkey, 0.5*sum(l_quantity) AS half_sum_l_quantity
    FROM lineitem
    WHERE l_shipdate >= DATE '1994-01-01'
      AND l_shipdate < DATE '1995-01-01'
      AND l_partkey IN (SELECT p_partkey FROM filtered_part)
    GROUP BY l_partkey, l_suppkey
)
SELECT s_name, s_address
FROM supplier,nation
WHERE s_suppkey in
    (SELECT ps_suppkey
     FROM partsupp INNER JOIN filtered_lineitem
          ON partsupp.ps_partkey = filtered_lineitem.l_partkey
          AND partsupp.ps_suppkey = filtered_lineitem.l_suppkey
      WHERE partsupp.ps_availqty > filtered_lineitem.half_sum_l_quantity
    )
  AND s_nationkey = n_nationkey
  AND n_name = 'CANADA'
ORDER BY s_name;