"""고유 값 세기: 정확한 set vs HyperLogLog(p=10,12,14)의 메모리와 오차를 비교하는 결정적 실험.
이벤트 300,000건, 서로 다른 키 100,000개(키마다 3번씩 등장). 외부 라이브러리 없이 표준 라이브러리만 쓴다.
실행: /usr/bin/python3 labs/071-hll-unique-count/main.py --write-svg
"""
import math
import os
import sys
import tracemalloc

EVENTS = 300_000
DISTINCT = 100_000
PRECISIONS = [10, 12, 14]
MASK64 = (1 << 64) - 1


def mix64(x):
    # splitmix64 마무리 함수: 같은 입력이면 항상 같은 64비트 해시
    x = (x + 0x9E3779B97F4A7C15) & MASK64
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & MASK64
    return x ^ (x >> 31)


def keys():
    # 2654435761은 100,000과 서로소라서 연속 100,000건이 모든 키를 한 번씩 훑는다
    for i in range(EVENTS):
        yield (i * 2654435761 + 12345) % DISTINCT


class HLL:
    def __init__(self, p):
        self.p = p
        self.m = 1 << p
        self.reg = bytearray(self.m)  # 레지스터 하나가 1바이트
        self.alpha = 0.7213 / (1 + 1.079 / self.m)

    def add(self, key):
        h = mix64(key)
        idx = h >> (64 - self.p)
        rest = h & ((1 << (64 - self.p)) - 1)
        rank = (64 - self.p) - rest.bit_length() + 1  # 앞쪽 0의 개수 + 1
        if rank > self.reg[idx]:
            self.reg[idx] = rank

    def estimate(self):
        z = sum(2.0 ** -r for r in self.reg)
        e = self.alpha * self.m * self.m / z
        zeros = self.reg.count(0)
        if e <= 2.5 * self.m and zeros:  # 작은 범위 보정(선형 계수법)
            return self.m * math.log(self.m / zeros)
        return e


def run_exact():
    tracemalloc.start()
    s = set()
    for k in keys():
        s.add(mix64(k))
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"name": "set", "bytes": peak, "estimate": len(s), "error_pct": 0.0}


def run_hll(p):
    sketch = HLL(p)
    for k in keys():
        sketch.add(k)
    est = sketch.estimate()
    return {"name": f"HLL p={p}", "bytes": sketch.m, "estimate": round(est),
            "error_pct": (est - DISTINCT) / DISTINCT * 100}


def main():
    rows = [run_exact()] + [run_hll(p) for p in PRECISIONS]
    for r in rows:
        print(f"{r['name']}: 메모리 {r['bytes']:,}바이트, 추정 {r['estimate']:,}개, 오차 {r['error_pct']:+.2f}%")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 300, 200, 62
    bar_width, bar_height, gap = 380, 28, 14
    max_bytes = max(r["bytes"] for r in rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">고유 값 세기: set과 HyperLogLog의 메모리</title>',
             '<desc id="desc">서로 다른 키 100,000개를 세는 방식별 메모리 바이트와 오차 비율을 비교한다.</desc>',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="20" y="30" font-size="16">메모리 바이트 · 키 100,000개 · 이벤트 300,000건</text>']
    for i, r in enumerate(rows):
        y = top + i * (bar_height + gap)
        bar = bar_width * r["bytes"] / max_bytes
        parts.append(f'<text x="20" y="{y + 19}" font-size="14">{r["name"]}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{max(bar, 2):.1f}" height="{bar_height}" fill="#4a7bd1"/>')
        parts.append(f'<text x="{left + max(bar, 2) + 8:.1f}" y="{y + 19}" font-size="13">{r["bytes"]:,}B · 오차 {r["error_pct"]:+.2f}%</text>')
    parts.append('</svg>')
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
