"""같은 키의 동시 요청을 합칠 때(single-flight) 실제로 나가는 호출 수.
라운드 300개, 라운드마다 같은 키로 요청 100건이 0~299ms 사이에 고정 수식으로 들어온다. 표준 라이브러리만 쓴다.
실행: /usr/bin/python3 labs/073-request-coalescing/main.py --write-svg
"""
import os
import sys

ROUNDS = 300
REQS = 100


def backend_latency(r):
    # 원본 호출 한 번이 걸리는 시간: 150~250ms. 같은 라운드면 항상 같다
    return 150 + (r * 37) % 101


def arrivals(r):
    # 요청 100건의 도착 시각(ms, 0~299). 같은 라운드면 항상 같다
    return sorted((i * 7 + r * 13) % 300 for i in range(REQS))


def no_merge():
    calls = 0
    wait_total = 0
    for r in range(ROUNDS):
        calls += REQS
    return {"calls": calls, "avg_wait": 0.0}


def single_flight():
    calls = 0
    wait_total = 0
    for r in range(ROUNDS):
        lat = backend_latency(r)
        leader_start = None
        for t in arrivals(r):
            if leader_start is None or t >= leader_start + lat:
                # 진행 중인 호출이 없으면 이 요청이 원본 호출을 맡는다
                calls += 1
                leader_start = t
                wait_total += lat
            else:
                # 진행 중인 호출의 결과를 기다린다
                wait_total += leader_start + lat - t
    return {"calls": calls, "avg_wait": wait_total / (ROUNDS * REQS)}


def main():
    a = no_merge()
    b = single_flight()
    total = ROUNDS * REQS
    print(f"요청 {total:,}건(라운드 {ROUNDS} × {REQS})")
    print(f"합치지 않음: 원본 호출 {a['calls']:,}번, 평균 대기 0.0ms")
    print(f"single-flight: 원본 호출 {b['calls']:,}번 ({b['calls'] / total * 100:.1f}%), 평균 대기 {b['avg_wait']:.1f}ms")
    if "--write-svg" in sys.argv:
        write_chart(a, b, total)


def write_chart(a, b, total):
    width, height, left, top = 760, 180, 200, 62
    bar_width, bar_height, gap = 380, 28, 14
    rows = [("합치지 않음", a["calls"]), ("single-flight", b["calls"])]
    max_v = max(v for _, v in rows) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">같은 키 동시 요청의 원본 호출 수</title>',
             '<desc id="desc">요청 30,000건을 합치지 않을 때와 single-flight로 합칠 때 원본 호출 수를 비교한다.</desc>',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="20" y="30" font-size="16">요청 {total:,}건 · 라운드 {ROUNDS}개 · 같은 키 {REQS}건씩</text>']
    for i, (name, v) in enumerate(rows):
        y = top + i * (bar_height + gap)
        bar = bar_width * v / max_v
        parts.append(f'<text x="20" y="{y + 19}" font-size="13">{name} · 원본 호출</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{max(bar, 2):.1f}" height="{bar_height}" fill="#4a7bd1"/>')
        parts.append(f'<text x="{left + max(bar, 2) + 8:.1f}" y="{y + 19}" font-size="13">{v:,}</text>')
    parts.append('</svg>')
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
