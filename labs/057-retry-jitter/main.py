"""057. 재시도 지터: 고정 대기와 지수 백오프+지터로 동시 재시도가 몰리는 건수.

표준 라이브러리만 사용한다. 클라이언트 200명이 같은 순간 실패해 재시도한다.
서버는 10ms 창마다 20건만 처리하고 나머지는 실패한다. 실패한 요청은 최대 6번까지 다시 보낸다.
대기 방식은 (1) 고정 50ms, (2) 지수 백오프 50ms*2^(n-1), (3) 풀 지터: 0~지수 상한 사이 무작위.
같은 seed로 세 방식을 비교한다.
"""
import random
import sys

N = 200
CAP = 20
WINDOW = 10
BASE = 50
MAX_TRY = 6
SEED = 57
KINDS = ["fixed", "exp", "jitter"]
LABELS = {"fixed": "고정 50ms", "exp": "지수 백오프", "jitter": "지수 백오프+풀 지터"}


def wait_ms(kind: str, n: int, rng: random.Random) -> int:
    if kind == "fixed":
        return BASE
    cap = BASE * 2 ** (n - 1)
    if kind == "exp":
        return cap
    return rng.randint(0, cap)


def simulate(kind: str) -> dict:
    rng = random.Random(SEED)
    sched = {0: [(c, 1) for c in range(N)]}
    pending = N
    ok = gave = total = peak = 0
    w = 0
    while pending > 0:
        arr = sched.pop(w, [])
        if arr:
            total += len(arr)
            peak = max(peak, len(arr))
            rng.shuffle(arr)
            for idx, (c, n) in enumerate(arr):
                if idx < CAP:
                    ok += 1
                    pending -= 1
                elif n >= MAX_TRY:
                    gave += 1
                    pending -= 1
                else:
                    t_next = (w + 1) * WINDOW + wait_ms(kind, n, rng)
                    sched.setdefault(t_next // WINDOW, []).append((c, n + 1))
        w += 1
    return {"total": total, "peak": peak, "ok": ok, "gave": gave, "end_ms": w * WINDOW}


def main() -> None:
    results = {k: simulate(k) for k in KINDS}
    for k in KINDS:
        r = results[k]
        print(f"{k}: requests={r['total']} peak_per_10ms={r['peak']} "
              f"ok={r['ok']} gave_up={r['gave']} end_ms={r['end_ms']}")
    if "--write-svg" in sys.argv:
        top = max(results[k]["total"] for k in KINDS)
        colors = {"fixed": "#c0392b", "exp": "#d68910", "jitter": "#2e86c1"}
        rows = ""
        for i, k in enumerate(KINDS):
            y = 60 + i * 60
            val = results[k]["total"]
            w_bar = int(360 * val / top)
            rows += (f'<text x="20" y="{y+20}" font-size="15">{LABELS[k]}</text>'
                     f'<rect x="200" y="{y}" width="{w_bar}" height="30" fill="{colors[k]}"/>'
                     f'<text x="{208+w_bar}" y="{y+21}" font-size="15">{val}</text>')
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="640" height="260" font-family="sans-serif">'
               '<rect width="640" height="260" fill="white"/>'
               f'<text x="20" y="30" font-size="17">재시도 요청 총수 (클라이언트 {N}명, 처리 한도 {CAP}건/10ms)</text>'
               + rows + '</svg>')
        with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w") as f:
            f.write(svg)


if __name__ == "__main__":
    main()
