"""Synthetic manual search demo. Requires SQLite with the FTS5 trigram tokenizer."""

import sqlite3

db = sqlite3.connect(":memory:")
db.execute("CREATE VIRTUAL TABLE manual USING fts5(body, tokenize='trigram')")
db.execute("INSERT INTO manual VALUES (?)", ("냉각수 온도를 확인하세요.",))
print("SQLite", sqlite3.sqlite_version)
for term in ("냉각수", "냉각", "윤활"):
    indexed = db.execute("SELECT count(*) FROM manual WHERE manual MATCH ?", (term,)).fetchone()[0]
    direct = db.execute("SELECT count(*) FROM manual WHERE instr(body, ?) > 0", (term,)).fetchone()[0]
    print(f"{term}  MATCH {indexed}건  instr {direct}건")
db.close()
