"""우선순위 큐: 긴급 요청이 일반 요청 뒤에 막혀 기다리는 시간.
워커 1개, 요청 하나 처리에 8ms. 요청은 500ms마다 12건씩 한꺼번에 들어와요.
그중 4번째마다 1건(12건 중 3건)이 긴급 요청이에요.
FIFO는 들어온 순서대로, 우선순위 큐는 긴급 요청을 먼저 꺼내요. 둘 다 한 번 시작한 요청은 끝까지 해요.
표준 라이브러리만 쓴다.
실행: /usr/bin/python3 labs/075-priority-queue/main.py --write-svg
"""
import sys
from collections import deque

BATCHES = 200
BATCH_SIZE = 12
BATCH_GAP = 500     # 묶음 사이 간격(ms)
SERVICE = 8         # 요청 한 건 처리 시간(ms)


def arrival(i):
    return (i // BATCH_SIZE) * BATCH_GAP


def is_urgent(i):
    return i % 4 == 3


def run(priority):
    total = BATCHES * BATCH_SIZE
    qu, qn = deque(), deque()
    waits = {True: [], False: []}
    t = 0.0
    i = 0
    while i < total or qu or qn:
        if not qu and not qn:
            t = max(t, arrival(i))
        while i < total and arrival(i) <= t:
            (qu if priority and is_urgent(i) else qn).append(i)
            i += 1
        j = qu.popleft() if qu else qn.popleft()
        waits[is_urgent(j)].append(t - arrival(j))
        t += SERVICE
    return {
        "urgent_avg": sum(waits[True]) / len(waits[True]),
        "urgent_max": max(waits[True]),
        "normal_avg": sum(waits[False]) / len(waits[False]),
        "normal_max": max(waits[False]),
    }


def main():
    fifo = run(priority=False)
    prio = run(priority=True)
    rows = [("FIFO", fifo), ("우선순위 큐", prio)]
    for name, r in rows:
        print(f"{name}: 긴급 평균 {r['urgent_avg']:.1f}ms 최대 {r['urgent_max']:.1f}ms | 일반 평균 {r['normal_avg']:.1f}ms 최대 {r['normal_max']:.1f}ms")
    print(f"요청 {BATCHES * BATCH_SIZE:,}건, 긴급 {BATCHES * 3:,}건")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 230, 170, 60
    bar_w, bar_h, gap = 400, 26, 22
    max_v = max(max(r["urgent_avg"], r["normal_avg"]) for _, r in rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="13">',
             f'<rect width="{width}" height="{height}" fill="white"/>',
             '<text x="20" y="28" font-size="15" font-weight="bold">긴급·일반 요청의 평균 대기 시간 (ms)</text>']
    for idx, (name, r) in enumerate(rows):
        y = top + idx * (bar_h * 2 + gap)
        uw = bar_w * r["urgent_avg"] / max_v
        nw = bar_w * r["normal_avg"] / max_v
        parts.append(f'<text x="20" y="{y + 18}">{name}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{uw:.1f}" height="{bar_h}" fill="#c0504d"/>')
        parts.append(f'<text x="{left + uw + 6:.1f}" y="{y + 18}">긴급 {r["urgent_avg"]:.1f}ms</text>')
        parts.append(f'<rect x="{left}" y="{y + bar_h + 4}" width="{nw:.1f}" height="{bar_h}" fill="#4a7fb0"/>')
        parts.append(f'<text x="{left + nw + 6:.1f}" y="{y + bar_h + 22}">일반 {r["normal_avg"]:.1f}ms</text>')
    parts.append('</svg>')
    with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
