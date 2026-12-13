import duckdb

con = duckdb.connect("finopsflow.duckdb")
con.execute("CREATE OR REPLACE TABLE t AS SELECT range AS id FROM range(10000000)")
print(con.execute("SELECT COUNT(*), SUM(id) FROM t").fetchall())