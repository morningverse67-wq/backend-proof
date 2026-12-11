"""062. 요청 큐 길이 제한: 무한 큐와 상한 있는 큐의 대기 시간과 거절 건수.

표준 라이브러리만 사용한다. 요청은 초당 300개 Poisson으로 들어오고, 워커 1개가 FIFO로 처리한다.
요청 하나의 처리 시간은 2~4ms(균등분포)라 평균 3ms, 부하는 0.9다.
시스템 안(대기 + 처리 중) 요청 수가 상한에 닿으면 새 요청은 바로 거절한다(503에 해당).
상한은 없음, 50개, 10개를 비교한다.
60초 시뮬레이션을 20번 반복하고, 받은 요청의 지연을 모아 p50·p95·p99를 구한다.
실행: /usr/bin/python3 labs/062-request-queue-limit/main.py --write-svg
"""
import os
import random
import sys
from collections import deque

SEED = 62
RUNS = 20
RATE = 300.0          # 초당 요청 수
DURATION = 60.0       # 한 번 돌리는 시간(초)
SVC_MIN = 0.002       # 처리 시간 하한(초)
SVC_MAX = 0.004       # 처리 시간 상한(초)
LIMITS = [None, 50, 10]  # None은 무한 큐


def simulate(rng: random.Random, limit):
    """한 번의 60초 실행. 받은 요청의 지연(ms) 목록, 거절 수, 전체 요청 수를 돌려준다."""
    t = 0.0
    free_at = 0.0
    done = deque()   # 시스템 안 요청의 완료 시각(오름차순)
    lat = []
    rej = 0
    total = 0
    while True:
        t += rng.expovariate(RATE)
        if t >= DURATION:
            break
        total += 1
        while done and done[0] <= t:
            done.popleft()
        if limit is not None and len(done) >= limit:
            rej += 1
            continue
        svc = rng.uniform(SVC_MIN, SVC_MAX)
        start = max(t, free_at)
        free_at = start + svc
        done.append(free_at)
        lat.append((free_at - t) * 1000.0)
    return lat, rej, total


def pct(values: list, q: float) -> float:
    s = sorted(values)
    idx = min(len(s) - 1, int(round(q / 100 * (len(s) - 1))))
    return s[idx]


def label_of(limit) -> str:
    return "큐 제한 없음" if limit is None else f"시스템 안 {limit}개까지"


def main(write_svg: bool) -> None:
    rows = []
    for limit in LIMITS:
        rng = random.Random(SEED)
        lat_all = []
        rej_all = 0
        total_all = 0
        for _ in range(RUNS):
            l, r, n = simulate(rng, limit)
            lat_all.extend(l)
            rej_all += r
            total_all += n
        rej_rate = rej_all / total_all * 100
        row = (label_of(limit), rej_all / RUNS, rej_rate,
               pct(lat_all, 50), pct(lat_all, 95), pct(lat_all, 99), max(lat_all))
        rows.append(row)
        print(f"{row[0]}: 거절 {row[1]:.1f}건/60초 ({row[2]:.2f}%), 받은 요청 {len(lat_all)}개, "
              f"지연 p50 {row[3]:.2f}ms, p95 {row[4]:.2f}ms, p99 {row[5]:.2f}ms, 최대 {row[6]:.2f}ms")
    if write_svg:
        write_chart(rows)


def write_chart(rows: list) -> None:
    w, h, left, top, bottom = 720, 360, 230, 50, 40
    maxv = max(r[5] for r in rows) or 1.0
    bar_h = (h - top - bottom) / len(rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" font-family="sans-serif">',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             '<text x="20" y="30" font-size="16">받은 요청 지연 p99 (초당 300요청, 60초 × 20회)</text>']
    for i, (label, rej, rate, p50, p95, p99, mx) in enumerate(rows):
        y = top + i * bar_h
        bw = (w - left - 260) * p99 / maxv
        parts.append(f'<text x="20" y="{y + bar_h / 2 + 5:.1f}" font-size="13">{label}</text>')
        parts.append(f'<rect x="{left}" y="{y + 10:.1f}" width="{bw:.1f}" height="{bar_h - 20:.1f}" fill="#4a7bd1"/>')
        parts.append(f'<text x="{left + bw + 6:.1f}" y="{y + bar_h / 2 + 5:.1f}" font-size="13">'
                     f'p99 {p99:.1f}ms · 거절 {rate:.1f}%</text>')
    parts.append('</svg>')
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'result.svg')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(parts))


if __name__ == "__main__":
    main("--write-svg" in sys.argv)
