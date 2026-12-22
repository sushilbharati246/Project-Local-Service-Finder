from app.models.database import Database

# 0. Make sure the database and tables exist
Database.create_tables()

db = Database()

# 1. Simple query
print(db.fetch_one("SELECT 1 AS ok"))

# 2. Parameterized query: the value is passed separately
print(db.fetch_one("SELECT %s AS name", ("Ali",)))

# 3. Private connection: outside code cannot reach it
try:
    print(db.__connection)
except AttributeError:
    print("Cannot access __connection - it is private!")

# 4. The tables of User Story 10.1 exist
print([list(row.values())[0] for row in db.fetch_all("SHOW TABLES")])

db.close()
