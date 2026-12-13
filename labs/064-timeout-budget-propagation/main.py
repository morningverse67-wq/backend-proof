"""064. 타임아웃 예산 전파: 호출 체인에서 남은 시간을 넘겨 쓰는 요청 수.

표준 라이브러리만 사용한다. 호출 체인은 세 단계(게이트웨이 → 주문 → 재고 → 결제)다.
클라이언트 전체 제한 시간은 1.0초다. 각 단계는 자기 일을 하는 데 지수분포 평균 0.2초가 걸린다.
정책은 둘이다.
- 고정 타임아웃: 단계마다 자기 타임아웃 1.0초만 두고, 남은 시간은 넘기지 않는다.
  클라이언트가 1.0초에 떠나도 뒤 단계는 계속 일하고 다음 단계를 부른다.
- 예산 전파: 클라이언트의 마감 시각을 헤더로 넘긴다. 단계는 마감이 지났으면 일을 시작하지 않고,
  일하는 중에도 마감에 맞춰 멈춘다.
잰 값은 요청 10,000건 평균이다.
- 성공률: 1.0초 안에 체인이 끝난 요청 비율
- 마감 뒤 시작한 단계 수: 클라이언트가 이미 떠난 뒤에 시작한 단계(낭비된 호출)
- 마감 뒤 일한 시간: 클라이언트가 떠난 뒤 단계들이 쓴 시간(밀리초, 요청당 평균)
실행: /usr/bin/python3 labs/064-timeout-budget-propagation/main.py --write-svg
"""
import os
import random
import sys

SEED = 64
REQUESTS = 10000
HOPS = 4              # 게이트웨이, 주문, 재고, 결제
DEADLINE = 1.0        # 클라이언트 전체 제한 시간(초)
MEAN_WORK = 0.2       # 단계 하나가 일하는 평균 시간(초), 지수분포
HOP_TIMEOUT = 1.0     # 고정 타임아웃 정책에서 단계마다 두는 값(초)

POLICIES = [("fixed", "고정 타임아웃"), ("budget", "예산 전파")]


def draw_works(rng: random.Random) -> list:
    # 두 정책이 같은 요청에 같은 작업 시간을 받도록 먼저 한꺼번에 뽑는다
    return [[rng.expovariate(1.0 / MEAN_WORK) for _ in range(HOPS)] for _ in range(REQUESTS)]


def run(works: list, policy: str) -> dict:
    ok = 0
    wasted_hops = 0
    wasted_work = 0.0
    for req in works:
        t = 0.0                      # 이 요청이 시작한 뒤 지난 시간
        done = True
        for work in req:
            if policy == "budget":
                remain = DEADLINE - t
                if remain <= 0:
                    done = False     # 마감이 지나 시작하지 않음, 낭비 없음
                    break
                spent = min(work, remain)
                t += spent
                if spent < work:
                    done = False     # 마감에 맞춰 멈춤, 마감 뒤 일 없음
                    break
            else:
                spent = min(work, HOP_TIMEOUT)
                # 클라이언트는 DEADLINE에 떠나지만 단계는 자기 타임아웃까지 계속 일한다
                if t >= DEADLINE:
                    wasted_hops += 1
                    wasted_work += spent
                elif t + spent > DEADLINE:
                    wasted_work += t + spent - DEADLINE
                t += spent
                if spent < work:
                    done = False
                    break
        if done and t <= DEADLINE:
            ok += 1
    return {"ok": ok / REQUESTS,
            "wasted_hops": wasted_hops / REQUESTS,
            "wasted_ms": wasted_work / REQUESTS * 1000}


def main() -> None:
    rows = []
    works = draw_works(random.Random(SEED))
    for key, label in POLICIES:
        r = run(works, key)
        r.update(key=key, label=label)
        rows.append(r)
        print(f"{label}: 성공률 {r['ok'] * 100:.1f}%, 마감 뒤 시작 단계 {r['wasted_hops']:.3f}개/요청, "
              f"마감 뒤 일한 시간 {r['wasted_ms']:.1f}ms/요청")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows: list) -> None:
    w, h, left = 720, 260, 190
    top, bottom = 60, 30
    maxv = max(r["wasted_ms"] for r in rows) or 1.0
    bar_h = (h - top - bottom) / len(rows)
    colors = {"fixed": "#e0654e", "budget": "#4a7bd1"}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
             f'font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">마감 뒤 낭비된 일</title>',
             '<desc id="desc">클라이언트가 떠난 뒤 단계들이 쓴 시간, 요청당 평균</desc>',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             '<text x="20" y="30" font-size="16">클라이언트가 떠난 뒤 단계가 쓴 시간 (요청당 평균, 10,000건)</text>']
    for i, r in enumerate(rows):
        y = top + i * bar_h
        bw = (w - left - 230) * r["wasted_ms"] / maxv
        parts.append(f'<text x="20" y="{y + bar_h / 2 + 5:.1f}" font-size="14">{r["label"]}</text>')
        parts.append(f'<rect x="{left}" y="{y + 10:.1f}" width="{max(bw, 2):.1f}" height="{bar_h - 20:.1f}" '
                     f'fill="{colors[r["key"]]}"/>')
        parts.append(f'<text x="{left + max(bw, 2) + 8:.1f}" y="{y + bar_h / 2 + 5:.1f}" font-size="13">'
                     f'{r["wasted_ms"]:.1f}ms · 성공 {r["ok"] * 100:.1f}%</text>')
    parts.append('</svg>')
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
