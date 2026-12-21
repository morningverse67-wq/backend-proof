"""API 요청 마감 시간: 단계별 timeout만 둘 때와 전체 마감 예산을 함께 둘 때 늦게 끝나는 호출 수.
요청 2,000건, 단계 3개를 순서대로 호출. 단계 지연은 고정 수식으로 정해져 실행마다 같다. 표준 라이브러리만 쓴다.
실행: /usr/bin/python3 labs/072-deadline-budget/main.py --write-svg
"""
import os
import sys

REQUESTS = 2000
STEPS = 3
DEADLINE = 700       # 호출자의 전체 마감(ms)
STEP_TIMEOUT = 400   # 단계마다 두는 timeout(ms)


def step_latency(i, s):
    # 50~449ms. 같은 (요청, 단계)면 항상 같은 값
    return 50 + (i * 37 + s * 101 + (i * s) % 13 * 7) % 400


def step_only():
    # 정책 A: 단계별 timeout만. 전체 예산을 모른다.
    ok = late = wasted = timeout_fail = 0
    for i in range(REQUESTS):
        t = 0
        failed = False
        for s in range(STEPS):
            if t >= DEADLINE:
                wasted += 1  # 호출자는 이미 떠났는데 단계를 시작함
            lat = step_latency(i, s)
            if lat > STEP_TIMEOUT:
                t += STEP_TIMEOUT
                timeout_fail += 1
                failed = True
                break
            t += lat
        if failed:
            continue
        if t <= DEADLINE:
            ok += 1
        else:
            late += 1  # 성공했지만 호출자 마감 뒤에 끝남
    return {"name": "단계별 timeout만", "ok": ok, "late": late, "wasted": wasted, "fail": timeout_fail, "refused": 0}


def budget():
    # 정책 B: 남은 예산을 단계 timeout으로 쓴다. 예산이 없으면 단계를 시작하지 않는다.
    ok = timeout_fail = refused = 0
    for i in range(REQUESTS):
        t = 0
        stopped = False
        for s in range(STEPS):
            remaining = DEADLINE - t
            if remaining <= 0:
                refused += 1
                stopped = True
                break
            limit = min(STEP_TIMEOUT, remaining)
            lat = step_latency(i, s)
            if lat > limit:
                t += limit
                timeout_fail += 1
                stopped = True
                break
            t += lat
        if not stopped:
            ok += 1
    return {"name": "전체 마감 예산 공유", "ok": ok, "late": 0, "wasted": 0, "fail": timeout_fail, "refused": refused}


def main():
    rows = [step_only(), budget()]
    for r in rows:
        print(f"{r['name']}: 성공 {r['ok']:,}건, 마감 뒤 끝난 성공 {r['late']:,}건, "
              f"마감 뒤 시작한 단계 {r['wasted']:,}번, 단계 timeout {r['fail']:,}번, 예산 소진으로 시작 안 함 {r['refused']:,}번")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 220, 200, 62
    bar_width, bar_height, gap = 380, 28, 14
    values = [("마감 뒤 끝난 성공", "late"), ("마감 뒤 시작한 단계", "wasted")]
    max_v = max(r[k] for r in rows for _, k in values) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">마감 시간 정책별 낭비되는 호출</title>',
             '<desc id="desc">요청 2,000건 중 호출자 마감 뒤에 끝나거나 시작한 건수를 두 정책으로 비교한다.</desc>',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="20" y="30" font-size="16">요청 2,000건 · 전체 마감 700ms · 단계 timeout 400ms</text>']
    i = 0
    for r in rows:
        for label, k in values:
            y = top + i * (bar_height + gap)
            bar = bar_width * r[k] / max_v
            parts.append(f'<text x="20" y="{y + 19}" font-size="13">{r["name"]} · {label}</text>')
            parts.append(f'<rect x="{left}" y="{y}" width="{max(bar, 2):.1f}" height="{bar_height}" fill="#4a7bd1"/>')
            parts.append(f'<text x="{left + max(bar, 2) + 8:.1f}" y="{y + 19}" font-size="13">{r[k]:,}</text>')
            i += 1
    parts.append('</svg>')
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
