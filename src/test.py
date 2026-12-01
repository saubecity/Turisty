from database.connection import get_db


with get_db() as conn:
    cur = conn.execute("select * from Attraction limit 5;")
    for row in cur.fetchall():
        print(row["NameAttraction"])
