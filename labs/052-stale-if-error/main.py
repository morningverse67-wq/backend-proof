"""Count stale-if-error reads and origin calls during an outage on a deterministic clock."""

import argparse
from pathlib import Path

TTL_EXPIRED_AT = 0       # the cached v1 expires at t=0; the origin already has v2
OUTAGE_END_MS = 600      # the origin answers again from t=600 ms
READS = 1000             # one read per ms for 1,000 ms
COOLDOWN_MS = 100        # after a failed origin call, wait this long before trying again
STALE_WINDOWS = (0, 100, 500, 1000)


def simulate(stale_window, cooldown=0):
    stale_served = errors = origin_calls = 0
    last_fail = None
    for now in range(READS):
        if now >= OUTAGE_END_MS:
            continue                 # origin is back and v2 is cached: fresh hits, not counted here
        if last_fail is None or now - last_fail >= cooldown:
            origin_calls += 1        # try the origin; it fails during the outage
            last_fail = now
        if now - TTL_EXPIRED_AT <= stale_window:
            stale_served += 1        # serve the expired v1 (stale-if-error)
        else:
            errors += 1
    return stale_window, stale_served, errors, origin_calls, OUTAGE_END_MS


def write_svg(results):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="840" height="350" viewBox="0 0 840 350" role="img" aria-labelledby="title">',
             '<title id="title">Stale-if-error: stale reads and errors during outage</title>',
             '<rect width="840" height="350" fill="#fff"/>',
             '<g font-family="system-ui,sans-serif" fill="#182334">',
             '<text x="24" y="38" font-size="24">Stale-if-error: stale reads vs errors during outage</text>',
             '<text x="24" y="67">600 ms outage · 1 read per ms · cooldown 100 ms after failed origin call</text>',
             '<text x="24" y="105">Stale window</text>',
             '<text x="150" y="105">Stale reads (max 600)</text>',
             '<text x="470" y="105">Errors (max 600)</text>']
    for row, (window, stale, errs, _, total) in enumerate(results):
        y = 133 + row * 51
        parts.append(f'<text x="24" y="{y+16}">{window} ms</text>')
        for x, value, color, label in [(150, stale, '#b45309', f'{stale:,} ({100*stale/total:.1f}%)'),
                                       (470, errs, '#dc2626', f'{errs:,} ({100*errs/total:.1f}%)')]:
            parts.append(f'<rect x="{x}" y="{y}" width="220" height="20" rx="4" fill="#edf0f4"/>')
            parts.append(f'<rect x="{x}" y="{y}" width="{220*value/total:.2f}" height="20" rx="4" fill="{color}"/>')
            parts.append(f'<text x="{x+232}" y="{y+16}">{label}</text>')
    parts.append('</g></svg>')
    Path(__file__).with_name('result.svg').write_text('\n'.join(parts) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write-svg', action='store_true')
    args = parser.parse_args()
    results = [simulate(w, COOLDOWN_MS) for w in STALE_WINDOWS]
    print('window_ms  stale_served  errors  origin_calls(cooldown 100ms)  outage_reads')
    for window, stale, errs, calls, total in results:
        print(f'{window:>9} {stale:>13} {errs:>7} {calls:>29} {total:>13}')
    print('--- no cooldown ---')
    for w in STALE_WINDOWS:
        _, stale, errs, calls, total = simulate(w, 0)
        print(f'{w:>9} {stale:>13} {errs:>7} {calls:>29} {total:>13}')
    if args.write_svg:
        write_svg(results)


if __name__ == '__main__':
    main()
