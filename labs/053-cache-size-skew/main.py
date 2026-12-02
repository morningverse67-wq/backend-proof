"""Compare an entry-count LRU and a byte-budget LRU when cached value sizes vary widely."""

import argparse
import random
from collections import OrderedDict
from pathlib import Path

SEED = 53
KEYS = 2000
REQUESTS = 200_000
BUDGET_BYTES = 4 * 1024 * 1024          # same memory budget for both caches
SIZE_CLASSES = ((200, 0.80), (2 * 1024, 0.15), (64 * 1024, 0.05))  # (bytes, share of keys)
ZIPF_S = 0.8                            # popularity skew: weight = 1 / rank^s


def make_keys(rng):
    sizes = []
    for _ in range(KEYS):
        r = rng.random()
        acc = 0.0
        for size, share in SIZE_CLASSES:
            acc += share
            if r < acc:
                sizes.append(size)
                break
        else:
            sizes.append(SIZE_CLASSES[-1][0])
    rng.shuffle(sizes)                  # popularity is independent of size
    return sizes


def make_trace(rng):
    weights = [1 / (rank ** ZIPF_S) for rank in range(1, KEYS + 1)]
    return rng.choices(range(KEYS), weights=weights, k=REQUESTS)


def simulate(trace, sizes, max_entries=None, max_bytes=None):
    cache = OrderedDict()               # key -> size, oldest first
    used = peak = hits = over_budget_reads = 0
    for key in trace:
        if key in cache:
            cache.move_to_end(key)
            hits += 1
        else:
            cache[key] = sizes[key]
            used += sizes[key]
            while (max_entries is not None and len(cache) > max_entries) or \
                  (max_bytes is not None and used > max_bytes):
                _, evicted = cache.popitem(last=False)
                used -= evicted
        peak = max(peak, used)
        if used > BUDGET_BYTES:
            over_budget_reads += 1
    return {'hit': hits / REQUESTS, 'peak': peak, 'over': over_budget_reads}


def write_svg(rows):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="840" height="330" viewBox="0 0 840 330" role="img" aria-labelledby="title">',
             '<title id="title">Entry-count LRU vs byte-budget LRU</title>',
             '<rect width="840" height="330" fill="#fff"/>',
             '<g font-family="system-ui,sans-serif" fill="#182334">',
             '<text x="24" y="38" font-size="24">Entry-count LRU vs byte-budget LRU (4 MiB budget)</text>',
             '<text x="24" y="67">2,000 keys · 200,000 requests · sizes 200 B / 2 KiB / 64 KiB</text>',
             '<text x="24" y="105">Policy</text>',
             '<text x="260" y="105">Hit rate</text>',
             '<text x="470" y="105">Peak memory (MiB, budget 4)</text>']
    for row, (name, r, color) in enumerate(rows):
        y = 133 + row * 70
        peak_mib = r['peak'] / (1024 * 1024)
        width = min(220, 220 * peak_mib / 80)
        parts.append(f'<text x="24" y="{y+16}">{name}</text>')
        parts.append(f'<rect x="260" y="{y}" width="200" height="20" rx="4" fill="#edf0f4"/>')
        parts.append(f'<rect x="260" y="{y}" width="{200*r["hit"]:.2f}" height="20" rx="4" fill="{color}"/>')
        parts.append(f'<text x="470" y="{y+16}">{100*r["hit"]:.2f}%</text>')
        parts.append(f'<rect x="590" y="{y}" width="220" height="20" rx="4" fill="#edf0f4"/>')
        parts.append(f'<rect x="590" y="{y}" width="{width:.2f}" height="20" rx="4" fill="{color}"/>')
        parts.append(f'<text x="590" y="{y+40}">{peak_mib:.1f} MiB (budget 초과 읽기 {r["over"]:,}건)</text>')
    parts.append('</g></svg>')
    Path(__file__).with_name('result.svg').write_text('\n'.join(parts) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-svg', action='store_true')
    args = parser.parse_args()
    rng = random.Random(SEED)
    sizes = make_keys(rng)
    trace = make_trace(rng)
    mean = sum(sizes) / len(sizes)
    entries = int(BUDGET_BYTES / mean)  # count limit chosen from the average size
    print(f'mean size {mean:.0f} B, count limit {entries} entries (budget {BUDGET_BYTES} B)')
    count = simulate(trace, sizes, max_entries=entries)
    bytes_ = simulate(trace, sizes, max_bytes=BUDGET_BYTES)
    print('policy            hit_rate  peak_bytes  reads_over_budget')
    print(f'count LRU         {count["hit"]:.4f}  {count["peak"]:>10}  {count["over"]:>17}')
    print(f'byte LRU          {bytes_["hit"]:.4f}  {bytes_["peak"]:>10}  {bytes_["over"]:>17}')
    if args.write_svg:
        write_svg([('개수 기준 LRU', count, '#b45309'), ('바이트 기준 LRU', bytes_, '#0f766e')])


if __name__ == '__main__':
    main()
