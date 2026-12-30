"""소비자 재시작 뒤 중복 처리: 오프셋을 몇 건마다 커밋하느냐에 따라 재시작 때 다시 처리되는 건수를 잰다.
메시지 1,000건을 순서대로 처리한다. K건을 처리할 때마다 오프셋을 커밋한다(K=1, 10, 50, 100, 200, 500).
소비자는 c건을 처리한 시점에 죽는다. 재시작하면 마지막으로 커밋된 오프셋부터 다시 읽는다.
다시 처리된 건수 = 죽기 전에 처리했지만 커밋하지 못한 건수. 처리 부작용(결제, 메일)이 그만큼 두 번 나간다.
죽는 시점은 두 가지로 잰다: 537번째에 죽는 경우 한 번, 1~999번째 어디서든 죽는 경우의 평균.
표준 라이브러리만 씀. 결정적 계산이라 시드가 필요 없다.
실행: /usr/bin/python3 labs/080-offset-commit-replay/main.py --write-svg
"""
import sys

MESSAGES = 1000
CRASH_AT = 537
INTERVALS = [1, 10, 50, 100, 200, 500]


def committed_offset(processed, k):
    """처리한 건수 processed 중 커밋된 오프셋. K건마다 커밋하므로 K의 배수 가운데 가장 큰 값."""
    return (processed // k) * k


def replayed(crash_at, k):
    """죽은 뒤 재시작해서 다시 처리하는 건수."""
    return crash_at - committed_offset(crash_at, k)


def main():
    rows = []
    for k in INTERVALS:
        one = replayed(CRASH_AT, k)
        avg = sum(replayed(c, k) for c in range(1, MESSAGES)) / (MESSAGES - 1)
        rows.append((k, committed_offset(CRASH_AT, k), one, avg))
    print(f"메시지 {MESSAGES:,}건, 537번째에 죽는 경우와 1~999번째 평균")
    for k, off, one, avg in rows:
        print(f"커밋 간격 {k}건: 커밋 오프셋 {off}, 537번째 죽음 재처리 {one}건, 평균 재처리 {avg:.1f}건")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 90 + len(rows) * 40, 150, 60
    bar_w, bar_h, gap = 360, 22, 18
    max_v = max(one for _, _, one, _ in rows) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="13">',
             f'<rect width="{width}" height="{height}" fill="white"/>',
             '<text x="20" y="28" font-size="15" font-weight="bold">537번째에 죽었을 때 다시 처리된 건수</text>']
    for idx, (k, _, one, avg) in enumerate(rows):
        y = top + idx * (bar_h + gap)
        bw = bar_w * one / max_v
        parts.append(f'<text x="20" y="{y + 16}">커밋 {k}건마다</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{bw:.1f}" height="{bar_h}" fill="#4a7fb0"/>')
        parts.append(f'<text x="{left + bw + 6:.1f}" y="{y + 16}">{one}건 · 평균 {avg:.1f}건</text>')
    parts.append('</svg>')
    with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
