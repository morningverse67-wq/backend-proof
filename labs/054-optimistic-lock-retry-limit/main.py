"""054. 낙관적 락 재시도 한도: 충돌이 몰릴 때 재시도 횟수별 최종 실패 비율.

표준 라이브러리만 사용한다. SQLite 파일 DB 하나에 행 하나(카운터 + version)를 두고,
스레드 K개가 각각 N번씩 +1을 시도한다. 각 시도는 (1) version과 값을 읽고,
(2) 계산하는 척 짧게 쉬고(0~2 ms), (3) `WHERE version = ?` 조건부 UPDATE를 한다.
UPDATE의 rowcount가 0이면 충돌이다. 재시도 한도 R을 넘으면 그 작업은 실패로 기록한다.
마지막에 카운터 값이 성공 건수와 같은지 확인해 잃어버린 갱신(lost update)이 없는지 본다.
"""
import os
import random
import sqlite3
import sys
import tempfile
import threading
import time

THREADS = 16
OPS_PER_THREAD = 50
RETRY_LIMITS = [0, 1, 2, 3, 5, 10]
SEED = 54


def run(retry_limit: int, db_path: str) -> dict:
    setup = sqlite3.connect(db_path)
    setup.execute("DROP TABLE IF EXISTS counter")
    setup.execute("CREATE TABLE counter (id INTEGER PRIMARY KEY, value INTEGER NOT NULL, version INTEGER NOT NULL)")
    setup.execute("INSERT INTO counter VALUES (1, 0, 0)")
    setup.commit()
    setup.close()

    lock = threading.Lock()
    stats = {"success": 0, "give_up": 0, "attempts": 0, "conflicts": 0}

    def worker(tid: int) -> None:
        rng = random.Random(SEED * 1000 + tid + retry_limit)
        conn = sqlite3.connect(db_path, timeout=10, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL")
        local = {"success": 0, "give_up": 0, "attempts": 0, "conflicts": 0}
        for _ in range(OPS_PER_THREAD):
            for attempt in range(retry_limit + 1):
                value, version = conn.execute(
                    "SELECT value, version FROM counter WHERE id = 1").fetchone()
                local["attempts"] += 1
                time.sleep(rng.uniform(0, 0.002))  # 계산 시간 흉내
                cur = conn.execute(
                    "UPDATE counter SET value = ?, version = version + 1 WHERE id = 1 AND version = ?",
                    (value + 1, version))
                if cur.rowcount == 1:
                    local["success"] += 1
                    break
                local["conflicts"] += 1
                if attempt == retry_limit:
                    local["give_up"] += 1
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
        "retry_limit": retry_limit,
        "total": total,
        "success": stats["success"],
        "give_up": stats["give_up"],
        "give_up_pct": 100 * stats["give_up"] / total,
        "attempts_per_op": stats["attempts"] / total,
        "conflict_pct": 100 * stats["conflicts"] / stats["attempts"],
        "final_value": final_value,
        "lost_updates": stats["success"] - final_value,
        "elapsed_ms": elapsed * 1000,
    }


def write_svg(rows: list, path: str) -> None:
    width, height, left, bottom, top = 640, 360, 70, 300, 40
    plot_w = width - left - 30
    bar_slot = plot_w / len(rows)
    max_pct = 100.0
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif">',
           f'<rect width="{width}" height="{height}" fill="white"/>',
           '<text x="20" y="24" font-size="14" font-weight="bold">재시도 한도별 최종 실패율 (작업 800건, 스레드 16개)</text>']
    for pct in (0, 25, 50, 75, 100):
        y = bottom - (pct / max_pct) * (bottom - top)
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - 30}" y2="{y:.1f}" stroke="#ddd"/>')
        out.append(f'<text x="{left - 8}" y="{y + 4:.1f}" font-size="11" text-anchor="end">{pct}%</text>')
    for i, r in enumerate(rows):
        x = left + i * bar_slot + bar_slot * 0.2
        w = bar_slot * 0.6
        h = (r["give_up_pct"] / max_pct) * (bottom - top)
        out.append(f'<rect x="{x:.1f}" y="{bottom - h:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#c0392b"/>')
        out.append(f'<text x="{x + w / 2:.1f}" y="{bottom - h - 6:.1f}" font-size="11" text-anchor="middle">{r["give_up_pct"]:.1f}%</text>')
        label = "무제한" if r["retry_limit"] == 10 and False else f'R={r["retry_limit"]}'
        out.append(f'<text x="{x + w / 2:.1f}" y="{bottom + 18}" font-size="11" text-anchor="middle">{label}</text>')
    out.append(f'<text x="{left}" y="{bottom + 42}" font-size="11">막대: 재시도 한도 R을 넘겨 실패한 작업 비율. 충돌률은 R에 상관없이 같은 실험 안에서 따로 기록.</text>')
    out.append('</svg>')
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


def main() -> None:
    write = "--write-svg" in sys.argv
    rows = []
    tmpdir = tempfile.mkdtemp()
    print(f"threads={THREADS} ops_per_thread={OPS_PER_THREAD} total={THREADS * OPS_PER_THREAD} seed={SEED}")
    for r in RETRY_LIMITS:
        row = run(r, os.path.join(tmpdir, f"r{r}.db"))
        rows.append(row)
        print(f"R={r:>2} success={row['success']} give_up={row['give_up']} ({row['give_up_pct']:.2f}%) "
              f"attempts/op={row['attempts_per_op']:.2f} conflict={row['conflict_pct']:.2f}% "
              f"final={row['final_value']} lost={row['lost_updates']} elapsed={row['elapsed_ms']:.0f}ms")
    if write:
        write_svg(rows, os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg"))
        print("result.svg written")


if __name__ == "__main__":
    main()
