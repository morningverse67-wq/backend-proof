"""세마포어 대기 한도 1초와 0.2초를 비교하는 결정적 시뮬레이션.
요청 100건/초, 처리 시간 100ms, 실행 60초. 실제 스케줄링·네트워크 지연은 모델링하지 않는다.
실행: /usr/bin/python3 labs/070-semaphore-wait-limit/main.py --write-svg
"""
import heapq
import os
import sys

ARRIVAL_GAP_S = 0.01
SERVICE_S = 0.10
RUN_S = 60
PERMITS = [8, 9, 10]
WAIT_LIMITS_S = [0.2, 1.0]


def percentile(values, p):
    return values[min(len(values) - 1, int(len(values) * p))] if values else 0.0


def simulate(permits, wait_limit):
    count = int(RUN_S / ARRIVAL_GAP_S)
    free_at = [0.0] * permits
    heapq.heapify(free_at)
    waits, rejected = [], 0
    for i in range(count):
        arrive = i * ARRIVAL_GAP_S
        start = max(arrive, free_at[0])
        wait = start - arrive
        if wait > wait_limit:
            rejected += 1
            continue
        heapq.heapreplace(free_at, start + SERVICE_S)
        waits.append(wait)
    waits.sort()
    return {"permits": permits, "wait_limit_ms": wait_limit * 1000,
            "served": len(waits), "rejected": rejected,
            "p50_ms": percentile(waits, 0.50) * 1000,
            "p99_ms": percentile(waits, 0.99) * 1000}


def main():
    rows = [simulate(p, w) for p in PERMITS for w in WAIT_LIMITS_S]
    for r in rows:
        print(f"칸 {r['permits']}개, 한도 {r['wait_limit_ms']:.0f}ms: 정상 {r['served']:,}건, "
              f"거절 {r['rejected']:,}건, 대기 p50 {r['p50_ms']:.1f}ms, p99 {r['p99_ms']:.1f}ms")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 330, 230, 62
    bar_width, bar_height, gap = 330, 27, 13
    max_rejected = max(r["rejected"] for r in rows) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">세마포어 대기 한도별 거절 건수</title>',
             '<desc id="desc">초당 100건, 처리 100밀리초에서 칸 수 8, 9, 10개와 대기 한도 200, 1000밀리초를 비교한다.</desc>',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="20" y="30" font-size="16">60초 거절 건수 · 요청 100건/초 · 처리 100ms</text>']
    for i, r in enumerate(rows):
        y = top + i * (bar_height + gap)
        label = f"{r['permits']}칸 · {r['wait_limit_ms']:.0f}ms"
        bar = bar_width * r["rejected"] / max_rejected
        parts.append(f'<text x="20" y="{y + 19}" font-size="14">{label}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{max(bar, 2):.1f}" height="{bar_height}" fill="#4a7bd1"/>')
        parts.append(f'<text x="{left + max(bar, 2) + 8:.1f}" y="{y + 19}" font-size="13">거절 {r["rejected"]:,}건 · p99 {r["p99_ms"]:.0f}ms</text>')
    parts.append('</svg>')
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
