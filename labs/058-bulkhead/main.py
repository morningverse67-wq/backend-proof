"""058. Bulkhead: 느린 의존성 하나가 같은 스레드풀을 막아 빠른 요청까지 기다리게 하는지.

표준 라이브러리만 사용한다. 빠른 API 요청(외부 호출 20ms)과 느린 외부 의존성 호출(2초)이 섞여 들어온다.
(1) 스레드 10개를 공유, (2) 느린 호출 전용 5개 + 빠른 호출 전용 5개(벌크헤드).
같은 seed로 같은 도착 순서를 쓴다. 60초 동안 도착한 요청을 가장 먼저 비는 스레드에 배정한다.
"""
import heapq
import random
import sys

SEED = 58
DURATION = 60.0
FAST_RATE = 50.0   # 빠른 요청 초당 개수
SLOW_RATE = 5.0    # 느린 의존성 호출 초당 개수
FAST_MS = 20.0
SLOW_MS = 2000.0
LIMIT_MS = 200.0  # 빠른 요청이 이 시간을 넘으면 사용자에게 느림으로 본다


def arrivals(rng: random.Random) -> list:
    out = []
    for kind, rate in (("fast", FAST_RATE), ("slow", SLOW_RATE)):
        t = 0.0
        while True:
            t += rng.expovariate(rate)
            if t > DURATION:
                break
            out.append((t, kind))
    out.sort()
    return out


def run_pool(reqs: list, threads: int, service: dict) -> list:
    """reqs: (도착 시각, 종류). 가장 먼저 비는 스레드에 배정하고 (종류, 대기+처리 ms)를 돌려준다."""
    free = [0.0] * threads
    heapq.heapify(free)
    res = []
    for t, kind in reqs:
        earliest = heapq.heappop(free)
        start = max(t, earliest)
        end = start + service[kind] / 1000.0
        heapq.heappush(free, end)
        res.append((kind, (end - t) * 1000.0))
    return res


def pct(values: list, p: float) -> float:
    s = sorted(values)
    idx = min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))
    return s[idx]


def simulate(name: str, layout: str) -> dict:
    rng = random.Random(SEED)
    reqs = arrivals(rng)
    svc = {"fast": FAST_MS, "slow": SLOW_MS}
    if layout == "shared":
        res = run_pool(reqs, 10, svc)
    else:
        fast_reqs = [r for r in reqs if r[1] == "fast"]
        slow_reqs = [r for r in reqs if r[1] == "slow"]
        res = run_pool(fast_reqs, 5, svc) + run_pool(slow_reqs, 5, svc)
    fast = [ms for k, ms in res if k == "fast"]
    slow = [ms for k, ms in res if k == "slow"]
    return {
        "name": name,
        "fast_n": len(fast),
        "fast_p50": pct(fast, 50),
        "fast_p95": pct(fast, 95),
        "fast_over": sum(1 for ms in fast if ms > LIMIT_MS),
        "slow_n": len(slow),
        "slow_p95": pct(slow, 95),
    }


def main() -> None:
    results = [simulate("공유 스레드풀 10개", "shared"),
               simulate("벌크헤드: 빠른 5개 + 느린 5개", "bulkhead")]
    for r in results:
        print(f"{r['name']}: fast_n={r['fast_n']} fast_p50={r['fast_p50']:.1f}ms "
              f"fast_p95={r['fast_p95']:.1f}ms fast_over_{int(LIMIT_MS)}ms={r['fast_over']} "
              f"slow_n={r['slow_n']} slow_p95={r['slow_p95']:.1f}ms")
    if "--write-svg" in sys.argv:
        top = max(r["fast_p95"] for r in results)
        colors = ["#c0392b", "#2e86c1"]
        rows = ""
        for i, r in enumerate(results):
            y = 60 + i * 70
            w = int(360 * r["fast_p95"] / top)
            rows += (f'<text x="20" y="{y+20}" font-size="14">{r["name"]}</text>'
                     f'<rect x="20" y="{y+30}" width="{w}" height="24" fill="{colors[i]}"/>'
                     f'<text x="{28+w}" y="{y+48}" font-size="14">빠른 요청 p95 {r["fast_p95"]:.1f} ms</text>')
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="700" height="240" font-family="sans-serif">'
               '<rect width="700" height="240" fill="white"/>'
               '<text x="20" y="30" font-size="16">빠른 API 요청 p95 지연 (느린 의존성 2초 섞임)</text>'
               + rows + '</svg>')
        with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w") as f:
            f.write(svg)


if __name__ == "__main__":
    main()
