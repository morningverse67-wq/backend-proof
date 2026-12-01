"""Count hot-key reads and stale versions on a deterministic virtual clock."""

import argparse
from pathlib import Path

WINDOW_MS = 200
READS_PER_MS = 8
REPLICA_STEP_MS = 20


def simulate(copies):
    # Version 1 is already cached everywhere. At t=0 the origin commits v2.
    arrivals = [i * REPLICA_STEP_MS for i in range(copies)]
    versions = [1] * copies
    reads = [0] * copies
    stale = [0] * copies
    for tick in range(WINDOW_MS):
        for slot, arrival in enumerate(arrivals):
            if tick == arrival:
                versions[slot] = 2
        for offset in range(READS_PER_MS):
            slot = (tick * READS_PER_MS + offset) % copies
            reads[slot] += 1
            stale[slot] += versions[slot] < 2
    return copies, max(reads), sum(stale), sum(reads), stale


def write_svg(results):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="840" height="350" viewBox="0 0 840 350" role="img" aria-labelledby="title">',
             '<title id="title">Hot key: peak node reads vs stale reads</title>',
             '<rect width="840" height="350" fill="#fff"/>',
             '<g font-family="system-ui,sans-serif" fill="#182334">',
             '<text x="24" y="38" font-size="24">Hot key: peak node reads vs stale reads</text>',
             '<text x="24" y="67">1,600 reads per case · 200 ms after commit · 20 ms per extra copy</text>',
             '<text x="24" y="105">Copies</text>',
             '<text x="110" y="105">Reads on busiest node (max 1,600)</text>',
             '<text x="470" y="105">Stale reads (max 100%)</text>']
    for row, (copies, peak, stale, total, _) in enumerate(results):
        y = 133 + row * 51
        pct = 100 * stale / total
        parts.append(f'<text x="24" y="{y+16}">{copies}</text>')
        for x, width, color, label in [(110, 220 * peak / total, '#2563eb', f'{peak:,}'),
                                       (470, 220 * stale / total, '#b45309', f'{stale:,} ({pct:.1f}%)')]:
            parts.append(f'<rect x="{x}" y="{y}" width="220" height="20" rx="4" fill="#edf0f4"/>')
            parts.append(f'<rect x="{x}" y="{y}" width="{width:.2f}" height="20" rx="4" fill="{color}"/>')
            parts.append(f'<text x="{x+232}" y="{y+16}">{label}</text>')
    parts.append('</g></svg>')
    Path(__file__).with_name('result.svg').write_text('\n'.join(parts) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-svg', action='store_true')
    args = parser.parse_args()
    results = [simulate(copies) for copies in (1, 2, 4, 8)]
    print('copies  busiest  stale/reads  stale%  stale_per_copy')
    for copies, peak, stale, total, breakdown in results:
        print(f'{copies:>6} {peak:>8} {stale:>5}/{total:<6} {stale/total:>6.1%}  {breakdown}')
    if args.write_svg:
        write_svg(results)


if __name__ == '__main__':
    main()
