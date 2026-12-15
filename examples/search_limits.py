"""Optional synthetic counterexample for the manual search demo. No files or network."""

import sqlite3
from contextlib import closing

from search_demo import SENTENCES

EXTRA = "냉각수가 아닌 냉각팬 전원을 확인하세요."
CHECKS = {
    "MATCH": """SELECT rowid FROM manual WHERE manual MATCH '"냉각수" OR "쿨런트"' ORDER BY rowid""",
    "instr": "SELECT rowid FROM manual WHERE instr(body, '냉각수') OR instr(body, '쿨런트') ORDER BY rowid",
}


def main() -> None:
    print(f"SQLite {sqlite3.sqlite_version} · 같은 두 표기를 넣고 비교합니다.")
    with closing(sqlite3.connect(":memory:")) as db:
        try:
            db.execute("CREATE VIRTUAL TABLE manual USING fts5(body, tokenize='trigram')")
        except sqlite3.OperationalError as exc:
            raise SystemExit(
                f"FTS5 trigram을 열 수 없습니다. examples/search-decision.md에서 결과를 확인하세요. {exc}"
            ) from exc
        db.executemany("INSERT INTO manual VALUES (?)", [(text,) for text in SENTENCES])

        def compare(expected: list[int]) -> None:
            for name, sql in CHECKS.items():
                rows = [row[0] for row in db.execute(sql)]
                print(f"{name}  →  {rows}")
                if rows != expected:
                    raise SystemExit(f"관찰값 {expected}와 다릅니다. 이 환경에서 다시 확인하세요.")

        compare([1, 2])
        print(f"4번 추가 · {EXTRA}")
        db.execute("INSERT INTO manual VALUES (?)", (EXTRA,))
        compare([1, 2, 4])
    print("4번의 점검 대상은 냉각팬입니다. 두 방식 모두 냉각수라는 표기 때문에 4번을 포함했습니다.")


if __name__ == "__main__":
    main()
