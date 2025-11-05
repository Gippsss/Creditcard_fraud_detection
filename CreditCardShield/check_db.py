import os
import sys
import psycopg2

# Print all environment variables related to the database
print("DATABASE_URL:", os.environ.get("DATABASE_URL"))
print("PGHOST:", os.environ.get("PGHOST"))
print("PGPORT:", os.environ.get("PGPORT"))
print("PGUSER:", os.environ.get("PGUSER"))
print("PGPASSWORD:", os.environ.get("PGPASSWORD"))
print("PGDATABASE:", os.environ.get("PGDATABASE"))

# Try to connect using individual parameters
try:
    conn = psycopg2.connect(
        host=os.environ.get("PGHOST"),
        port=os.environ.get("PGPORT"),
        user=os.environ.get("PGUSER"),
        password=os.environ.get("PGPASSWORD"),
        database=os.environ.get("PGDATABASE"),
        sslmode="require"
    )
    print("Connected successfully using individual parameters!")
    conn.close()
except Exception as e:
    print("Error connecting using individual parameters:", e)

# Try to connect using DATABASE_URL
try:
    conn = psycopg2.connect(os.environ.get("DATABASE_URL"))
    print("Connected successfully using DATABASE_URL!")
    conn.close()
except Exception as e:
    print("Error connecting using DATABASE_URL:", e)