"""069. 요청 병렬 상한(세마포어 크기)에 따른 대기 시간과 거절 건수.

표준 라이브러리만 사용한다. 요청은 초당 100건(10ms 간격)으로 60초 동안 들어온다.
한 요청은 100ms 걸리는 일이고, 세마포어 칸(permit) 하나를 그 시간만큼 쓴다.
칸이 다 차 있으면 요청은 기다린다. 기다림이 1초(WAIT_MAX_S)를 넘으면 거절한다.
칸 수(SIZES)별로 다음을 센다: 정상 처리 건수, 거절 건수, 기다린 시간의 중앙값과 p99.
시간은 모두 가정한 값이고 실제 서버의 스케줄링은 넣지 않았다. 한 칸은 항상 100ms에 한 건을 처리한다.
실행: /usr/bin/python3 labs/069-semaphore-limit/main.py --write-svg
"""
import heapq
import os
import sys

ARRIVAL_GAP_S = 0.01   # 요청 간격: 초당 100건
SERVICE_S = 0.10       # 요청 하나가 칸을 쓰는 시간
WAIT_MAX_S = 1.0       # 이 시간보다 오래 기다리면 거절
RUN_S = 60
SIZES = [5, 8, 9, 10, 12, 20]


def run(permits: int) -> dict:
    n = int(RUN_S / ARRIVAL_GAP_S)
    free_at = [0.0] * permits          # 칸마다 다시 비는 시각
    heapq.heapify(free_at)
    waits = []
    rejected = 0
    for i in range(n):
        arrive = i * ARRIVAL_GAP_S
        earliest = free_at[0]
        start = max(arrive, earliest)
        wait = start - arrive
        if wait > WAIT_MAX_S:
            rejected += 1
            continue
        heapq.heapreplace(free_at, start + SERVICE_S)
        waits.append(wait)
    waits.sort()
    served = len(waits)
    med = waits[served // 2] if served else 0.0
    p99 = waits[min(served - 1, int(served * 0.99))] if served else 0.0
    return {"permits": permits, "served": served, "rejected": rejected,
            "median_ms": med * 1000, "p99_ms": p99 * 1000}


def main() -> None:
    rows = [run(p) for p in SIZES]
    for r in rows:
        print(f"칸 {r['permits']}개: 정상 {r['served']:,}건, 거절 {r['rejected']:,}건, "
              f"대기 중앙값 {r['median_ms']:.1f}ms, p99 {r['p99_ms']:.1f}ms")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows: list) -> None:
    w, h, left = 720, 300, 150
    top = 60
    maxv = max(r["rejected"] for r in rows) or 1
    bar_h = (h - top - 20) / len(rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
             f'font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">세마포어 칸 수별 거절 건수</title>',
             '<desc id="desc">칸이 적으면 거절이 많고, 칸을 늘리면 거절이 0이 되며 대기 시간이 줄어든다</desc>',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             '<text x="20" y="30" font-size="16">칸 수별 60초 거절 건수 (요청 초당 100건, 한 건 100ms)</text>']
    for i, r in enumerate(rows):
        y = top + i * bar_h
        bw = (w - left - 300) * r["rejected"] / maxv
        parts.append(f'<text x="20" y="{y + bar_h / 2 + 5:.1f}" font-size="14">칸 {r["permits"]}개</text>')
        parts.append(f'<rect x="{left}" y="{y + 8:.1f}" width="{max(bw, 2):.1f}" height="{bar_h - 16:.1f}" '
                     f'fill="#4a7bd1"/>')
        parts.append(f'<text x="{left + max(bw, 2) + 8:.1f}" y="{y + bar_h / 2 + 5:.1f}" font-size="13">'
                     f'거절 {r["rejected"]:,}건 · 대기 p99 {r["p99_ms"]:.0f}ms</text>')
    parts.append('</svg>')
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
