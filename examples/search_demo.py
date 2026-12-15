"""Synthetic, offline example. Only the operator knows which object '냉각' refers to."""

import sqlite3
from contextlib import closing

SENTENCES = (
    "냉각수 온도를 확인하세요.",
    "쿨런트 교환 주기를 확인하세요.",
    "냉각팬 전원을 확인하세요.",
)


def main() -> None:
    with closing(sqlite3.connect(":memory:")) as db:
        try:
            db.execute("CREATE VIRTUAL TABLE manual USING fts5(body, tokenize='trigram')")
        except sqlite3.OperationalError as exc:
            raise SystemExit(
                f"SQLite {sqlite3.sqlite_version}에서 FTS5 trigram을 열 수 없습니다. {exc}"
            ) from exc
        db.executemany("INSERT INTO manual VALUES (?)", [(text,) for text in SENTENCES])
        print(f"SQLite {sqlite3.sqlite_version} · FTS5 trigram · 가상 매뉴얼")
        for index, text in enumerate(SENTENCES, 1):
            print(f"{index}. {text}")

        def show(method: str, query: str, expected: list[int]) -> None:
            # The FTS expressions below contain only fixed, user-confirmed spellings.
            sql = (
                "SELECT rowid FROM manual WHERE manual MATCH ? ORDER BY rowid"
                if method == "MATCH"
                else "SELECT rowid FROM manual WHERE instr(body, ?) > 0 ORDER BY rowid"
            )
            rows = [row[0] for row in db.execute(sql, (query,))]
            print(f"{method}  {query}  →  {', '.join(map(str, rows)) or '없음'}")
            if rows != expected:
                raise SystemExit(f"예상한 문장 번호 {expected}와 다릅니다. 이 환경에서 다시 확인하세요.")

        print("\n목표는 냉각수 점검 문장 1, 2입니다.")
        show("MATCH", "냉각수", [1])
        show("MATCH", "냉각", [])
        show("instr", "냉각", [1, 3])

        print("\n사용자가 확인한 두 표기를 직접 넣습니다.")
        coolant = '"냉각수" OR "쿨런트"'
        show("MATCH", coolant, [1, 2])

        print("\n조건 변경 · 이제 ‘냉각’으로 냉각팬도 찾습니다.")
        print("대상 선택을 가정한 실험입니다. 선택 화면과 자동 해석은 구현하지 않았습니다.")
        print("냉각수를 고른 경우")
        show("MATCH", coolant, [1, 2])
        print("냉각팬을 고른 경우 · 확인한 표기 한 개만 사용")
        show("MATCH", "냉각팬", [3])


if __name__ == "__main__":
    main()
