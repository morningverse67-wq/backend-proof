"""065. 장애 전파 차단: 실패한 호출을 빨리 돌려줄 때 남는 스레드 수.

표준 라이브러리만 사용한다. 요청은 초당 200건(포아송 도착)으로 60초 동안 들어온다.
의존성은 10초부터 40초까지 죽어 있다. 정상일 때 호출은 평균 0.05초 지수분포다.
정책은 둘이다.
- 기다렸다 실패: 죽은 의존성을 제한 시간 2.0초까지 기다린 뒤 실패로 돌려준다.
  요청마다 스레드 하나를 2.0초 붙잡는다.
- 차단기로 바로 실패: 연속 5번 실패하면 차단기를 열고, 열린 동안은 호출 없이 0.001초 만에 돌려준다.
  1초에 한 번만 시험 호출을 보내 의존성이 살아났는지 본다. 시험이 성공하면 닫는다.
두 정책이 같은 도착 시각과 같은 정상 호출 시간을 받도록 먼저 한꺼번에 뽑는다.
잰 값은 60초 전체 평균이다.
- 장애 구간 평균 스레드: 10~40초 사이 동시에 붙잡힌 스레드 수의 평균
- 최대 스레드: 60초 동안 동시에 붙잡힌 스레드 수의 최댓값
- 장애 중 의존성 호출: 10~40초 사이에 의존성으로 실제 보낸 호출 수
- 사용자 성공률: 요청 중 의존성이 응답해 성공한 비율
실행: /usr/bin/python3 labs/065-fail-fast-thread-hold/main.py --write-svg
"""
import heapq
import os
import random
import sys

SEED = 65
SECONDS = 60.0
RATE = 200.0              # 초당 요청 수
DOWN_START, DOWN_END = 10.0, 40.0
HEALTHY_MEAN = 0.05       # 정상 호출 평균(초), 지수분포
TIMEOUT = 2.0             # 죽은 의존성을 기다리는 제한 시간(초)
FAIL_THRESHOLD = 5        # 연속 실패가 이 값이면 차단기를 연다
PROBE_EVERY = 1.0         # 열린 차단기에서 시험 호출 간격(초)
FAST_FAIL = 0.001         # 차단기가 열렸을 때 바로 돌려주는 시간(초)

POLICIES = [("wait", "기다렸다 실패"), ("breaker", "차단기로 바로 실패")]


def draw(rng: random.Random):
    t, arrivals = 0.0, []
    while True:
        t += rng.expovariate(RATE)
        if t >= SECONDS:
            break
        arrivals.append(t)
    healthy = [rng.expovariate(1.0 / HEALTHY_MEAN) for _ in arrivals]
    return arrivals, healthy


def overlap(a: float, b: float, lo: float, hi: float) -> float:
    return max(0.0, min(b, hi) - max(a, lo))


def run(arrivals, healthy, policy: str) -> dict:
    pending = []          # (끝나는 시각, 순서, 실패 여부): 결과가 나와야 차단기에 반영됨
    spans = []            # (시작, 끝)
    fails = 0
    is_open = False
    last_probe = -1e9
    dep_calls_down = 0
    ok = 0
    seq = 0
    for i, s in enumerate(arrivals):
        while pending and pending[0][0] <= s:
            _, _, failed = heapq.heappop(pending)
            if failed:
                fails += 1
                if fails >= FAIL_THRESHOLD:
                    is_open = True
            else:
                fails = 0
                is_open = False
        down = DOWN_START <= s < DOWN_END
        if policy == "breaker" and is_open and s - last_probe < PROBE_EVERY:
            dur, failed = FAST_FAIL, True          # 호출 없이 바로 거절
        else:
            if policy == "breaker" and is_open:
                last_probe = s                     # 시험 호출
            if down:
                dep_calls_down += 1
                dur, failed = TIMEOUT, True
            else:
                dur, failed = healthy[i], False
        end = s + dur
        seq += 1
        heapq.heappush(pending, (end, seq, failed))
        spans.append((s, end))
        if not failed:
            ok += 1
    window = DOWN_END - DOWN_START
    held_in_window = sum(overlap(a, b, DOWN_START, DOWN_END) for a, b in spans)
    events = []
    for a, b in spans:
        events.append((a, 1))
        events.append((b, -1))
    events.sort()                                  # 같은 시각이면 -1이 먼저(반환 후 점유)
    cur = peak = 0
    for _, d in events:
        cur += d
        peak = max(peak, cur)
    return {"avg_threads": held_in_window / window,
            "peak": peak,
            "dep_calls": dep_calls_down,
            "ok": ok / len(arrivals)}


def main() -> None:
    arrivals, healthy = draw(random.Random(SEED))
    rows = []
    for key, label in POLICIES:
        r = run(arrivals, healthy, key)
        r.update(key=key, label=label)
        rows.append(r)
        print(f"{label}: 장애 구간 평균 스레드 {r['avg_threads']:.1f}, 최대 스레드 {r['peak']}, "
              f"장애 중 의존성 호출 {r['dep_calls']}건, 사용자 성공률 {r['ok'] * 100:.1f}%")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows: list) -> None:
    w, h, left = 720, 260, 190
    top, bottom = 60, 30
    maxv = max(r["avg_threads"] for r in rows) or 1.0
    bar_h = (h - top - bottom) / len(rows)
    colors = {"wait": "#e0654e", "breaker": "#4a7bd1"}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
             f'font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">장애 구간 평균 스레드 수</title>',
             '<desc id="desc">의존성이 죽은 30초 동안 요청이 붙잡은 스레드 수 평균</desc>',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             '<text x="20" y="30" font-size="16">장애 30초 동안 붙잡힌 평균 스레드 수 (초당 200건)</text>']
    for i, r in enumerate(rows):
        y = top + i * bar_h
        bw = (w - left - 260) * r["avg_threads"] / maxv
        parts.append(f'<text x="20" y="{y + bar_h / 2 + 5:.1f}" font-size="14">{r["label"]}</text>')
        parts.append(f'<rect x="{left}" y="{y + 10:.1f}" width="{max(bw, 2):.1f}" height="{bar_h - 20:.1f}" '
                     f'fill="{colors[r["key"]]}"/>')
        parts.append(f'<text x="{left + max(bw, 2) + 8:.1f}" y="{y + bar_h / 2 + 5:.1f}" font-size="13">'
                     f'{r["avg_threads"]:.1f}개 · 호출 {r["dep_calls"]}건</text>')
    parts.append('</svg>')
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
