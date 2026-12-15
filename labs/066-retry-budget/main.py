"""066. 재시도 예산: 재시도를 요청 수 대비 비율로 묶을 때 의존성에 남는 호출 수.

표준 라이브러리만 사용한다. 요청은 초당 100건(포아송 도착)으로 60초 동안 들어온다.
의존성은 20초부터 40초까지 전부 실패한다. 그 밖의 시간에는 성공한다.
각 호출은 즉시 결과가 나온다고 본다(시간 모델 없이 호출 수만 센다).
정책은 셋이다.
- 재시도 없음: 한 번 보내고 끝낸다.
- 요청당 재시도 3번: 실패할 때마다 최대 2번 더 보낸다. 요청마다 독립이다.
- 재시도 예산: 요청이 올 때마다 예산 토큰을 0.1씩 쌓고(최대 100), 재시도 한 번에 토큰 1을 쓴다.
  토큰이 1보다 적으면 재시도하지 않고 실패를 돌려준다. 처음 토큰은 10이다.
잰 값은 다음과 같다.
- 장애 구간 의존성 호출: 20~40초 사이 의존성으로 보낸 호출 수
- 장애 구간 최대 초당 호출: 1초 단위로 센 호출 수의 최댓값
- 장애 구간 재시도 비율: 장애 구간 호출 중 재시도로 보낸 것의 비율
- 장애 밖 성공률: 장애 밖 시간에 들어온 요청 중 성공한 비율
실행: /usr/bin/python3 labs/066-retry-budget/main.py --write-svg
"""
import math
import os
import random
import sys

SEED = 66
SECONDS = 60
RATE = 100.0             # 초당 새 요청 수
DOWN_START, DOWN_END = 20.0, 40.0
MAX_ATTEMPTS = 3         # 요청당 최대 시도 수(첫 시도 포함)
DEPOSIT = 0.1            # 요청 하나가 예산에 넣는 토큰
CAP = 100.0              # 예산 상한
START = 10.0             # 처음 예산

POLICIES = [("none", "재시도 없음"), ("per_request", "요청당 재시도 3번"), ("budget", "재시도 예산")]


def draw(rng: random.Random):
    t, arrivals = 0.0, []
    while True:
        t += rng.expovariate(RATE)
        if t >= SECONDS:
            break
        arrivals.append(t)
    return arrivals


def is_down(s: float) -> bool:
    return DOWN_START <= s < DOWN_END


def run(arrivals, policy: str) -> dict:
    tokens = START
    dep_calls = []          # 의존성으로 보낸 호출 시각
    retry_calls = []        # 그중 재시도
    ok_outside = outside = 0
    limit = 1 if policy == "none" else MAX_ATTEMPTS
    for s in arrivals:
        if policy == "budget":
            tokens = min(CAP, tokens + DEPOSIT)
        success = False
        for k in range(limit):
            if k > 0:
                if policy == "budget":
                    if tokens < 1:
                        break
                    tokens -= 1
                retry_calls.append(s)
            dep_calls.append(s)
            if not is_down(s):
                success = True
                break
        if not is_down(s):
            outside += 1
            ok_outside += success
    window = [c for c in dep_calls if is_down(c)]
    retries_in = [c for c in retry_calls if is_down(c)]
    per_sec = {}
    for c in window:
        per_sec[math.floor(c)] = per_sec.get(math.floor(c), 0) + 1
    return {"calls": len(window),
            "peak": max(per_sec.values()) if per_sec else 0,
            "retry_ratio": len(retries_in) / len(window) if window else 0.0,
            "ok": ok_outside / outside if outside else 0.0,
            "requests": len(arrivals)}


def main() -> None:
    arrivals = draw(random.Random(SEED))
    rows = []
    for key, label in POLICIES:
        r = run(arrivals, key)
        r.update(key=key, label=label)
        rows.append(r)
        print(f"{label}: 장애 구간 호출 {r['calls']:,}건, 최대 초당 {r['peak']}건, "
              f"재시도 비율 {r['retry_ratio'] * 100:.1f}%, 장애 밖 성공률 {r['ok'] * 100:.1f}%")
    print(f"요청 수 {rows[0]['requests']:,}건 (시드 {SEED})")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows: list) -> None:
    w, h, left = 720, 260, 190
    top, bottom = 60, 30
    maxv = max(r["calls"] for r in rows) or 1
    bar_h = (h - top - bottom) / len(rows)
    colors = {"none": "#8a94a6", "per_request": "#e0654e", "budget": "#4a7bd1"}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
             f'font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">장애 20초 동안 의존성 호출 수</title>',
             '<desc id="desc">의존성이 죽은 20초 동안 정책별로 보낸 호출 수</desc>',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             '<text x="20" y="30" font-size="16">장애 20초 동안 의존성 호출 수 (초당 요청 100건)</text>']
    for i, r in enumerate(rows):
        y = top + i * bar_h
        bw = (w - left - 260) * r["calls"] / maxv
        parts.append(f'<text x="20" y="{y + bar_h / 2 + 5:.1f}" font-size="14">{r["label"]}</text>')
        parts.append(f'<rect x="{left}" y="{y + 10:.1f}" width="{max(bw, 2):.1f}" height="{bar_h - 20:.1f}" '
                     f'fill="{colors[r["key"]]}"/>')
        parts.append(f'<text x="{left + max(bw, 2) + 8:.1f}" y="{y + bar_h / 2 + 5:.1f}" font-size="13">'
                     f'{r["calls"]:,}건 · 최대 초당 {r["peak"]}건</text>')
    parts.append('</svg>')
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
