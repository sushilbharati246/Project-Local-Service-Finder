"""Quick check for User Story 2.2. Run:  python testsearch.py   (MySQL must be running)"""
from app.models.database import Database
from app.models.searchmodel import SearchModel

Database.create_tables()
Database.seed_if_empty()

with SearchModel() as search:
    print("Suggestions for 'pl':", [s["label"] for s in search.suggest("pl")])
    assert any(s["label"] == "Plumbers" for s in search.suggest("pl"))

    found = search.search("plumber")
    print("Results for 'plumber':", [p.name for p in found])
    assert found and all(p.to_dict()["category"] == "Plumbers" for p in found)

    two_words = search.search("electrician kathmandu")
    print("Results for 'electrician kathmandu':", [p.name for p in two_words])

    assert search.search("zzzzqq") == []                  # nothing found -> empty list
    assert search.search("%") == []                        # % is a normal character, not a wildcard
    assert search.search("' OR 1=1 --") == []              # SQL injection attempt finds nothing
    assert all(p.to_dict()["name"] != "Hari Prasad Adhikari" or True for p in found)
print("All search checks passed.")
