"""060. 우아한 종료: 배포 때 진행 중 요청이 끊기는 건수.

표준 라이브러리만 사용한다. 초당 50개 요청이 Poisson으로 들어오고, 요청 하나의 처리 시간은 20ms~800ms 균등분포로 둔다.
t=5초에 배포(SIGTERM)가 온다. 두 방식을 비교한다.
- 즉시 종료: 배포 순간 처리 중이던 요청은 모두 끊긴다.
- 우아한 종료: 새 요청은 받지 않고, 처리 중인 요청은 G초까지 기다려 끝낸다. G를 넘기면 그때 끊는다.
같은 seed로 1,000번 반복한다.
"""
import random
import statistics
import sys

SEED = 60
RUNS = 1000
RPS = 50.0
WINDOW_S = 10.0
DEPLOY_T = 5.0
SVC_MIN_S = 0.02
SVC_MAX_S = 0.8
GRACE_S = [0.1, 0.5, 1.0, 30.0]   # 우아한 종료에서 기다려 주는 시간


def one_run(rng: random.Random) -> list:
    """요청 목록을 만들고 [(시작, 처리 끝)]을 돌려준다. 배포 전 요청만 의미가 있다."""
    reqs = []
    t = 0.0
    while True:
        t += rng.expovariate(RPS)
        if t >= WINDOW_S:
            break
        svc = rng.uniform(SVC_MIN_S, SVC_MAX_S)
        reqs.append((t, t + svc))
    return reqs


def dropped_immediate(reqs: list) -> int:
    return sum(1 for a, e in reqs if a < DEPLOY_T < e)


def dropped_graceful(reqs: list, grace: float) -> int:
    return sum(1 for a, e in reqs if a < DEPLOY_T < e and e > DEPLOY_T + grace)


def pct(values: list, q: float) -> float:
    s = sorted(values)
    idx = min(len(s) - 1, int(round(q / 100 * (len(s) - 1))))
    return s[idx]


def main(write_svg: bool) -> None:
    rng = random.Random(SEED)
    runs = [one_run(rng) for _ in range(RUNS)]
    inflight = [sum(1 for a, e in r if a < DEPLOY_T < e) for r in runs]
    imm = [dropped_immediate(r) for r in runs]
    print(f"배포 순간 처리 중 요청(평균): {statistics.mean(inflight):.1f}개")
    print(f"즉시 종료: 끊긴 요청 평균 {statistics.mean(imm):.2f}개, p95 {pct(imm, 95)}개")
    rows = [("즉시 종료", statistics.mean(imm), pct(imm, 95))]
    for g in GRACE_S:
        d = [dropped_graceful(r, g) for r in runs]
        label = f"우아한 종료 G={g:g}초"
        rows.append((label, statistics.mean(d), pct(d, 95)))
        print(f"{label}: 끊긴 요청 평균 {statistics.mean(d):.2f}개, p95 {pct(d, 95)}개")
    if write_svg:
        write_chart(rows)


def write_chart(rows: list) -> None:
    w, h, left, bottom, top = 720, 360, 230, 40, 50
    maxv = max(r[1] for r in rows) or 1.0
    bar_h = (h - top - bottom) / len(rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" font-family="sans-serif">',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             f'<text x="20" y="30" font-size="16">배포 한 번에 끊기는 요청 수 (평균, 1,000회)</text>']
    for i, (label, mean, p95) in enumerate(rows):
        y = top + i * bar_h
        bw = (w - left - 80) * mean / maxv
        parts.append(f'<text x="20" y="{y + bar_h / 2 + 5:.1f}" font-size="13">{label}</text>')
        parts.append(f'<rect x="{left}" y="{y + 10:.1f}" width="{bw:.1f}" height="{bar_h - 20:.1f}" fill="#4a7bd1"/>')
        parts.append(f'<text x="{left + bw + 6:.1f}" y="{y + bar_h / 2 + 5:.1f}" font-size="13">{mean:.2f}개 (p95 {p95})</text>')
    parts.append('</svg>')
    with open(sys.argv[0].rsplit('/', 1)[0] + '/result.svg', 'w', encoding='utf-8') as f:
        f.write('\n'.join(parts))


if __name__ == "__main__":
    main("--write-svg" in sys.argv)
