"""배치 묶기: 요청을 1건씩 보낼 때와 N건씩 모아 한 번에 보낼 때의 호출 수와 첫 응답까지 걸리는 시간.
요청 2,000건이 2ms마다 들어와요. 호출 한 번은 고정 20ms + 건당 0.5ms로 걸린다고 가정해요.
N건이 다 모이면 그 마지막 요청이 들어온 순간에 묶어서 보내요. 표준 라이브러리만 쓴다.
실행: /usr/bin/python3 labs/074-batch-grouping/main.py --write-svg
"""
import sys

REQUESTS = 2000
ARRIVAL_GAP = 2     # 요청 사이 간격(ms)
FIXED_COST = 20     # 호출 한 번의 고정 비용(ms)
PER_ITEM = 0.5      # 한 건당 추가 비용(ms)
SIZES = [1, 5, 10, 20, 50]


def run(n):
    calls = 0
    total_latency = 0.0
    worst = 0.0
    for start in range(0, REQUESTS, n):
        batch = range(start, min(start + n, REQUESTS))
        flush = batch[-1] * ARRIVAL_GAP          # 마지막 요청이 들어온 시각에 보냄
        done = flush + FIXED_COST + PER_ITEM * len(batch)
        for i in batch:
            lat = done - i * ARRIVAL_GAP          # 그 요청이 들어온 뒤 응답까지
            total_latency += lat
            worst = max(worst, lat)
        calls += 1
    return {"n": n, "calls": calls, "avg": total_latency / REQUESTS, "worst": worst}


def main():
    rows = [run(n) for n in SIZES]
    for r in rows:
        print(f"{r['n']:>2}건씩: 호출 {r['calls']:,}번, 첫 응답까지 평균 {r['avg']:.1f}ms, 최대 {r['worst']:.1f}ms")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 260, 150, 60
    bar_w, bar_h, gap = 420, 26, 18
    max_calls = max(r["calls"] for r in rows)
    max_avg = max(r["avg"] for r in rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="13">',
             f'<rect width="{width}" height="{height}" fill="white"/>',
             '<text x="20" y="28" font-size="15" font-weight="bold">요청 2,000건: 묶는 크기별 호출 수와 평균 응답 시간</text>']
    for idx, r in enumerate(rows):
        y = top + idx * (bar_h * 2 + gap)
        cw = bar_w * r["calls"] / max_calls
        aw = bar_w * r["avg"] / max_avg
        parts.append(f'<text x="20" y="{y + 18}">{r["n"]}건씩</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{cw:.1f}" height="{bar_h}" fill="#4a7fb0"/>')
        parts.append(f'<text x="{left + cw + 6:.1f}" y="{y + 18}">호출 {r["calls"]:,}번</text>')
        parts.append(f'<rect x="{left}" y="{y + bar_h + 4}" width="{aw:.1f}" height="{bar_h}" fill="#d08a3c"/>')
        parts.append(f'<text x="{left + aw + 6:.1f}" y="{y + bar_h + 22}">평균 {r["avg"]:.1f}ms</text>')
    parts.append('</svg>')
    with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
