"""061. 로그 샘플링: 고빈도 로그가 요청 지연에 주는 부담.

표준 라이브러리만 사용한다. 요청은 초당 250개 Poisson으로 들어오고, 워커 1개가 FIFO로 처리한다.
요청 하나는 기본 처리 1.5~2.5ms(균등분포) 뒤에 INFO 로그 5줄을 동기로 쓴다.
로그 한 줄 쓰기는 0.25ms로 가정한다(동기 write와 디스크 대기를 합친 근사값).
샘플링 비율 p는 각 줄을 p 확률로만 쓴다. p=1은 전부, 0.1은 10%, 0.01은 1%.
60초 시뮬레이션을 20번 반복하고, 모든 요청의 지연을 모아 p50·p95·p99를 구한다.
실행: /usr/bin/python3 labs/061-log-sampling/main.py --write-svg
"""
import os
import random
import sys

SEED = 61
RUNS = 20
RATE = 250.0          # 초당 요청 수
DURATION = 60.0       # 한 번 돌리는 시간(초)
BASE_MIN = 0.0015     # 기본 처리 시간 하한(초)
BASE_MAX = 0.0025     # 기본 처리 시간 상한(초)
LINES = 5             # 요청 하나가 쓰는 INFO 로그 줄 수
LINE_COST = 0.00025   # 로그 한 줄 쓰기 비용(초)
SAMPLE_P = [1.0, 0.1, 0.01]


def simulate(rng: random.Random, p: float):
    """한 번의 60초 실행. 요청별 지연(ms) 목록과 쓴 로그 줄 수를 돌려준다."""
    t = 0.0
    free_at = 0.0
    lat = []
    lines_total = 0
    while True:
        t += rng.expovariate(RATE)
        if t >= DURATION:
            break
        k = sum(1 for _ in range(LINES) if rng.random() < p)
        lines_total += k
        svc = rng.uniform(BASE_MIN, BASE_MAX) + k * LINE_COST
        start = max(t, free_at)
        free_at = start + svc
        lat.append((free_at - t) * 1000.0)
    return lat, lines_total


def pct(values: list, q: float) -> float:
    s = sorted(values)
    idx = min(len(s) - 1, int(round(q / 100 * (len(s) - 1))))
    return s[idx]


def main(write_svg: bool) -> None:
    rows = []
    for p in SAMPLE_P:
        rng = random.Random(SEED)
        lat_all = []
        lines = 0
        for _ in range(RUNS):
            l, n = simulate(rng, p)
            lat_all.extend(l)
            lines += n
        lines_per_s = lines / (RUNS * DURATION)
        util = RATE * ((BASE_MIN + BASE_MAX) / 2 + LINES * p * LINE_COST)
        label = f"샘플링 {p * 100:g}%"
        r = (label, lines_per_s, util, pct(lat_all, 50), pct(lat_all, 95), pct(lat_all, 99))
        rows.append(r)
        print(f"{label}: 로그 {lines_per_s:.1f}줄/초, 워커 사용률 {util:.2f}, "
              f"지연 p50 {r[3]:.2f}ms, p95 {r[4]:.2f}ms, p99 {r[5]:.2f}ms, 요청 {len(lat_all)}개")
    if write_svg:
        write_chart(rows)


def write_chart(rows: list) -> None:
    w, h, left, top, bottom = 720, 360, 230, 50, 40
    maxv = max(r[5] for r in rows) or 1.0
    bar_h = (h - top - bottom) / len(rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" font-family="sans-serif">',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             '<text x="20" y="30" font-size="16">요청 지연 p99 (초당 250요청, 60초 × 20회)</text>']
    for i, (label, lps, util, p50, p95, p99) in enumerate(rows):
        y = top + i * bar_h
        bw = (w - left - 200) * p99 / maxv
        parts.append(f'<text x="20" y="{y + bar_h / 2 + 5:.1f}" font-size="13">{label}</text>')
        parts.append(f'<rect x="{left}" y="{y + 10:.1f}" width="{bw:.1f}" height="{bar_h - 20:.1f}" fill="#4a7bd1"/>')
        parts.append(f'<text x="{left + bw + 6:.1f}" y="{y + bar_h / 2 + 5:.1f}" font-size="13">'
                     f'p99 {p99:.1f}ms · 로그 {lps:.0f}줄/초</text>')
    parts.append('</svg>')
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'result.svg')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(parts))


if __name__ == "__main__":
    main("--write-svg" in sys.argv)
