import sqlite3

from config import DB_PATH

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    return conn, cursor

def create_db_with_schema():
    conn, cursor = get_db_connection()
    with open("db/schema.sql", "r") as f:
        schema = f.read()
        cursor.executescript(schema)
        conn.commit()
        conn.close()