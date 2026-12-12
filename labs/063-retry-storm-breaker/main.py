"""063. 서킷 브레이커 없이 재시도만 할 때 장애 의존성에 몰리는 요청 수.

표준 라이브러리만 사용한다. 클라이언트 100개가 각각 초당 1번꼴(지수 간격)로 요청을 보낸다.
의존성은 20초~40초 동안 전부 실패한다(장애 구간). 그 밖의 시간에는 성공한다.
정책은 셋이다.
- 재시도 없음: 한 번 보내고 끝.
- 재시도만: 최대 3번 시도, 실패하면 0~100ms, 0~200ms 사이 무작위로 기다렸다 다시 보낸다.
- 재시도 + 서킷 브레이커: 재시도와 같되, 연속 5번 실패하면 5초 동안 의존성을 부르지 않고 바로 거절한다.
  그 뒤 한 번 시험 요청을 보내 성공하면 닫고, 실패하면 다시 5초 연다.
잰 값은 장애 구간 동안 의존성에 실제로 간 호출 수와 초당 최고 호출 수, 사용자에게 실패로 돌아간 요청 수다.
10번 반복한 평균을 쓴다.
실행: /usr/bin/python3 labs/063-retry-storm-breaker/main.py --write-svg
"""
import heapq
import os
import random
import sys

SEED = 63
RUNS = 10
CLIENTS = 100
RATE = 1.0            # 클라이언트 하나가 초당 보내는 새 요청 수
DURATION = 60.0       # 한 번 돌리는 시간(초)
OUT_START = 20.0      # 장애 시작(초)
OUT_END = 40.0        # 장애 끝(초)
MAX_ATTEMPTS = 3
BACKOFF_BASE = 0.1    # 첫 재시도 대기 상한(초), 그 뒤는 두 배씩
BREAKER_FAILS = 5     # 연속 실패 몇 번이면 열지
BREAKER_OPEN = 5.0    # 열려 있는 시간(초)

POLICIES = [("none", "재시도 없음"), ("retry", "재시도만"), ("breaker", "재시도 + 서킷 브레이커")]


def dep_ok(t: float) -> bool:
    return not (OUT_START <= t < OUT_END)


def simulate(rng: random.Random, policy: str) -> dict:
    events = []
    seq = 0

    def push(t, start, attempt):
        nonlocal seq
        seq += 1
        heapq.heappush(events, (t, seq, start, attempt))

    for _ in range(CLIENTS):
        t = 0.0
        while True:
            t += rng.expovariate(RATE)
            if t >= DURATION:
                break
            push(t, t, 1)

    st = {"state": "closed", "fails": 0, "open_until": 0.0}
    m = {"calls_out": 0, "calls_all": 0, "reject_out": 0,
         "user_fail_out": 0, "user_ok_out": 0, "user_fail_all": 0,
         "bins": [0] * int(DURATION)}

    def finish(start, ok, rejected=False):
        in_out = OUT_START <= start < OUT_END
        if ok:
            if in_out:
                m["user_ok_out"] += 1
            return
        m["user_fail_all"] += 1
        if in_out:
            m["user_fail_out"] += 1
            if rejected:
                m["reject_out"] += 1

    while events:
        t, _, start, attempt = heapq.heappop(events)
        if policy == "breaker":
            if st["state"] == "open":
                if t < st["open_until"]:
                    finish(start, False, rejected=True)
                    continue
                st["state"] = "half"
        # 의존성 호출
        ok = dep_ok(t)
        m["calls_all"] += 1
        if OUT_START <= t < OUT_END:
            m["calls_out"] += 1
        sec = int(t)
        if 0 <= sec < DURATION:
            m["bins"][sec] += 1
        if policy == "breaker":
            if ok:
                st["state"], st["fails"] = "closed", 0
            elif st["state"] == "half" or st["fails"] + 1 >= BREAKER_FAILS:
                st.update(state="open", open_until=t + BREAKER_OPEN, fails=0)
            else:
                st["fails"] += 1
        if ok:
            finish(start, True)
        elif policy in ("retry", "breaker") and attempt < MAX_ATTEMPTS:
            wait = rng.uniform(0, BACKOFF_BASE * (2 ** (attempt - 1)))
            push(t + wait, start, attempt + 1)
        else:
            finish(start, False)
    return m


def run_all() -> list:
    rows = []
    for key, label in POLICIES:
        rng = random.Random(SEED)
        acc = {"calls_out": 0, "reject_out": 0, "user_fail_out": 0,
               "user_ok_out": 0, "user_fail_all": 0, "peak": 0}
        for _ in range(RUNS):
            m = simulate(rng, key)
            for k in ("calls_out", "reject_out", "user_fail_out", "user_ok_out", "user_fail_all"):
                acc[k] += m[k]
            out_bins = m["bins"][int(OUT_START):int(OUT_END)]
            acc["peak"] += max(out_bins)
        row = {"key": key, "label": label,
               "calls_out": acc["calls_out"] / RUNS,
               "peak": acc["peak"] / RUNS,
               "reject_out": acc["reject_out"] / RUNS,
               "user_fail_out": acc["user_fail_out"] / RUNS,
               "user_ok_out": acc["user_ok_out"] / RUNS,
               "user_fail_all": acc["user_fail_all"] / RUNS}
        rows.append(row)
        print(f"{label}: 장애 중 의존성 호출 {row['calls_out']:.1f}건, 초당 최고 {row['peak']:.1f}건, "
              f"서킷 거절 {row['reject_out']:.1f}건, 장애 중 시작 요청 실패 {row['user_fail_out']:.1f}건"
              f"(성공 {row['user_ok_out']:.1f}건), 전체 실패 {row['user_fail_all']:.1f}건")
    return rows


def write_chart(rows: list) -> None:
    w, h, left = 720, 330, 210
    top, bottom = 60, 40
    maxv = max(r["calls_out"] for r in rows) or 1.0
    bar_h = (h - top - bottom) / len(rows)
    colors = {"none": "#94a3b8", "retry": "#e0654e", "breaker": "#4a7bd1"}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
             f'font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">장애 중 의존성 호출 수</title>',
             '<desc id="desc">클라이언트 100개, 장애 20초 동안 의존성이 부른 호출 수 평균</desc>',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             '<text x="20" y="30" font-size="16">장애 20초 동안 의존성에 간 호출 수 (클라이언트 100개, 10회 평균)</text>']
    for i, r in enumerate(rows):
        y = top + i * bar_h
        bw = (w - left - 200) * r["calls_out"] / maxv
        parts.append(f'<text x="20" y="{y + bar_h / 2 + 5:.1f}" font-size="14">{r["label"]}</text>')
        parts.append(f'<rect x="{left}" y="{y + 10:.1f}" width="{max(bw, 2):.1f}" height="{bar_h - 20:.1f}" '
                     f'fill="{colors[r["key"]]}"/>')
        parts.append(f'<text x="{left + max(bw, 2) + 8:.1f}" y="{y + bar_h / 2 + 5:.1f}" font-size="13">'
                     f'{r["calls_out"]:,.0f}건 · 초당 최고 {r["peak"]:,.0f}건</text>')
    parts.append(f'<text x="20" y="{h - 14}" font-size="12" fill="#555">시뮬레이션 결과. '
                 f'장애 구간 20~40초, 재시도 최대 3번, 서킷은 연속 5번 실패 후 5초 열림.</text>')
    parts.append('</svg>')
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))


if __name__ == "__main__":
    result_rows = run_all()
    if "--write-svg" in sys.argv:
        write_chart(result_rows)
