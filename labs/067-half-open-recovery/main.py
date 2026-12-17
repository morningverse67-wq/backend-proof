"""067. 반열린 복구: 시험 요청 간격에 따라 회복 확인까지 걸리는 시간과 죽은 의존성에 보낸 시험 호출 수.

표준 라이브러리만 사용한다. 의존성은 0초부터 30초까지 전부 실패하고, 30초 뒤부터 성공한다.
서킷은 0초에 열려 있다. 열린 동안 요청은 의존성에 가지 않고 바로 거절된다.
서킷은 시험 호출을 I초 간격으로 보낸다. 시험 호출 3번이 연속으로 성공하면 닫힌다.
각 호출은 즉시 결과가 나온다고 본다. 시간은 밀리초 정수로만 셈한다.
잰 값은 다음과 같다.
- 복구 시간: 의존성이 살아난 뒤(30초) 서킷이 닫히기까지 걸린 시간(초)
- 장애 중 시험 호출: 30초 전에 의존성으로 보낸 시험 호출 수
- 복구 동안 거절 요청: 복구 시간 × 초당 요청 100건(가정)
실행: /usr/bin/python3 labs/067-half-open-recovery/main.py --write-svg
"""
import os
import sys

OUTAGE_END_MS = 30_000     # 의존성이 살아나는 시각
NEEDED_SUCCESS = 3         # 연속 성공 시험 호출 수
RATE = 100                 # 초당 요청 수(가정, 거절 요청 계산용)
INTERVALS_MS = [500, 1_000, 2_000, 5_000, 10_000]
LIMIT_MS = 300_000         # 이 안에 닫히지 않으면 멈춘다


def run(interval_ms: int) -> dict:
    probes_down = 0
    streak = 0
    closed_at = None
    k = 1
    while k * interval_ms <= LIMIT_MS:
        t = k * interval_ms
        if t < OUTAGE_END_MS:
            probes_down += 1
            streak = 0
        else:
            streak += 1
            if streak == NEEDED_SUCCESS:
                closed_at = t
                break
        k += 1
    recovery_ms = closed_at - OUTAGE_END_MS
    return {"interval_ms": interval_ms,
            "recovery_s": recovery_ms / 1000,
            "probes_down": probes_down,
            "rejected": int(recovery_ms / 1000 * RATE)}


def main() -> None:
    rows = [run(i) for i in INTERVALS_MS]
    for r in rows:
        print(f"시험 간격 {r['interval_ms'] / 1000:g}초: 복구 {r['recovery_s']:g}초, "
              f"장애 중 시험 호출 {r['probes_down']}건, 복구 동안 거절 {r['rejected']:,}건")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows: list) -> None:
    w, h, left = 720, 300, 200
    top, bottom = 60, 30
    maxv = max(r["recovery_s"] for r in rows) or 1
    bar_h = (h - top - bottom) / len(rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
             f'font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">시험 호출 간격별 복구 시간</title>',
             '<desc id="desc">시험 호출 간격마다 서킷이 닫히기까지 걸린 시간과 장애 중 시험 호출 수</desc>',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             '<text x="20" y="30" font-size="16">시험 호출 간격별 복구 시간 (의존성은 30초에 살아남)</text>']
    for i, r in enumerate(rows):
        y = top + i * bar_h
        bw = (w - left - 260) * r["recovery_s"] / maxv
        label = f"{r['interval_ms'] / 1000:g}초 간격"
        parts.append(f'<text x="20" y="{y + bar_h / 2 + 5:.1f}" font-size="14">{label}</text>')
        parts.append(f'<rect x="{left}" y="{y + 10:.1f}" width="{max(bw, 2):.1f}" height="{bar_h - 20:.1f}" '
                     f'fill="#4a7bd1"/>')
        parts.append(f'<text x="{left + max(bw, 2) + 8:.1f}" y="{y + bar_h / 2 + 5:.1f}" font-size="13">'
                     f'복구 {r["recovery_s"]:g}초 · 장애 중 시험 {r["probes_down"]}건</text>')
    parts.append('</svg>')
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
