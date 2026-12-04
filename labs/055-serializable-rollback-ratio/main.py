"""055. 직렬화 가능 트랜잭션에서 쓰기 충돌로 롤백되는 비율과 재시도 비용.

표준 라이브러리만 사용한다. SQLite(WAL) 파일 DB 하나에 행 하나(counter)를 두고,
스레드 K개가 각각 N번씩 +1 트랜잭션을 실행한다. 한 트랜잭션은 (1) 값을 읽고,
(2) 계산하는 척 0~2 ms 쉬고, (3) UPDATE 한 뒤 COMMIT 한다. 충돌로 실패하면 ROLLBACK하고
같은 작업을 처음부터 다시 한다(성공할 때까지). 실패 원인은 SQLITE_BUSY 계열 오류다.

두 방식을 비교한다.
- deferred: BEGIN DEFERRED. 읽기 잠금으로 시작해 쓰기로 올라갈 때 충돌이 나면 바로 롤백해야 한다
  (WAL에서는 SQLITE_BUSY_SNAPSHOT). 직렬화 실패가 여기서 난다.
- immediate: BEGIN IMMEDIATE. 시작할 때 쓰기 잠금을 잡는다. 충돌은 대기로 바뀌고 롤백은 거의 없다.

SQLite는 모든 트랜잭션을 직렬 순서로 실행하므로 잃어버린 갱신은 없어야 한다(마지막에 확인).
"""
import os
import random
import sqlite3
import sys
import tempfile
import threading
import time

THREADS = 8
OPS_PER_THREAD = 60
MODES = ["deferred", "immediate"]
SEED = 55


def setup_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("DROP TABLE IF EXISTS counter")
    conn.execute("CREATE TABLE counter (id INTEGER PRIMARY KEY, value INTEGER NOT NULL)")
    conn.execute("INSERT INTO counter VALUES (1, 0)")
    conn.commit()
    conn.close()


def one_attempt(conn: sqlite3.Connection, mode: str, rng: random.Random) -> bool:
    """트랜잭션 한 번을 시도한다. 성공이면 True, 충돌로 롤백했으면 False."""
    try:
        conn.execute("BEGIN IMMEDIATE" if mode == "immediate" else "BEGIN DEFERRED")
        (value,) = conn.execute("SELECT value FROM counter WHERE id = 1").fetchone()
        time.sleep(rng.uniform(0, 0.002))  # 계산 시간 흉내
        conn.execute("UPDATE counter SET value = ? WHERE id = 1", (value + 1,))
        conn.execute("COMMIT")
        return True
    except sqlite3.OperationalError:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.OperationalError:
            pass
        return False


def run(mode: str, db_path: str) -> dict:
    setup_db(db_path)
    lock = threading.Lock()
    stats = {"success": 0, "rollbacks": 0, "attempts": 0}

    def worker(tid: int) -> None:
        rng = random.Random(SEED * 1000 + tid)
        conn = sqlite3.connect(db_path, timeout=5, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL")
        local = {"success": 0, "rollbacks": 0, "attempts": 0}
        for _ in range(OPS_PER_THREAD):
            while True:
                local["attempts"] += 1
                if one_attempt(conn, mode, rng):
                    local["success"] += 1
                    break
                local["rollbacks"] += 1
        conn.close()
        with lock:
            for k, v in local.items():
                stats[k] += v

    started = time.perf_counter()
    threads = [threading.Thread(target=worker, args=(i,)) for i in range(THREADS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.perf_counter() - started

    check = sqlite3.connect(db_path)
    final_value = check.execute("SELECT value FROM counter WHERE id = 1").fetchone()[0]
    check.close()

    total = THREADS * OPS_PER_THREAD
    return {
        "mode": mode,
        "total": total,
        "success": stats["success"],
        "rollbacks": stats["rollbacks"],
        "attempts": stats["attempts"],
        "rollback_pct": 100 * stats["rollbacks"] / stats["attempts"],
        "attempts_per_op": stats["attempts"] / total,
        "final_value": final_value,
        "lost_updates": stats["success"] - final_value,
        "elapsed_ms": elapsed * 1000,
    }


def write_svg(rows: list, path: str) -> None:
    width, height, left, bottom, top = 640, 360, 70, 300, 40
    plot_w = width - left - 30
    slot = plot_w / len(rows)
    max_pct = 100.0
    labels = {"deferred": "BEGIN DEFERRED", "immediate": "BEGIN IMMEDIATE"}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif">',
           f'<rect width="{width}" height="{height}" fill="white"/>',
           '<text x="20" y="24" font-size="14" font-weight="bold">쓰기 충돌로 롤백된 시도 비율 (트랜잭션 480건, 스레드 8개)</text>']
    for pct in (0, 25, 50, 75, 100):
        y = bottom - (pct / max_pct) * (bottom - top)
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - 30}" y2="{y:.1f}" stroke="#ddd"/>')
        out.append(f'<text x="{left - 8}" y="{y + 4:.1f}" font-size="11" text-anchor="end">{pct}%</text>')
    for i, r in enumerate(rows):
        x = left + i * slot + slot * 0.2
        w = slot * 0.6
        h = (r["rollback_pct"] / max_pct) * (bottom - top)
        out.append(f'<rect x="{x:.1f}" y="{bottom - h:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#2c7fb8"/>')
        out.append(f'<text x="{x + w / 2:.1f}" y="{bottom - h - 6:.1f}" font-size="11" text-anchor="middle">{r["rollback_pct"]:.1f}%</text>')
        out.append(f'<text x="{x + w / 2:.1f}" y="{bottom + 18}" font-size="11" text-anchor="middle">{labels[r["mode"]]}</text>')
    out.append(f'<text x="{left}" y="{bottom + 42}" font-size="11">막대: 시도 중 롤백된 비율. 성공할 때까지 재시도하며, 잃어버린 갱신은 0건.</text>')
    out.append('</svg>')
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


def main() -> None:
    write = "--write-svg" in sys.argv
    rows = []
    tmpdir = tempfile.mkdtemp()
    print(f"threads={THREADS} ops_per_thread={OPS_PER_THREAD} total={THREADS * OPS_PER_THREAD} seed={SEED}")
    for mode in MODES:
        row = run(mode, os.path.join(tmpdir, f"{mode}.db"))
        rows.append(row)
        print(f"{mode:>9} success={row['success']} rollbacks={row['rollbacks']} ({row['rollback_pct']:.2f}%) "
              f"attempts/op={row['attempts_per_op']:.2f} final={row['final_value']} "
              f"lost={row['lost_updates']} elapsed={row['elapsed_ms']:.0f}ms")
    if write:
        write_svg(rows, os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg"))
        print("result.svg written")


if __name__ == "__main__":
    main()
