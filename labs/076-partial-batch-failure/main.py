"""묶음 부분 실패: 배치 100건 중 일부만 실패했을 때 재시도 방식에 따른 호출 수와 보낸 건수.
배치 200개, 배치 하나 100건. 건 하나는 보낼 때마다 3% 확률로 실패해요(시드 42로 고정).
A 전체 재시도: 실패가 하나라도 있으면 100건을 처음부터 다시 보내요.
B 실패 건만 재시도: 실패한 건만 다시 보내요.
모든 건이 성공할 때까지 반복하되 한 배치당 최대 20회까지만 보내요. 그 안에 못 끝나면 '미완료'로 세요.
표준 라이브러리만 쓴다.
실행: /usr/bin/python3 labs/076-partial-batch-failure/main.py --write-svg
"""
import random
import sys

BATCHES = 200
BATCH_SIZE = 100
FAIL_RATE = 0.03
SEED = 42
MAX_CALLS = 20


def send(items, rng):
    """items를 한 번 보내고 실패한 건 목록을 돌려준다."""
    return [x for x in items if rng.random() < FAIL_RATE]


def run(strategy):
    rng = random.Random(SEED)
    calls = sent = unfinished = retried = 0
    max_calls = 0
    for _ in range(BATCHES):
        pending = list(range(BATCH_SIZE))
        n_calls = 0
        while pending and n_calls < MAX_CALLS:
            if strategy == "A":
                batch = list(range(BATCH_SIZE)) if n_calls else pending
            else:
                batch = pending
            pending = send(batch, rng)
            n_calls += 1
            sent += len(batch)
        calls += n_calls
        max_calls = max(max_calls, n_calls)
        if n_calls > 1:
            retried += 1
        if pending:
            unfinished += 1
    return {
        "calls": calls,
        "sent": sent,
        "retried": retried,
        "unfinished": unfinished,
        "avg_calls": calls / BATCHES,
        "max_calls": max_calls,
    }


def main():
    a = run("A")
    b = run("B")
    rows = [("전체 재시도", a), ("실패 건만 재시도", b)]
    for name, r in rows:
        print(f"{name}: 호출 {r['calls']:,}회, 보낸 건수 {r['sent']:,}건, 재시도한 배치 {r['retried']}개, 미완료 배치 {r['unfinished']}개, 배치당 평균 호출 {r['avg_calls']:.2f}회, 최대 {r['max_calls']}회")
    print(f"배치 {BATCHES}개 x {BATCH_SIZE}건, 시도당 실패율 {FAIL_RATE:.0%}, 시드 {SEED}, 배치당 최대 {MAX_CALLS}회")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 200, 190, 60
    bar_w, bar_h, gap = 380, 30, 26
    max_v = max(r["sent"] for _, r in rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="13">',
             f'<rect width="{width}" height="{height}" fill="white"/>',
             '<text x="20" y="28" font-size="15" font-weight="bold">배치 200개 재시도 때 보낸 건수</text>']
    for idx, (name, r) in enumerate(rows):
        y = top + idx * (bar_h + gap)
        w = bar_w * r["sent"] / max_v
        parts.append(f'<text x="20" y="{y + 20}">{name}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{w:.1f}" height="{bar_h}" fill="#4a7fb0"/>')
        parts.append(f'<text x="{left + w + 6:.1f}" y="{y + 20}">{r["sent"]:,}건 · 호출 {r["calls"]:,}회</text>')
    parts.append('</svg>')
    with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
