"""068. 서킷 닫힌 뒤 트래픽 램프업: 전체 요청을 한꺼번에 흘릴 때와 단계적으로 늘릴 때 재차단 횟수.

표준 라이브러리만 사용한다. 서킷은 막 닫혔고, 요청은 초당 100건(DEMAND)이 들어온다.
의존성은 초당 60건(CAP)까지만 정상으로 답하고, 넘는 호출은 실패한다.
한 초 안에 보낸 호출 중 실패 비율이 30% 이상이면 서킷이 다시 열린다(재차단).
열린 동안 5초(OPEN_S) 동안은 아무것도 보내지 않고 요청을 거절한다. 그 뒤 전략을 처음부터 다시 쓴다.
- 한꺼번에: 매 초 100건 전부 보낸다.
- 단계적: 10건에서 시작해 5초마다 10건씩 올린다. 실패가 한 건이라도 나온 단계는 한 단계 내리고
  그 자리에 10초 머문다. 재차단은 없다고 가정하지 않고 세서 확인한다.
잰 값은 60초 동안의 재차단 횟수, 정상 응답 건수, 열린 동안 거절 건수, 실패 호출 건수다.
각 호출은 즉시 결과가 나온다고 본다. 시간은 초 단위 정수로만 센다.
실행: /usr/bin/python3 labs/068-ramp-up-after-close/main.py --write-svg
"""
import os
import sys

DEMAND = 100          # 초당 들어오는 요청(가정)
CAP = 60              # 의존성이 정상으로 받는 초당 호출 수
TRIP_RATIO = 0.30     # 한 초의 실패 비율이 이 이상이면 재차단
OPEN_S = 5            # 재차단 후 열린 시간(초)
STEP = 10             # 단계적 전략의 한 단계 크기
STAGE_S = 5           # 단계 유지 시간(초)
HOLD_S = 10           # 실패가 나온 뒤 머무는 시간(초)
RUN_S = 60            # 측정 시간(초)


def run(strategy: str) -> dict:
    trips = 0
    ok_total = 0
    fail_total = 0
    rejected_open = 0
    open_left = 0
    rate = DEMAND if strategy == "full" else STEP
    stage_timer = 0
    hold = 0
    for _ in range(RUN_S):
        if open_left > 0:
            rejected_open += DEMAND
            open_left -= 1
            continue
        sent = min(DEMAND, rate)
        ok = min(sent, CAP)
        fail = sent - ok
        ok_total += ok
        fail_total += fail
        if sent and fail / sent >= TRIP_RATIO:
            trips += 1
            open_left = OPEN_S
            rate = DEMAND if strategy == "full" else STEP
            stage_timer = 0
            hold = 0
            continue
        if strategy == "step":
            if fail > 0:
                rate = max(STEP, rate - STEP)
                hold = HOLD_S
                stage_timer = 0
            elif hold > 0:
                hold -= 1
            else:
                stage_timer += 1
                if stage_timer >= STAGE_S and rate < DEMAND:
                    rate += STEP
                    stage_timer = 0
    return {"strategy": strategy, "trips": trips, "ok": ok_total,
            "fail": fail_total, "rejected_open": rejected_open}


def main() -> None:
    rows = [run("full"), run("step")]
    for r in rows:
        name = "한꺼번에" if r["strategy"] == "full" else "단계적"
        print(f"{name}: 재차단 {r['trips']}번, 정상 응답 {r['ok']}건, "
              f"실패 호출 {r['fail']}건, 열린 동안 거절 {r['rejected_open']:,}건")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows: list) -> None:
    w, h, left = 720, 220, 200
    top = 60
    maxv = max(r["trips"] for r in rows) or 1
    bar_h = (h - top - 20) / len(rows)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
             f'font-family="sans-serif" role="img" aria-labelledby="title desc">',
             '<title id="title">램프업 전략별 60초 동안 재차단 횟수</title>',
             '<desc id="desc">한꺼번에 흘리면 재차단이 반복되고 단계적으로 올리면 재차단이 없다</desc>',
             f'<rect width="{w}" height="{h}" fill="white"/>',
             '<text x="20" y="30" font-size="16">전략별 60초 동안 재차단 횟수 (의존성 정상 용량 초당 60건)</text>']
    for i, r in enumerate(rows):
        y = top + i * bar_h
        name = "한꺼번에 100건" if r["strategy"] == "full" else "10건부터 단계적으로"
        bw = (w - left - 260) * r["trips"] / maxv
        parts.append(f'<text x="20" y="{y + bar_h / 2 + 5:.1f}" font-size="14">{name}</text>')
        parts.append(f'<rect x="{left}" y="{y + 10:.1f}" width="{max(bw, 2):.1f}" height="{bar_h - 20:.1f}" '
                     f'fill="#4a7bd1"/>')
        parts.append(f'<text x="{left + max(bw, 2) + 8:.1f}" y="{y + bar_h / 2 + 5:.1f}" font-size="13">'
                     f'재차단 {r["trips"]}번 · 정상 응답 {r["ok"]:,}건</text>')
    parts.append('</svg>')
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
