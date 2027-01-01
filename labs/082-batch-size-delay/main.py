"""배치 크기와 소비 지연: 묶음이 찰 때까지 기다리는 시간과 강제 전송 시간 제한의 트레이드오프.
메시지 2,000건이 초당 평균 200건(지수 간격, random.Random(42))으로 들어온다고 가정한다.
묶음 크기 B(1, 10, 50, 100, 500)를 정하고, 묶음이 B건 차거나 가장 먼저 들어온 메시지가
T ms 기다리면 그때 보낸다(T 없음 또는 50ms). 메시지마다 들어온 시각부터 보낸 시각까지 기다린 시간을 잰다.
네트워크 전송 시간과 소비자 처리 시간은 넣지 않았다. 기다림만 잰다.
실행: /usr/bin/python3 labs/082-batch-size-delay/main.py --write-svg
"""
import random
import sys

MESSAGES = 2000
RATE_PER_S = 200
BATCH_SIZES = [1, 10, 50, 100, 500]
TIMEOUT_MS = 50


def make_arrivals(n, rate, seed=42):
    rng = random.Random(seed)
    t, out = 0.0, []
    for _ in range(n):
        t += rng.expovariate(rate) * 1000.0  # ms
        out.append(t)
    return out


def simulate(arrivals, size, timeout_ms=None):
    """묶음마다 (보낸 시각 - 들어온 시각) 목록과 묶음 수를 돌려준다."""
    waits, buf, batches = [], [], 0

    def flush(at):
        nonlocal buf, batches
        for a in buf:
            waits.append(at - a)
        buf = []
        batches += 1

    for t in arrivals:
        if buf and timeout_ms is not None and buf[0] + timeout_ms <= t:
            flush(buf[0] + timeout_ms)
        buf.append(t)
        if len(buf) == size:
            flush(t)
    if buf:
        flush(buf[0] + timeout_ms if timeout_ms is not None else arrivals[-1])
    return waits, batches


def pct(values, p):
    s = sorted(values)
    return s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))]


def main():
    arrivals = make_arrivals(MESSAGES, RATE_PER_S)
    span_s = arrivals[-1] / 1000.0
    print(f"메시지 {MESSAGES:,}건, 평균 {RATE_PER_S}건/초, 기간 {span_s:.2f}초")
    rows = []
    for timeout in (None, TIMEOUT_MS):
        label = "시간 제한 없음" if timeout is None else f"시간 제한 {timeout}ms"
        for size in BATCH_SIZES:
            waits, batches = simulate(arrivals, size, timeout)
            avg = sum(waits) / len(waits)
            p95 = pct(waits, 95)
            rows.append((label, size, batches, avg, p95, max(waits)))
            print(f"{label} | 묶음 {size:>3}건: 묶음 {batches:>4}개, 평균 대기 {avg:8.1f}ms, "
                  f"p95 {p95:8.1f}ms, 최대 {max(waits):8.1f}ms")
    if "--write-svg" in sys.argv:
        write_chart([r for r in rows if r[0] == "시간 제한 없음"],
                    [r for r in rows if r[0] != "시간 제한 없음"])


def write_chart(no_limit, with_limit):
    width, height, left, top = 760, 120 + len(no_limit) * 62, 170, 70
    bar_w, bar_h = 320, 20
    max_v = max(r[5] for r in no_limit) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="13">',
             f'<rect width="{width}" height="{height}" fill="white"/>',
             '<text x="20" y="28" font-size="15" font-weight="bold">묶음 크기별 메시지 최대 대기 시간 (ms)</text>',
             '<text x="20" y="50">200건/초, 시간 제한 없음 · 막대 끝 숫자는 최대값, 옆 숫자는 평균</text>']
    for idx, (label, size, _, avg, _, mx) in enumerate(no_limit):
        y = top + idx * 62
        bw = bar_w * mx / max_v
        parts.append(f'<text x="20" y="{y + 15}">묶음 {size}건</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{bw:.1f}" height="{bar_h}" fill="#4a7fb0"/>')
        parts.append(f'<text x="{left + bw + 6:.1f}" y="{y + 15}">최대 {mx:.0f}ms · 평균 {avg:.1f}ms</text>')
    parts.append('</svg>')
    with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
