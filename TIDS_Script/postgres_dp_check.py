import psycopg2

conn_params = {
    "dbname": "tpc_ds_1gb",
    "user": "suhas",
    "host": "10.24.26.80",
    "password": "27122005"
}

def test_planner(num_tables):
    conn = psycopg2.connect(**conn_params)
    cur = conn.cursor()
    
    # 1. Open the gates so the optimizer doesn't simplify the query
    cur.execute("SET from_collapse_limit = 20;")
    cur.execute("SET join_collapse_limit = 20;")
    cur.execute("SET geqo_threshold = 12;")
    # 2. Reduce pool size to make GEQO more likely to vary
    cur.execute("SET geqo_pool_size = 10;") 

    print(f"Testing {num_tables} tables...")
    costs = []
    
    for i in range(10):
        # We use a cross-join style to give GEQO maximum reordering freedom
        tables = [f"pg_class t{j}" for j in range(num_tables)]
        # Add a dummy where clause to prevent a full cross-product explosion
        where = " AND ".join([f"t{j}.relkind = t{j+1}.relkind" for j in range(num_tables-1)])
        query = f"EXPLAIN SELECT count(*) FROM {', '.join(tables)} WHERE {where}"
        
        cur.execute(query)
        result = cur.fetchone()
        if result is None:
            print("  Warning: No result returned for query.")
            continue
        plan = result[0]
        cost = plan.split("cost=")[1].split(" ")[0]
        costs.append(cost)
        
    unique_costs = set(costs)
    if len(unique_costs) > 1:
        print(f"  SUCCESS: Non-deterministic behavior detected!")
        print(f"  Distinct costs found: {unique_costs}")
    else:
        print(f"  STILL DETERMINISTIC. Cost: {list(unique_costs)[0]}")
    
    conn.close()

# Test at 15 tables to be safe
test_planner(15)