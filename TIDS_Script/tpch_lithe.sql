-- =================================================================
-- Query ID: TPCH1
-- =================================================================
/* q1 */
SELECT l_returnflag,
       l_linestatus,
       sum(l_quantity) as sum_qty,
       sum(l_extendedprice) as sum_base_price,
       sum(l_extendedprice * (1 - l_discount)) as sum_disc_price,
       sum(l_extendedprice * (1 - l_discount) * (1 + l_tax)) as sum_charge,
       avg(l_quantity) as avg_qty,
       avg(l_extendedprice) as avg_price,
       avg(l_discount) as avg_disc,
       count(*) as count_order
FROM lineitem
WHERE l_shipdate <= DATE '1998-12-01' - INTERVAL '90' DAY
GROUP BY l_returnflag,
         l_linestatus
ORDER BY l_returnflag,
         l_linestatus;

-- =================================================================
-- Query ID: TPCH2
-- =================================================================
/* q2 */ WITH europe_suppliers AS
  (SELECT s.s_suppkey,
          s.s_acctbal,
          s.s_name,
          s.s_address,
          s.s_phone,
          s.s_comment,
          n.n_name
   FROM supplier s
   JOIN nation n ON n.n_nationkey = s.s_nationkey
   JOIN region r ON r.r_regionkey = n.n_regionkey
   WHERE r.r_name = 'EUROPE' ),
              min_cost AS
  (SELECT ps.ps_partkey,
          MIN(ps.ps_supplycost) AS min_supplycost
   FROM partsupp ps
   JOIN europe_suppliers es ON es.s_suppkey = ps.ps_suppkey
   GROUP BY ps.ps_partkey)
SELECT es.s_acctbal,
       es.s_name,
       es.n_name,
       p.p_partkey,
       p.p_mfgr,
       es.s_address,
       es.s_phone,
       es.s_comment
FROM part p
JOIN min_cost mc ON mc.ps_partkey = p.p_partkey
JOIN partsupp ps ON ps.ps_partkey = p.p_partkey
AND ps.ps_supplycost = mc.min_supplycost
JOIN europe_suppliers es ON es.s_suppkey = ps.ps_suppkey
WHERE p.p_size = 15
  AND p.p_type LIKE '%BRASS'
ORDER BY es.s_acctbal DESC,
         es.n_name,
         es.s_name,
         p.p_partkey
LIMIT 100;

-- =================================================================
-- Query ID: TPCH3
-- =================================================================
/* q3 */
SELECT l_orderkey,
       sum(l_extendedprice * (1 - l_discount)) as revenue,
       o_orderdate,
       o_shippriority
FROM customer,
     orders,
     lineitem
WHERE c_mktsegment = 'BUILDING'
  AND c_custkey = o_custkey
  AND l_orderkey = o_orderkey
  AND o_orderdate < DATE '1995-03-15'
  AND l_shipdate > DATE '1995-03-15'
GROUP BY l_orderkey,
         o_orderdate,
         o_shippriority
ORDER BY revenue DESC,
         o_orderdate
LIMIT 10;

-- =================================================================
-- Query ID: TPCH4
-- =================================================================
/* q4 */
SELECT o_orderpriority,
       count(*) as order_count
FROM orders
WHERE o_orderdate >= DATE '1993-07-01'
  AND o_orderdate < DATE '1993-07-01' + INTERVAL '3' MONTH
  AND EXISTS
    (SELECT *
     FROM lineitem
     WHERE l_orderkey = o_orderkey
       AND l_commitdate < l_receiptdate)
GROUP BY o_orderpriority
ORDER BY o_orderpriority;

-- =================================================================
-- Query ID: TPCH5
-- =================================================================
/* q5 */
SELECT n_name,
       sum(l_extendedprice * (1 - l_discount)) as revenue
FROM customer,
     orders,
     lineitem,
     supplier,
     nation,
     region
WHERE c_custkey = o_custkey
  AND l_orderkey = o_orderkey
  AND l_suppkey = s_suppkey
  AND c_nationkey = s_nationkey
  AND s_nationkey = n_nationkey
  AND n_regionkey = r_regionkey
  AND r_name = 'ASIA'
  AND o_orderdate >= DATE '1994-01-01'
  AND o_orderdate < DATE '1994-01-01' + INTERVAL '1' YEAR
GROUP BY n_name
ORDER BY revenue DESC;

-- =================================================================
-- Query ID: TPCH6
-- =================================================================
/* q6 */
SELECT sum(l_extendedprice * l_discount) as revenue
FROM lineitem
WHERE l_shipdate >= DATE '1994-01-01'
  AND l_shipdate < DATE '1994-01-01' + INTERVAL '1' YEAR
  AND l_discount BETWEEN 0.05 AND 0.07
  AND l_quantity < 24;

-- =================================================================
-- Query ID: TPCH7
-- =================================================================
/* q7 */
SELECT n1.n_name AS supp_nation,
       n2.n_name AS cust_nation,
       EXTRACT(YEAR
               FROM l.l_shipdate) AS l_year,
       SUM(l.l_extendedprice * (1 - l.l_discount)) AS revenue
FROM lineitem l
JOIN orders o ON o.o_orderkey = l.l_orderkey
JOIN customer c ON c.c_custkey = o.o_custkey
JOIN supplier s ON s.s_suppkey = l.l_suppkey
JOIN nation n1 ON n1.n_nationkey = s.s_nationkey
JOIN nation n2 ON n2.n_nationkey = c.c_nationkey
WHERE l.l_shipdate >= DATE '1995-01-01'
  AND l.l_shipdate < DATE '1997-01-01'
  AND ((n1.n_name = 'FRANCE'
        AND n2.n_name = 'GERMANY')
       OR (n1.n_name = 'GERMANY'
           AND n2.n_name = 'FRANCE'))
GROUP BY n1.n_name,
         n2.n_name,
         EXTRACT(YEAR
                 FROM l.l_shipdate)
ORDER BY supp_nation,
         cust_nation,
         l_year;

-- =================================================================
-- Query ID: TPCH8
-- =================================================================
/* q8 */
SELECT EXTRACT(YEAR
               FROM o.o_orderdate) AS o_year,
       SUM(CASE
               WHEN n2.n_name = 'BRAZIL' THEN l.l_extendedprice * (1 - l.l_discount)
               ELSE 0
           END) / SUM(l.l_extendedprice * (1 - l.l_discount)) AS mkt_share
FROM lineitem l
JOIN orders o ON o.o_orderkey = l.l_orderkey
JOIN customer c ON c.c_custkey = o.o_custkey
JOIN nation n1 ON n1.n_nationkey = c.c_nationkey
JOIN region r ON r.r_regionkey = n1.n_regionkey
JOIN supplier s ON s.s_suppkey = l.l_suppkey
JOIN nation n2 ON n2.n_nationkey = s.s_nationkey
WHERE r.r_name = 'AMERICA'
  AND o.o_orderdate BETWEEN DATE '1995-01-01' AND DATE '1996-12-31'
  AND EXISTS
    (SELECT 1
     FROM part p
     WHERE p.p_partkey = l.l_partkey
       AND p.p_type = 'ECONOMY ANODIZED STEEL' )
GROUP BY EXTRACT(YEAR
                 FROM o.o_orderdate)
ORDER BY o_year;

-- =================================================================
-- Query ID: TPCH9
-- =================================================================
/* q9 */
SELECT n.n_name AS nation,
       extract(year
               from o.o_orderdate) AS o_year,
       sum(l.l_extendedprice * (1 - l.l_discount) - ps.ps_supplycost * l.l_quantity) AS sum_profit
FROM part p
JOIN lineitem l ON p.p_partkey = l.l_partkey
JOIN partsupp ps ON ps.ps_partkey = l.l_partkey
AND ps.ps_suppkey = l.l_suppkey
JOIN supplier s ON s.s_suppkey = l.l_suppkey
JOIN orders o ON o.o_orderkey = l.l_orderkey
JOIN nation n ON n.n_nationkey = s.s_nationkey
WHERE p.p_name LIKE '%green%'
GROUP BY n.n_name,
         extract(year
                 from o.o_orderdate)
ORDER BY n.n_name,
         o_year DESC;

-- =================================================================
-- Query ID: TPCH10
-- =================================================================
/* q10 */
SELECT c_custkey,
       c_name,
       sum(l_extendedprice * (1 - l_discount)) as revenue,
       c_acctbal,
       n_name,
       c_address,
       c_phone,
       c_comment
FROM customer,
     orders,
     lineitem,
     nation
WHERE c_custkey = o_custkey
  AND l_orderkey = o_orderkey
  AND o_orderdate >= DATE '1993-10-01'
  AND o_orderdate < DATE '1993-10-01' + INTERVAL '3' MONTH
  AND l_returnflag = 'R'
  AND c_nationkey = n_nationkey
GROUP BY c_custkey,
         c_name,
         c_acctbal,
         c_phone,
         n_name,
         c_address,
         c_comment
ORDER BY revenue DESC
LIMIT 20;

-- =================================================================
-- Query ID: TPCH11
-- =================================================================
/* q11 optimized: avoid repeating the same join+aggregation twice */ WITH germany_partsupp AS
  (SELECT ps.ps_partkey,
          (ps.ps_supplycost * ps.ps_availqty) AS extended_value
   FROM partsupp ps
   JOIN supplier s ON s.s_suppkey = ps.ps_suppkey
   JOIN nation n ON n.n_nationkey = s.s_nationkey
   WHERE n.n_name = 'GERMANY' ),
                                                                          part_totals AS
  (SELECT ps_partkey,
          SUM(extended_value) AS value
   FROM germany_partsupp
   GROUP BY ps_partkey),
                                                                          threshold AS
  (SELECT SUM(extended_value) * 0.0001 AS min_value
   FROM germany_partsupp)
SELECT pt.ps_partkey,
       pt.value
FROM part_totals pt
CROSS JOIN threshold t
WHERE pt.value > t.min_value
ORDER BY pt.value DESC;

-- =================================================================
-- Query ID: TPCH12
-- =================================================================
/* q12 */
SELECT l.l_shipmode,
       COUNT(*) FILTER (
                        WHERE o.o_orderpriority IN ('1-URGENT', '2-HIGH')) AS high_line_count,
       COUNT(*) FILTER (
                        WHERE o.o_orderpriority NOT IN ('1-URGENT', '2-HIGH')) AS low_line_count
FROM lineitem AS l
JOIN orders AS o ON o.o_orderkey = l.l_orderkey
WHERE l.l_shipmode IN ('MAIL',
                       'SHIP')
  AND l.l_commitdate < l.l_receiptdate
  AND l.l_shipdate < l.l_commitdate
  AND l.l_receiptdate >= DATE '1994-01-01'
  AND l.l_receiptdate < DATE '1995-01-01'
GROUP BY l.l_shipmode
ORDER BY l.l_shipmode ;

-- =================================================================
-- Query ID: TPCH13
-- =================================================================
/* q13 (latency-optimized, semantically equivalent) */ WITH filtered_orders AS
  (SELECT o_custkey
   FROM orders
   WHERE o_comment NOT LIKE '%special%requests%' ),
                                                            orders_per_customer AS
  (SELECT o_custkey,
          COUNT(*) AS c_count
   FROM filtered_orders
   GROUP BY o_custkey),
                                                            customer_counts AS
  (SELECT c.c_custkey,
          COALESCE(opc.c_count, 0) AS c_count
   FROM customer c
   LEFT JOIN orders_per_customer opc ON opc.o_custkey = c.c_custkey)
SELECT c_count,
       COUNT(*) AS custdist
FROM customer_counts
GROUP BY c_count
ORDER BY custdist DESC,
         c_count DESC ;

-- =================================================================
-- Query ID: TPCH14
-- =================================================================
/* q14 */
SELECT 100.00 * sum(case
                        when p_type like 'PROMO%' then l_extendedprice * (1 - l_discount)
                        else 0
                    end) / sum(l_extendedprice * (1 - l_discount)) as promo_revenue
FROM lineitem,
     part
WHERE l_partkey = p_partkey
  AND l_shipdate >= DATE '1995-09-01'
  AND l_shipdate < DATE '1995-09-01' + INTERVAL '1' MONTH;

-- =================================================================
-- Query ID: TPCH15
-- =================================================================
/* q15 */ WITH revenue AS
  (SELECT l_suppkey AS supplier_no,
          SUM(l_extendedprice * (1 - l_discount)) AS total_revenue
   FROM lineitem
   WHERE l_shipdate >= DATE '1996-01-01'
     AND l_shipdate < DATE '1996-01-01' + INTERVAL '3 months'
   GROUP BY l_suppkey)
SELECT s.s_suppkey,
       s.s_name,
       s.s_address,
       s.s_phone,
       r.total_revenue
FROM revenue r
JOIN supplier s ON s.s_suppkey = r.supplier_no
ORDER BY r.total_revenue DESC,
         s.s_suppkey FETCH FIRST 1 ROW WITH TIES ;

-- =================================================================
-- Query ID: TPCH16
-- =================================================================
/* q16 */
SELECT p_brand,
       p_type,
       p_size,
       count(distinct ps_suppkey) as supplier_cnt
FROM partsupp,
     part
WHERE p_partkey = ps_partkey
  AND p_brand <> 'Brand#45'
  AND p_type not like 'MEDIUM POLISHED%'
  AND p_size in (49,
                 14,
                 23,
                 45,
                 19,
                 3,
                 36,
                 9)
  AND ps_suppkey not in
    (SELECT s_suppkey
     FROM supplier
     WHERE s_comment like '%Customer%Complaints%')
GROUP BY p_brand,
         p_type,
         p_size
ORDER BY supplier_cnt DESC,
         p_brand,
         p_type,
         p_size;

-- =================================================================
-- Query ID: TPCH17
-- =================================================================
/* q17 */
SELECT SUM(l.l_extendedprice) / 7.0 AS avg_yearly
FROM part p
JOIN
  (SELECT l_partkey,
          AVG(l_quantity) AS avg_qty
   FROM lineitem
   GROUP BY l_partkey) a ON a.l_partkey = p.p_partkey
JOIN lineitem l ON l.l_partkey = p.p_partkey
WHERE p.p_brand = 'Brand#23'
  AND p.p_container = 'MED BOX'
  AND l.l_quantity < 0.2 * a.avg_qty ;

-- =================================================================
-- Query ID: TPCH18
-- =================================================================
/* q18 */
SELECT c_name,
       c_custkey,
       o_orderkey,
       o_orderdate,
       o_totalprice,
       SUM(l_quantity) AS sum_l_quantity
FROM customer
JOIN orders ON c_custkey = o_custkey
JOIN lineitem ON o_orderkey = l_orderkey
GROUP BY c_name,
         c_custkey,
         o_orderkey,
         o_orderdate,
         o_totalprice
HAVING SUM(l_quantity) > 300
ORDER BY o_totalprice DESC,
         o_orderdate
LIMIT 100 ;

-- =================================================================
-- Query ID: TPCH19
-- =================================================================
/* q19 */
SELECT sum(CASE
               WHEN (p_brand = 'Brand#12'
                     AND p_container IN ('SM CASE', 'SM BOX', 'SM PACK', 'SM PKG')
                     AND l_quantity >= 1
                     AND l_quantity <= 11
                     AND p_size BETWEEN 1 AND 5)
                    OR (p_brand = 'Brand#23'
                        AND p_container IN ('MED BAG', 'MED BOX', 'MED PKG', 'MED PACK')
                        AND l_quantity >= 10
                        AND l_quantity <= 20
                        AND p_size BETWEEN 1 AND 10)
                    OR (p_brand = 'Brand#34'
                        AND p_container IN ('LG CASE', 'LG BOX', 'LG PACK', 'LG PKG')
                        AND l_quantity >= 20
                        AND l_quantity <= 30
                        AND p_size BETWEEN 1 AND 15) THEN l_extendedprice * (1 - l_discount)
               ELSE 0
           END) AS revenue
FROM lineitem
JOIN part ON p_partkey = l_partkey
WHERE l_shipmode IN ('AIR',
                     'AIR REG')
  AND l_shipinstruct = 'DELIVER IN PERSON' ;

-- =================================================================
-- Query ID: TPCH20
-- =================================================================
/* q20 */
SELECT s_name,
       s_address
FROM supplier,
     nation
WHERE s_suppkey in
    (SELECT ps_suppkey
     FROM partsupp
     WHERE ps_partkey in
         (SELECT p_partkey
          FROM part
          WHERE p_name like 'forest%')
       AND ps_availqty >
         (SELECT 0.5 * sum(l_quantity)
          FROM lineitem
          WHERE l_partkey = ps_partkey
            AND l_suppkey = ps_suppkey
            AND l_shipdate >= DATE '1994-01-01'
            AND l_shipdate < DATE '1994-01-01' + INTERVAL '1' YEAR))
  AND s_nationkey = n_nationkey
  AND n_name = 'CANADA'
ORDER BY s_name;

-- =================================================================
-- Query ID: TPCH21
-- =================================================================
/* q21 */
SELECT s_name,
       count(*) as numwait
FROM supplier,
     lineitem l1,
     orders,
     nation
WHERE s_suppkey = l1.l_suppkey
  AND o_orderkey = l1.l_orderkey
  AND o_orderstatus = 'F'
  AND l1.l_receiptdate > l1.l_commitdate
  AND EXISTS
    (SELECT *
     FROM lineitem l2
     WHERE l2.l_orderkey = l1.l_orderkey
       AND l2.l_suppkey <> l1.l_suppkey)
  AND NOT EXISTS
    (SELECT *
     FROM lineitem l3
     WHERE l3.l_orderkey = l1.l_orderkey
       AND l3.l_suppkey <> l1.l_suppkey
       AND l3.l_receiptdate > l3.l_commitdate)
  AND s_nationkey = n_nationkey
  AND n_name = 'SAUDI ARABIA'
GROUP BY s_name
ORDER BY numwait DESC,
         s_name
LIMIT 100;

-- =================================================================
-- Query ID: TPCH22
-- =================================================================
/* q22 */
SELECT substring(c.c_phone
                 from 1
                 for 2) AS cntrycode,
       count(*) AS numcust,
       sum(c.c_acctbal) AS totacctbal
FROM customer c
WHERE substring(c.c_phone
                from 1
                for 2) in ('13',
                           '31',
                           '23',
                           '29',
                           '30',
                           '18',
                           '17')
  AND c.c_acctbal >
    (SELECT avg(CASE
                    WHEN c2.c_acctbal > 0.00 THEN c2.c_acctbal
                END)
     FROM customer c2
     WHERE substring(c2.c_phone
                     from 1
                     for 2) in ('13',
                                '31',
                                '23',
                                '29',
                                '30',
                                '18',
                                '17') )
  AND NOT EXISTS
    (SELECT 1
     FROM orders o
     WHERE o.o_custkey = c.c_custkey )
GROUP BY substring(c.c_phone
                   from 1
                   for 2)
ORDER BY cntrycode ;
