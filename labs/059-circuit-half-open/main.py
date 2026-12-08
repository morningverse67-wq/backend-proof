"""059. Circuit breaker 반열린 상태: 시험 요청을 몇 개 성공해야 닫히는지.

표준 라이브러리만 사용한다. 회로가 열린 뒤 의존성이 회복됐다고 가정하고, 반열린 상태에서
시험 요청을 하나씩(100ms 간격) 보낸다. 요청이 성공하면 연속 성공 카운터를 올리고, 그 수가 K에 닿으면 닫는다.
실패하면 다시 열고 10초를 기다린 뒤 반열린으로 돌아간다. 회복 뒤 요청 성공 확률은 P로 둔다.
같은 seed로 K와 P 조합마다 1,000번 반복한다.
"""
import random
import statistics
import sys

SEED = 59
RUNS = 1000
TRIAL_GAP_S = 0.1   # 반열린 상태에서 시험 요청 간격
OPEN_S = 10.0       # 실패 뒤 다시 열어 두는 시간
KS = [1, 3, 5]      # 닫기 위해 연속으로 성공해야 하는 시험 요청 수
PS = [0.9, 0.7]     # 회복 뒤 요청 한 번이 성공할 확률


def one_run(k: int, p: float, rng: random.Random) -> tuple:
    t = 0.0
    trials = 0
    reopens = 0
    streak = 0
    while True:
        trials += 1
        t += TRIAL_GAP_S
        if rng.random() < p:
            streak += 1
            if streak == k:
                return trials, reopens, t
        else:
            streak = 0
            reopens += 1
            t += OPEN_S


def pct(values: list, q: float) -> float:
    s = sorted(values)
    idx = min(len(s) - 1, int(round(q / 100 * (len(s) - 1))))
    return s[idx]


def simulate(k: int, p: float) -> dict:
    rng = random.Random(SEED * 1000 + k * 10 + int(p * 100))
    runs = [one_run(k, p, rng) for _ in range(RUNS)]
    trials = [r[0] for r in runs]
    reopens = [r[1] for r in runs]
    secs = [r[2] for r in runs]
    return {
        "k": k,
        "p": p,
        "trials_mean": statistics.mean(trials),
        "trials_p95": pct(trials, 95),
        "reopen_mean": statistics.mean(reopens),
        "close_s_mean": statistics.mean(secs),
        "all_ok_trials": k,
    }


def main() -> None:
    results = [simulate(k, p) for p in PS for k in KS]
    for r in results:
        print(f"P={r['p']:.1f} K={r['k']}: trials_mean={r['trials_mean']:.2f} "
              f"trials_p95={r['trials_p95']:.0f} reopen_mean={r['reopen_mean']:.2f} "
              f"close_s_mean={r['close_s_mean']:.1f}")
    if "--write-svg" in sys.argv:
        top = max(r["trials_mean"] for r in results)
        rows = ""
        colors = {0.9: "#2e86c1", 0.7: "#c0392b"}
        for i, r in enumerate(results):
            y = 58 + i * 34
            w = int(340 * r["trials_mean"] / top)
            rows += (f'<text x="20" y="{y+16}" font-size="13">P={r["p"]:.1f}, K={r["k"]}</text>'
                     f'<rect x="130" y="{y+2}" width="{w}" height="20" fill="{colors[r["p"]]}"/>'
                     f'<text x="{138+w}" y="{y+17}" font-size="13">평균 시험 {r["trials_mean"]:.2f}개</text>')
        h = 70 + len(results) * 34 + 10
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="700" height="{h}" font-family="sans-serif">'
               f'<rect width="700" height="{h}" fill="white"/>'
               '<text x="20" y="30" font-size="16">반열린 상태에서 회로를 닫기까지 보낸 시험 요청 수 (평균, 1,000회)</text>'
               + rows + '</svg>')
        with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w") as f:
            f.write(svg)


if __name__ == "__main__":
    main()
