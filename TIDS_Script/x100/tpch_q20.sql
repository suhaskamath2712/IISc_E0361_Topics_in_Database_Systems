-- =================================================================
-- Query ID: Original
-- Cost: 186,107,586,481.29
-- =================================================================
SELECT s_name,s_address
FROM supplier,nation
WHERE s_suppkey in
    (SELECT ps_suppkey
     FROM partsupp
     WHERE ps_partkey in
         (SELECT p_partkey
          FROM part
          WHERE p_name like 'forest%' )
       AND ps_availqty >
         (SELECT 0.5 * sum(l_quantity)
          FROM lineitem
          WHERE l_partkey = ps_partkey
            AND l_suppkey = ps_suppkey
            AND l_shipdate >= DATE '1994-01-01'
            AND l_shipdate < DATE '1994-01-01' + INTERVAL '1' YEAR ) )
  AND s_nationkey = n_nationkey
  AND n_name = 'CANADA'
ORDER BY s_name;

-- =================================================================
-- Query ID: Additional filter on lineitem
-- Cost: 191,809,994,481.29 Cost increase :|
-- =================================================================
SELECT s_name,s_address
FROM supplier,nation
WHERE s_suppkey in
    (SELECT ps_suppkey
     FROM partsupp
     WHERE ps_partkey in
         (SELECT p_partkey
          FROM part
          WHERE p_name like 'forest%' )
      AND ps_availqty >
         (SELECT 0.5 * sum(l_quantity)
          FROM lineitem
          WHERE l_partkey = ps_partkey
            AND l_suppkey = ps_suppkey
            AND l_shipdate >= DATE '1994-01-01'
            AND l_shipdate < DATE '1995-01-01'
            AND l_partkey IN (SELECT p_partkey FROM part WHERE p_name like 'forest%'))
    )
  AND s_nationkey = n_nationkey
  AND n_name = 'CANADA'
ORDER BY s_name;

-- =================================================================
-- Query ID: Derived table for part
-- Cost: 186,148,394,238.43   (Slight) Cost increase :|
-- =================================================================
WITH filtered_part AS (SELECT p_partkey FROM part WHERE p_name like 'forest%')
SELECT s_name,s_address
FROM supplier,nation
WHERE s_suppkey in
    (SELECT ps_suppkey
     FROM partsupp
     WHERE ps_partkey in (SELECT p_partkey FROM filtered_part)
      AND ps_availqty >
         (SELECT 0.5 * sum(l_quantity)
          FROM lineitem
          WHERE l_partkey = ps_partkey
            AND l_suppkey = ps_suppkey
            AND l_shipdate >= DATE '1994-01-01'
            AND l_shipdate < DATE '1995-01-01'
            AND l_partkey IN (SELECT p_partkey FROM filtered_part))
    )
  AND s_nationkey = n_nationkey
  AND n_name = 'CANADA'
ORDER BY s_name;

-- =================================================================
-- Query ID: Derived table for lineitem
-- Cost: 186,148,394,238.43   (Slight) Cost increase :|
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
SELECT s_name,s_address
FROM supplier,nation
WHERE s_suppkey in
    (SELECT ps_suppkey
     FROM partsupp
     WHERE ps_partkey in (SELECT p_partkey FROM filtered_part)
      AND ps_availqty >
         (SELECT half_sum_l_quantity
          FROM filtered_lineitem
          WHERE l_partkey = ps_partkey
            AND l_suppkey = ps_suppkey)
    )
  AND s_nationkey = n_nationkey
  AND n_name = 'CANADA'
ORDER BY s_name;

-- =================================================================
-- Query ID: Change subquery to inner join between partsupp and lineitem (filtered)
-- Cost: 189008.95   Cost decrease of around 1M times! :)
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
SELECT s_name,s_address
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

-- =================================================================
-- Query ID: Replaced inner join conditions with explicit WHERE filters 
-- Cost: 240742.32 (around 773226 times from original!) :)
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
SELECT s_name,s_address
FROM supplier INNER JOIN nation ON supplier.s_nationkey = nation.n_nationkey AND n_name = 'CANADA'
WHERE EXISTS
    (
     SELECT ps_suppkey
     FROM partsupp INNER JOIN filtered_lineitem
          ON partsupp.ps_partkey = filtered_lineitem.l_partkey
          AND partsupp.ps_suppkey = filtered_lineitem.l_suppkey
      WHERE ps_partkey in (SELECT p_partkey FROM filtered_part)
          AND partsupp.ps_availqty > filtered_lineitem.half_sum_l_quantity
          AND ps_suppkey = s_suppkey
     )
ORDER BY s_name;

-- =================================================================
-- Query ID: Derived table for part keys
-- Cost: 186107586481.29    //no cost decrease :(
-- =================================================================
SELECT s_name,s_address
FROM supplier,nation
WHERE s_suppkey in
    (WITH t1 AS (SELECT p_partkey
          FROM part
          WHERE p_name like 'forest%')
     SELECT ps_suppkey
     FROM partsupp
     WHERE ps_partkey in (SELECT p_partkey FROM t1)
       AND ps_availqty >
         (SELECT 0.5 * sum(l_quantity)
          FROM lineitem
          WHERE l_partkey = ps_partkey
            AND l_suppkey = ps_suppkey
            AND l_shipdate >= DATE '1994-01-01'
            AND l_shipdate < DATE '1995-01-01'))
  AND s_nationkey = n_nationkey
  AND n_name = 'CANADA'
ORDER BY s_name;

-- =================================================================
-- Query ID: Explicit inner join
-- Cost: 186107586481.29    //no cost decrease :(
-- =================================================================
SELECT s_name,s_address
FROM supplier INNER JOIN nation ON supplier.s_nationkey = nation.n_nationkey AND n_name = 'CANADA'
WHERE s_suppkey in
    (WITH t1 AS (SELECT p_partkey
          FROM part
          WHERE p_name like 'forest%')
     SELECT ps_suppkey
     FROM partsupp
     WHERE ps_partkey in (SELECT p_partkey FROM t1)
       AND ps_availqty >
         (SELECT 0.5 * sum(l_quantity)
          FROM lineitem
          WHERE l_partkey = ps_partkey
            AND l_suppkey = ps_suppkey
            AND l_shipdate >= DATE '1994-01-01'
            AND l_shipdate < DATE '1995-01-01'))
ORDER BY s_name;

-- =================================================================
-- Query ID: Pre-filtered lineitem
-- Cost: 186107586481.29    //no cost decrease :(
-- =================================================================
WITH filtered_lineitem AS (
    SELECT l_partkey, l_suppkey, 0.5*sum(l_quantity) AS half_sum_l_quantity
    FROM lineitem
    WHERE l_shipdate >= DATE '1994-01-01'
      AND l_shipdate < DATE '1995-01-01'
    GROUP BY l_partkey, l_suppkey
),
t1 AS (SELECT p_partkey
          FROM part
          WHERE p_name like 'forest%'),
SELECT s_name,s_address
FROM supplier INNER JOIN nation ON supplier.s_nationkey = nation.n_nationkey AND n_name = 'CANADA'
WHERE s_suppkey in
    (
     SELECT ps_suppkey
     FROM partsupp
     WHERE ps_partkey in (SELECT p_partkey FROM t1)
       AND ps_availqty >
         (SELECT half_sum_l_quantity
          FROM filtered_lineitem
          WHERE l_partkey = ps_partkey
            AND l_suppkey = ps_suppkey))
ORDER BY s_name;

-- =================================================================
-- Query ID: Pre-filtered nation & further prefiltered lineitem
-- Cost: 186107586481.29    //no cost decrease :(
-- =================================================================
WITH filtered_part AS (SELECT p_partkey
          FROM part
          WHERE p_name like 'forest%'),
filtered_lineitem AS (
    SELECT l_partkey, l_suppkey, 0.5*sum(l_quantity) AS half_sum_l_quantity
    FROM lineitem
    WHERE l_shipdate >= DATE '1994-01-01'
      AND l_shipdate < DATE '1995-01-01'
      AND l_partkey IN (SELECT p_partkey FROM filtered_part)
    GROUP BY l_partkey, l_suppkey
),
filtered_nation AS (
    SELECT n_nationkey
    FROM nation
    WHERE n_name = 'CANADA'
)
SELECT s_name,s_address
FROM supplier INNER JOIN filtered_nation ON supplier.s_nationkey = filtered_nation.n_nationkey
WHERE s_suppkey in
    (
     SELECT ps_suppkey
     FROM partsupp
     WHERE ps_partkey in (SELECT p_partkey FROM filtered_part)
       AND ps_availqty >
         (SELECT half_sum_l_quantity
          FROM filtered_lineitem
          WHERE l_partkey = ps_partkey
            AND l_suppkey = ps_suppkey))
ORDER BY s_name;

-- =================================================================
-- Query ID: Pre-filtered partsupp
-- Cost: 186148402238.43    //no cost decrease :(
-- =================================================================
WITH filtered_part AS (SELECT p_partkey
          FROM part
          WHERE p_name like 'forest%'),
filtered_lineitem AS (
    SELECT l_partkey, l_suppkey, 0.5*sum(l_quantity) AS half_sum_l_quantity
    FROM lineitem
    WHERE l_shipdate >= DATE '1994-01-01'
      AND l_shipdate < DATE '1995-01-01'
      AND l_partkey IN (SELECT p_partkey FROM filtered_part)
    GROUP BY l_partkey, l_suppkey
),
filtered_nation AS (
    SELECT n_nationkey
    FROM nation
    WHERE n_name = 'CANADA'
),
filtered_partsupp AS (
    SELECT ps_partkey, ps_suppkey, ps_availqty
    FROM partsupp
    WHERE ps_partkey in (SELECT p_partkey FROM filtered_part)
)
SELECT s_name,s_address
FROM supplier INNER JOIN filtered_nation ON supplier.s_nationkey = filtered_nation.n_nationkey
WHERE s_suppkey in
    (
     SELECT ps_suppkey
     FROM filtered_partsupp
     WHERE ps_availqty >
         (SELECT half_sum_l_quantity
          FROM filtered_lineitem
          WHERE l_partkey = ps_partkey
            AND l_suppkey = ps_suppkey))
ORDER BY s_name;

-- =================================================================
-- Query ID: Removal of nested query & simplification
-- Cost: 2,453,085,290.65 (around 75 times from original!) :)
-- =================================================================
WITH filtered_part AS (SELECT p_partkey
          FROM part
          WHERE p_name like 'forest%'),
filtered_lineitem AS (
    SELECT l_partkey, l_suppkey, 0.5*sum(l_quantity) AS half_sum_l_quantity
    FROM lineitem
    WHERE l_shipdate >= DATE '1994-01-01'
      AND l_shipdate < DATE '1995-01-01'
      AND l_partkey IN (SELECT p_partkey FROM filtered_part)
    GROUP BY l_partkey, l_suppkey
)
SELECT s_name,s_address
FROM supplier INNER JOIN nation ON supplier.s_nationkey = nation.n_nationkey AND n_name = 'CANADA'
WHERE EXISTS
    (
     SELECT ps_suppkey
     FROM partsupp INNER JOIN filtered_lineitem
          ON partsupp.ps_partkey = filtered_lineitem.l_partkey
          AND partsupp.ps_suppkey = filtered_lineitem.l_suppkey
          AND ps_partkey in (SELECT p_partkey FROM filtered_part)
          AND ps_suppkey = s_suppkey
          AND partsupp.ps_availqty > filtered_lineitem.half_sum_l_quantity
     )
ORDER BY s_name;

-- =================================================================
-- Query ID: Replaced inner join conditions with explicit WHERE filters 
-- Cost: 240742.32 (around 773226 times from original!) :)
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
SELECT s_name,s_address
FROM supplier INNER JOIN nation ON supplier.s_nationkey = nation.n_nationkey AND n_name = 'CANADA'
WHERE EXISTS
    (
     SELECT ps_suppkey
     FROM partsupp INNER JOIN filtered_lineitem
          ON partsupp.ps_partkey = filtered_lineitem.l_partkey
          AND partsupp.ps_suppkey = filtered_lineitem.l_suppkey
      WHERE ps_partkey in (SELECT p_partkey FROM filtered_part)
          AND partsupp.ps_availqty > filtered_lineitem.half_sum_l_quantity
          AND ps_suppkey = s_suppkey
     )
ORDER BY s_name;

-- =================================================================
-- Query ID: Replaced inner join conditions with explicit WHERE filters 
-- Cost: 240742.32 (around 773226 times from original!) :)
--
-- We now know that removing predicates from the inner join condition
-- and putting them in the WHERE clause can significantly reduce the
-- cost of the query!

-- Does this also work with n_name = 'CANADA'?
-- No, this does not seem to have an effect on cost! Maybe it does 
-- iff the filter is referencing a column from another table (one 
-- that is not part of the join)?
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
SELECT s_name,s_address
FROM supplier INNER JOIN nation ON supplier.s_nationkey = nation.n_nationkey 
WHERE n_name = 'CANADA'
AND EXISTS
    (
     SELECT ps_suppkey
     FROM partsupp INNER JOIN filtered_lineitem
          ON partsupp.ps_partkey = filtered_lineitem.l_partkey
          AND partsupp.ps_suppkey = filtered_lineitem.l_suppkey
      WHERE ps_partkey in (SELECT p_partkey FROM filtered_part)
          AND partsupp.ps_availqty > filtered_lineitem.half_sum_l_quantity
          AND ps_suppkey = s_suppkey
     )
ORDER BY s_name;