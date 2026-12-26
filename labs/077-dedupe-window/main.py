"""중복 제거 창: 같은 메시지가 재전송될 때 중복 판정 창 밖에서 생기는 중복 처리 수.
메시지 1만 개가 1시간 동안 들어오고, 20%는 재전송이 붙어요. 재전송은 90%가 평균 10분 안에,
10%는 1시간~3시간 뒤에 도착해요(시드 42로 고정). 소비자는 키를 창(W초) 동안만 기억해요.
창 안에 본 키는 버리고, 창 밖이면 다시 처리해요. 표준 라이브러리만 씀.
실행: /usr/bin/python3 labs/077-dedupe-window/main.py --write-svg
"""
import random
import sys
from collections import deque

N_MSGS = 10000
SPAN = 3600
DUP_RATE = 0.2
SEED = 42
WINDOWS = [60, 600, 1800, 3600, 10800]


def make_events():
    rng = random.Random(SEED)
    events = []
    for key in range(N_MSGS):
        t = rng.uniform(0, SPAN)
        events.append((t, key))
        if rng.random() < DUP_RATE:
            if rng.random() < 0.9:
                d = rng.expovariate(1 / 600)
            else:
                d = rng.uniform(3600, 10800)
            events.append((t + d, key))
    events.sort()
    return events


def run(events, window):
    seen = {}          # key -> 기억을 시작한 시각 (창 안에 있는 키)
    order = deque()    # (시각, key), 오래된 것부터 버림
    done = set()       # 한 번이라도 처리한 키
    processed = blocked = dup_processed = 0
    peak = 0
    for t, key in events:
        while order and t - order[0][0] > window:
            st, k = order.popleft()
            if seen.get(k) == st:
                del seen[k]
        if key in seen:
            blocked += 1
            continue
        if key in done:
            dup_processed += 1
        done.add(key)
        processed += 1
        seen[key] = t
        order.append((t, key))
        peak = max(peak, len(seen))
    return {"processed": processed, "blocked": blocked, "dup": dup_processed, "peak": peak}


def main():
    events = make_events()
    total_dup = len(events) - N_MSGS
    print(f"메시지 {N_MSGS:,}개, 재전송 {total_dup:,}건, 시드 {SEED}")
    rows = []
    for w in WINDOWS:
        r = run(events, w)
        rows.append((w, r))
        print(f"창 {w}초: 중복 처리 {r['dup']:,}건, 차단 {r['blocked']:,}건, 최대 저장 키 {r['peak']:,}개")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 280, 150, 60
    bar_w, bar_h, gap = 360, 28, 16
    max_v = max(r["dup"] for _, r in rows) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="13">',
             f'<rect width="{width}" height="{height}" fill="white"/>',
             '<text x="20" y="28" font-size="15" font-weight="bold">중복 판정 창별 중복 처리 건수</text>']
    for idx, (w, r) in enumerate(rows):
        y = top + idx * (bar_h + gap)
        bw = bar_w * r["dup"] / max_v
        label = f"{w // 60}분" if w < 3600 else f"{w // 3600}시간"
        parts.append(f'<text x="20" y="{y + 19}">창 {label}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{bw:.1f}" height="{bar_h}" fill="#4a7fb0"/>')
        parts.append(f'<text x="{left + bw + 6:.1f}" y="{y + 19}">{r["dup"]:,}건 · 저장 키 최대 {r["peak"]:,}개</text>')
    parts.append('</svg>')
    with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
