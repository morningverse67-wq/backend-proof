"""056. 쓰기 스큐: 서로 다른 행을 고쳐도 합계 규칙이 깨지는 경우.

표준 라이브러리만 사용한다. 당직 의사 2명(행 2개, on_call 1/0)이 있고 규칙은
"당직자는 최소 1명"이다. 각 시도는 (1) 당직자 수를 세고, (2) 2개 이상이면 자기 행을 0으로 바꾼다.
두 시도가 동시에 같은 상태를 보면 둘 다 빠져서 규칙이 깨진다(쓰기 스큐).
SQLite(WAL) 파일 DB에서 BEGIN DEFERRED와 BEGIN IMMEDIATE를 비교하고, 시도 횟수를 센다.
"""
import random
import sqlite3
import sys
import tempfile
import threading
import time

TRIALS = 400
SEED = 56
MODES = ["deferred", "immediate"]


def setup(path: str) -> None:
    c = sqlite3.connect(path)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("DROP TABLE IF EXISTS doctors")
    c.execute("CREATE TABLE doctors (id INTEGER PRIMARY KEY, on_call INTEGER NOT NULL)")
    c.executemany("INSERT INTO doctors VALUES (?, 1)", [(1,), (2,)])
    c.commit()
    c.close()


def leave(conn: sqlite3.Connection, me: int, mode: str, rng: random.Random) -> bool:
    try:
        conn.execute("BEGIN IMMEDIATE" if mode == "immediate" else "BEGIN DEFERRED")
        (n,) = conn.execute("SELECT SUM(on_call) FROM doctors").fetchone()
        time.sleep(rng.uniform(0, 0.002))
        if n >= 2:
            conn.execute("UPDATE doctors SET on_call = 0 WHERE id = ?", (me,))
        conn.execute("COMMIT")
        return True
    except sqlite3.OperationalError:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.OperationalError:
            pass
        return False


def run(mode: str) -> dict:
    stats = {"violations": 0, "rollbacks": 0, "attempts": 0, "left": 0}
    rng = random.Random(SEED)
    for _ in range(TRIALS):
        with tempfile.TemporaryDirectory() as d:
            path = f"{d}/db.sqlite"
            setup(path)
            barrier = threading.Barrier(2)
            res = {}

            def worker(me: int) -> None:
                conn = sqlite3.connect(path, timeout=0.5, isolation_level=None)
                local = random.Random(rng.random())
                barrier.wait()
                tries = 0
                while True:
                    tries += 1
                    if leave(conn, me, mode, local):
                        break
                    res.setdefault("rb", 0)
                    res["rb"] += 1
                    if tries > 50:
                        break
                res[me] = tries
                conn.close()

            ts = [threading.Thread(target=worker, args=(i,)) for i in (1, 2)]
            for t in ts:
                t.start()
            for t in ts:
                t.join()
            c = sqlite3.connect(path)
            (on,) = c.execute("SELECT SUM(on_call) FROM doctors").fetchone()
            c.close()
            stats["attempts"] += res.get(1, 0) + res.get(2, 0)
            stats["rollbacks"] += res.get("rb", 0)
            if on == 0:
                stats["violations"] += 1
    return stats


def main() -> None:
    results = {m: run(m) for m in MODES}
    for m in MODES:
        s = results[m]
        print(f"{m}: trials={TRIALS} violations={s['violations']} "
              f"rollbacks={s['rollbacks']} attempts={s['attempts']}")
    if "--write-svg" in sys.argv:
        d = results["deferred"]["rollbacks"]
        i = results["immediate"]["rollbacks"]
        v = results["deferred"]["violations"] + results["immediate"]["violations"]
        top = max(d, i, 1)
        bars = [("DEFERRED 롤백", d, "#c0392b"), ("IMMEDIATE 롤백", i, "#2e86c1")]
        rows = ""
        for k, (label, val, color) in enumerate(bars):
            y = 60 + k * 70
            w = int(360 * val / top)
            rows += (f'<text x="20" y="{y+20}" font-size="15">{label}</text>'
                     f'<rect x="200" y="{y}" width="{w}" height="30" fill="{color}"/>'
                     f'<text x="{208+w}" y="{y+21}" font-size="15">{val}</text>')
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="640" height="220" font-family="sans-serif">'
               '<rect width="640" height="220" fill="white"/>'
               f'<text x="20" y="30" font-size="17">쓰기 스큐 {TRIALS}회: 롤백 수 (규칙 위반 합계 {v})</text>'
               + rows + '</svg>')
        with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w") as f:
            f.write(svg)


if __name__ == "__main__":
    main()
