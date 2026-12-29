"""파티션 키와 메시지 순서: 같은 키의 메시지를 아무 소비자나 받으면 처리 완료 순서가 뒤바뀌는 건수를 잰다.
메시지 1,000건이 키 10개에 나뉘어 들어온다. 키마다 순번(1, 2, 3...)이 있고, 순서대로 처리돼야 한다.
처리 시간은 1~5ms(시드 42로 고정). 소비자는 3명이다.
  - 아무 소비자나: 빈 소비자가 다음 메시지를 가져간다(키 무시).
  - 키 파티션: 키를 소비자 수로 나눠 같은 키는 항상 한 소비자가 맡는다.
'뒤바뀜'은 같은 키 안에서 순번이 앞선 메시지가 뒤보다 늦게 끝난 쌍의 수다.
표준 라이브러리만 씀.
실행: /usr/bin/python3 labs/079-partition-key-order/main.py --write-svg
"""
import random
import sys

MESSAGES = 1000
KEYS = 10
CONSUMERS = 3
SEED = 42


def make_messages():
    rng = random.Random(SEED)
    seq = {}
    msgs = []
    arrive = 0.0
    for _ in range(MESSAGES):
        k = rng.randrange(KEYS)
        seq[k] = seq.get(k, 0) + 1
        arrive += rng.uniform(0.0, 0.5)   # 도착 간격 0~0.5ms
        msgs.append((arrive, k, seq[k], rng.uniform(1, 5)))
    return msgs


def inversions(done):
    """done: [(key, seq, 끝나는 시각)]. 같은 키 안에서 순번이 뒤인데 먼저 끝난 쌍의 수."""
    by_key = {}
    for k, s, end in done:
        by_key.setdefault(k, []).append((s, end))
    total = 0
    for items in by_key.values():
        items.sort()  # 순번 순
        ends = [e for _, e in items]
        for i in range(len(ends)):
            for j in range(i + 1, len(ends)):
                if ends[j] < ends[i]:
                    total += 1
    return total


def run_any(msgs):
    free_at = [0.0] * CONSUMERS
    done = []
    for arrive, k, s, dur in msgs:
        i = min(range(CONSUMERS), key=lambda c: free_at[c])
        start = max(arrive, free_at[i])
        free_at[i] = start + dur
        done.append((k, s, start + dur))
    return done


def run_partition(msgs):
    free_at = [0.0] * CONSUMERS
    done = []
    for arrive, k, s, dur in msgs:
        i = k % CONSUMERS
        start = max(arrive, free_at[i])
        free_at[i] = start + dur
        done.append((k, s, start + dur))
    return done


def main():
    msgs = make_messages()
    rows = []
    for name, fn in [("아무 소비자나", run_any), ("키 파티션", run_partition)]:
        done = fn(msgs)
        inv = inversions(done)
        span = max(e for _, _, e in done)
        rows.append((name, inv, span))
    print(f"메시지 {MESSAGES:,}건, 키 {KEYS}개, 소비자 {CONSUMERS}명, 시드 {SEED}")
    for name, inv, span in rows:
        print(f"{name}: 같은 키 순서 뒤바뀜 {inv:,}쌍, 전체 처리 끝 {span:.1f}ms")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 230, 150, 60
    bar_w, bar_h, gap = 360, 28, 20
    max_v = max(inv for _, inv, _ in rows) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="13">',
             f'<rect width="{width}" height="{height}" fill="white"/>',
             '<text x="20" y="28" font-size="15" font-weight="bold">같은 키 안에서 순서가 뒤바뀐 쌍 수</text>']
    for idx, (name, inv, span) in enumerate(rows):
        y = top + idx * (bar_h + gap)
        bw = bar_w * inv / max_v
        parts.append(f'<text x="20" y="{y + 19}">{name}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{bw:.1f}" height="{bar_h}" fill="#4a7fb0"/>')
        parts.append(f'<text x="{left + bw + 6:.1f}" y="{y + 19}">{inv:,}쌍 · 전체 {span:.1f}ms</text>')
    parts.append('</svg>')
    with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
