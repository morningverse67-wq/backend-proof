"""배치 압축 전후 전송 바이트: 메시지를 몇 건씩 묶어 압축하면 한 건당 몇 바이트가 나가는가.
주문 이벤트 메시지 1,000건을 JSON으로 만든다. 묶음 크기 B(1, 10, 50, 100, 500, 1000)마다
묶음 하나를 zlib(레벨 6)으로 압축하고, 전체 전송 바이트를 잰다.
메시지 내용은 random.Random(42)로 만들어 매번 같다. 표준 라이브러리만 쓴다.
소비 지연(네트워크 전송 시간)은 재지 않았다. 바이트만 잰다.
실행: /usr/bin/python3 labs/081-batch-compression-bytes/main.py --write-svg
"""
import json
import random
import sys
import zlib

MESSAGES = 1000
BATCH_SIZES = [1, 10, 50, 100, 500, 1000]
PRODUCTS = [f"SKU-{i:04d} {w}" for i, w in enumerate(
    ["레드 머그컵", "면 티셔츠", "무선 이어폰", "노트북 파우치", "텀블러 500ml", "요가 매트",
     "블루투스 스피커", "가죽 지갑", "접이식 우산", "수면 안대"] * 20)]
STATUSES = ["PAID", "PACKED", "SHIPPED", "DELIVERED", "CANCEL_REQUESTED"]


def make_messages(n, seed=42):
    rng = random.Random(seed)
    msgs = []
    ts = 1_767_225_600_000  # 2026-01-01 00:00:00 KST, ms
    for i in range(n):
        ts += rng.randint(50, 900)
        item_count = rng.randint(1, 3)
        items = [{"sku": rng.choice(PRODUCTS), "qty": rng.randint(1, 4),
                  "unit_price": rng.choice([9900, 12900, 15800, 19900, 25000])}
                 for _ in range(item_count)]
        msg = {"event": "order.status_changed", "order_id": 100000 + i,
               "user_id": rng.randint(1, 5000), "status": rng.choice(STATUSES),
               "items": items, "occurred_at": ts, "source": "checkout-web"}
        msgs.append(json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return msgs


def batch_bytes(msgs, size):
    """묶음마다 압축한 바이트 합계. 묶음 안에서만 압축 사전이 쌓인다(묶음끼리는 공유 안 함)."""
    raw = sum(len(m) for m in msgs)
    total = 0
    for start in range(0, len(msgs), size):
        chunk = b"\n".join(msgs[start:start + size])
        total += len(zlib.compress(chunk, 6))
    return raw, total


def main():
    msgs = make_messages(MESSAGES)
    raw_total = sum(len(m) for m in msgs)
    rows = []
    for size in BATCH_SIZES:
        raw, sent = batch_bytes(msgs, size)
        rows.append((size, sent, sent / MESSAGES, sent / raw))
    print(f"메시지 {MESSAGES:,}건, 원본 합계 {raw_total:,} B (건당 {raw_total / MESSAGES:.1f} B)")
    for size, sent, per, ratio in rows:
        print(f"묶음 {size}건: 전송 {sent:,} B, 건당 {per:.1f} B, 원본 대비 {ratio * 100:.1f}%")
    if "--write-svg" in sys.argv:
        write_chart(rows)


def write_chart(rows):
    width, height, left, top = 760, 90 + len(rows) * 40, 150, 60
    bar_w, bar_h, gap = 360, 22, 18
    max_v = max(per for _, _, per, _ in rows) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="13">',
             f'<rect width="{width}" height="{height}" fill="white"/>',
             '<text x="20" y="28" font-size="15" font-weight="bold">묶음 크기별 메시지 한 건당 전송 바이트</text>']
    for idx, (size, _, per, _) in enumerate(rows):
        y = top + idx * (bar_h + gap)
        bw = bar_w * per / max_v
        parts.append(f'<text x="20" y="{y + 16}">묶음 {size}건</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{bw:.1f}" height="{bar_h}" fill="#4a7fb0"/>')
        parts.append(f'<text x="{left + bw + 6:.1f}" y="{y + 16}">{per:.1f} B</text>')
    parts.append('</svg>')
    with open(__file__.rsplit("/", 1)[0] + "/result.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")


if __name__ == "__main__":
    main()
