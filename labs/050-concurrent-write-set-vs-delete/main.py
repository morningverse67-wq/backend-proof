"""050. 쓰기 두 번이 겹칠 때 갱신(set)과 삭제(delete) 중 무엇이 DB 값과 맞는가 (표준 라이브러리만 사용, 시드 고정 시뮬레이션)."""
import argparse
import platform
import random
from pathlib import Path

SEED = 42
TRIALS = 100_000
GAP_MS = (0.0, 10.0)        # 두 쓰기가 시작되는 간격(가정, 균등)
DB_MS = (5.0, 15.0)         # DB 커밋까지 걸리는 시간(가정, 균등)
NET_MS = (0.0, 30.0)        # 커밋 뒤 캐시 명령이 도착하기까지 지연(가정, 균등)
READ_AT_MS = (0.0, 40.0)    # 읽기 요청이 DB를 읽는 시각(가정, 균등)
FILL_MS = (0.0, 30.0)       # 읽은 값을 캐시에 채우기까지 지연(가정, 균등)


def trial(rnd):
    start = [0.0, rnd.uniform(*GAP_MS)]
    commit = [start[i] + rnd.uniform(*DB_MS) for i in (0, 1)]
    db_final = 1 if commit[1] > commit[0] else 0          # 나중에 커밋된 쓰기가 DB 최종 값
    arrive = [commit[i] + rnd.uniform(*NET_MS) for i in (0, 1)]

    # 전략 A: 갱신(set). 각 쓰기가 캐시에 자기 값을 넣는다. 도착 순서가 뒤집히면 옛 값이 남는다.
    set_final = 1 if arrive[1] > arrive[0] else 0
    set_mismatch = set_final != db_final

    # 전략 B: 삭제(delete). 각 쓰기가 캐시를 지운다. 그 사이 읽기가 옛 DB 값을 캐시에 다시 채우면 옛 값이 남는다.
    r = rnd.uniform(*READ_AT_MS)
    seen = [v for v in (0, 1) if commit[v] <= r]
    read_value = seen[-1] if seen else None                # None: 읽을 때 아직 커밋 없음(빈 값)
    fill_t = r + rnd.uniform(*FILL_MS)
    events = [(arrive[0], "del", None), (arrive[1], "del", None)]
    if read_value is not None:
        events.append((fill_t, "fill", read_value))
    events.sort(key=lambda e: e[0])
    kind, value = events[-1][1], events[-1][2]
    del_mismatch = kind == "fill" and value != db_final    # 마지막이 삭제면 빈 값이라 다음 읽기가 DB에서 채운다
    return set_mismatch, del_mismatch


def experiment():
    rnd = random.Random(SEED)
    sm = dm = 0
    for _ in range(TRIALS):
        s, d = trial(rnd)
        sm += s
        dm += d
    return dict(n=TRIALS, set=sm / TRIALS, delete=dm / TRIALS, set_n=sm, delete_n=dm)


def write_svg(res):
    w, h = 900, 380
    x0, y0, pw, ph = 90, 70, 760, 220
    rows = [("Set (update cache)", res["set"]), ("Delete (then refill)", res["delete"])]
    top = max(v for _, v in rows) or 1
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">',
         '<title id="t">Stale cache value after two overlapping writes</title>',
         '<desc id="d">' + "; ".join(f"{n}: {v * 100:.2f}% stale" for n, v in rows) + f". {TRIALS:,} trials.</desc>",
         f'<rect width="{w}" height="{h}" fill="#f8fafc"/><g font-family="sans-serif" fill="#0f172a">',
         '<text x="28" y="40" font-size="22" font-weight="bold">Two overlapping writes: final cache differs from DB</text>',
         f'<line x1="{x0}" y1="{y0 + ph}" x2="{x0 + pw}" y2="{y0 + ph}" stroke="#94a3b8"/>']
    gw, bw = pw / len(rows), 200
    for i, (name, v) in enumerate(rows):
        x = x0 + i * gw + (gw - bw) / 2
        bh = max(v / top * ph, 2)
        s.append(f'<rect x="{x:.1f}" y="{y0 + ph - bh:.1f}" width="{bw}" height="{bh:.1f}" fill="#2563eb"/>')
        s.append(f'<text x="{x + bw / 2:.1f}" y="{y0 + ph - bh - 6:.1f}" font-size="13" text-anchor="middle">{v * 100:.2f}% stale</text>')
        s.append(f'<text x="{x + bw / 2:.1f}" y="{y0 + ph + 22}" font-size="12" text-anchor="middle">{name}</text>')
    s.append(f'<text x="28" y="{h - 40}" font-size="13">Commit 5-15 ms, cache message 0-30 ms, read at 0-40 ms (assumed uniform).</text>')
    s.append(f'<text x="28" y="{h - 14}" font-size="13">Python {platform.python_version()}, seeded simulation (seed {SEED}, {TRIALS:,} trials).</text></g></svg>')
    Path(__file__).with_name("result.svg").write_text("\n".join(s) + "\n", encoding="utf-8")
    print("wrote result.svg")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write-svg", action="store_true")
    args = ap.parse_args()
    res = experiment()
    print("| 전략 | 최종 캐시가 DB와 다른 건수 | 비율 |")
    print("|---|---:|---:|")
    print(f"| 갱신(set) | {res['set_n']:,} / {res['n']:,} | {res['set'] * 100:.2f}% |")
    print(f"| 삭제(delete) + 읽기 재채움 | {res['delete_n']:,} / {res['n']:,} | {res['delete'] * 100:.2f}% |")
    if args.write_svg:
        write_svg(res)
