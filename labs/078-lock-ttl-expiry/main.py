"""분산 락 만료: 락 TTL이 작업 시간보다 짧을 때 같은 작업이 겹쳐 도는 건수.
같은 작업 키를 2,000번 시도해요(1시간 동안 고르게). 락을 잡은 워커는 작업을 하고 끝나면 락을 풀어요.
작업 시간은 90%가 1~5초, 10%가 10~60초예요(시드 42로 고정). 표준 라이브러리만 씀.
락 TTL(초)이 지나면 락은 저절로 풀려요. 그때 다른 워커가 잡으면, 앞 워커가 아직 도는 중이라 겹쳐요.
실행: /usr/bin/python3 labs/078-lock-ttl-expiry/main.py --write-svg
"""
import random
import sys

N_ATTEMPTS = 2000
SPAN = 3600
SEED = 42
TTLS = [5, 10, 30, 60, 120]


def make_attempts():
    rng = random.Random(SEED)
    times = sorted(rng.uniform(0, SPAN) for _ in range(N_ATTEMPTS))
    durations = []
    for _ in range(N_ATTEMPTS):
        if rng.random() < 0.9:
            durations.append(rng.uniform(1, 5))
        else:
            durations.append(rng.uniform(10, 60))
    return list(zip(times, durations))


def run(attempts, ttl):
    lock_until = -1.0     # 락이 풀리는 시각(TTL 만료 또는 정상 해제)
    holder = 0            # 현재 락 주인 토큰
    active_end = []       # 아직 도는 실행의 끝 시각
    runs = skipped = overlapped = 0
    for token, (t, d) in enumerate(attempts, start=1):
        active_end = [e for e in active_end if e > t]
        if t < lock_until:
            skipped += 1
            continue
        runs += 1
        if active_end:
            overlapped += 1
        holder = token
        end = t + d
        lock_until = t + ttl
        active_end.append(end)
        if d <= ttl:
            lock_until = end   # 정상 해제: 끝나면 락을 푼다
    return {"runs": runs, "skipped": skipped, "overlap": overlapped}


def main():
    attempts = make_attempts()
    over = sum(1 for _, d in attempts if d > 5)
    print(f"시도 {N_ATTEMPTS:,}번, 작업 시간 5초 넘는 건 {over:,}건, 시드 {SEED}")
    rows = []
    for ttl in TTLS:
        r = run(attempts, ttl)
        rows.append((ttl, r))
        print(f"TTL {ttl}초: 실행 {r['runs']:,}건, 겹친 실행 {r['overlap']:,}건, 락 때문에 건너뜀 {r['skipped']:,}건")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 300, 150, 60
    bar_w, bar_h, gap = 360, 28, 16
    max_v = max(r["overlap"] for _, r in rows) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="13">',
             f'<rect width="{width}" height="{height}" fill="white"/>',
             '<text x="20" y="28" font-size="15" font-weight="bold">락 TTL별 겹쳐 도는 실행 건수</text>']
    for idx, (ttl, r) in enumerate(rows):
        y = top + idx * (bar_h + gap)
        bw = bar_w * r["overlap"] / max_v
        parts.append(f'<text x="20" y="{y + 19}">TTL {ttl}초</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{bw:.1f}" height="{bar_h}" fill="#4a7fb0"/>')
        parts.append(f'<text x="{left + bw + 6:.1f}" y="{y + 19}">{r["overlap"]:,}건 · 실행 {r["runs"]:,}건</text>')
    parts.append('</svg>')
    with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
