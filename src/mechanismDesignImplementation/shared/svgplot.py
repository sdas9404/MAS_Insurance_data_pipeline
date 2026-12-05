"""Small static SVG charts (no plotting library is installed). Colours: validated reference palette slots 1-3."""
from __future__ import annotations

from html import escape

COLORS = ["#257de0", "#f47230", "#00b894"]
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
W, H, L, R, T, B = 720, 400, 70, 20, 70, 60


def _nice(vmax):
    import math
    if vmax <= 0:
        return 1.0, 0.25
    mag = 10 ** math.floor(math.log10(vmax))
    for m in (1, 2, 2.5, 5, 10):
        if vmax <= m * mag:
            return m * mag, m * mag / 4 if m != 2.5 else m * mag / 5


def _frame(title, xlabel, ylabel, ymin, ymax, step, names):
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="system-ui,sans-serif" font-size="12">',
           f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
           f'<text x="{L}" y="22" font-size="15" font-weight="600" fill="{INK}">{escape(title)}</text>']
    if len(names) > 1:
        x = L
        for i, n in enumerate(names):
            out.append(f'<rect x="{x}" y="36" width="10" height="10" rx="2" fill="{COLORS[i]}"/><text x="{x + 15}" y="45" fill="{INK}">{escape(n)}</text>')
            x += 30 + 7 * len(n)
    y = ymin
    while y <= ymax + 1e-9:
        py = H - B - (y - ymin) / (ymax - ymin) * (H - T - B)
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{py:.1f}" y2="{py:.1f}" stroke="{GRID}"/><text x="{L - 8}" y="{py + 4:.1f}" text-anchor="end" fill="{MUTED}">{y:g}</text>')
        y += step
    out.append(f'<text x="{(L + W - R) / 2}" y="{H - 14}" text-anchor="middle" fill="{MUTED}">{escape(xlabel)}</text>')
    out.append(f'<text transform="translate(18,{(T + H - B) / 2}) rotate(-90)" text-anchor="middle" fill="{MUTED}">{escape(ylabel)}</text>')
    return out


def bars(path, title, xlabel, ylabel, categories, series, ref=None, fmt="{:.1f}"):
    """series: list of (name, values)."""
    vmax = max([v for _, vs in series for v in vs] + ([ref[0]] if ref else []))
    ymax, step = _nice(vmax * 1.08)
    out = _frame(title, xlabel, ylabel, 0, ymax, step, [n for n, _ in series])
    group = (W - L - R) / len(categories)
    bw = min(34, group * 0.8 / len(series) - 2)
    for c, cat in enumerate(categories):
        x0 = L + c * group + (group - len(series) * (bw + 2)) / 2
        for i, (name, vals) in enumerate(series):
            hpx = vals[c] / ymax * (H - T - B)
            x = x0 + i * (bw + 2)
            out.append(f'<rect x="{x:.1f}" y="{H - B - hpx:.1f}" width="{bw:.1f}" height="{hpx:.1f}" rx="2" fill="{COLORS[i]}"><title>{escape(name)}, {escape(str(cat))}: {fmt.format(vals[c])}</title></rect>')
            out.append(f'<text x="{x + bw / 2:.1f}" y="{H - B - hpx - 4:.1f}" text-anchor="middle" font-size="10" fill="{INK}">{fmt.format(vals[c])}</text>')
        out.append(f'<text x="{L + (c + .5) * group:.1f}" y="{H - B + 18}" text-anchor="middle" fill="{INK}">{escape(str(cat))}</text>')
    if ref:
        py = H - B - ref[0] / ymax * (H - T - B)
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{py:.1f}" y2="{py:.1f}" stroke="{INK}" stroke-dasharray="5 4"/><text x="{W - R}" y="{py - 5:.1f}" text-anchor="end" fill="{INK}">{escape(ref[1])}</text>')
    out.append("</svg>")
    path.write_text("\n".join(out))


def lines(path, title, xlabel, ylabel, xs, series):
    vmax = max(v for _, vs in series for v in vs)
    ymax, step = _nice(vmax * 1.08)
    out = _frame(title, xlabel, ylabel, 0, ymax, step, [n for n, _ in series])
    px = lambda i: L + 30 + i * (W - L - R - 60) / max(len(xs) - 1, 1)
    py = lambda v: H - B - v / ymax * (H - T - B)
    for i, x in enumerate(xs):
        out.append(f'<text x="{px(i):.1f}" y="{H - B + 18}" text-anchor="middle" fill="{INK}">{escape(str(x))}</text>')
    for s, (name, vals) in enumerate(series):
        pts = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(vals))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{COLORS[s]}" stroke-width="2"/>')
        for i, v in enumerate(vals):
            out.append(f'<circle cx="{px(i):.1f}" cy="{py(v):.1f}" r="4" fill="{COLORS[s]}" stroke="#fff" stroke-width="2"><title>{escape(name)}, {escape(str(xs[i]))}: {v:.2f}</title></circle>')
    out.append("</svg>")
    path.write_text("\n".join(out))


def scatter(path, title, xlabel, ylabel, x, y):
    import math
    xmax, _ = _nice(max(x) * 1.02)
    lim, step = _nice(max(abs(min(y)), abs(max(y))))
    out = _frame(title, xlabel, ylabel, -lim, lim, lim / 4 if lim else 1, ["drivers"])
    px = lambda v: L + v / xmax * (W - L - R)
    py = lambda v: H - B - (v + lim) / (2 * lim) * (H - T - B)
    for i in range(5):
        v = xmax * i / 4
        out.append(f'<text x="{px(v):.1f}" y="{H - B + 18}" text-anchor="middle" fill="{INK}">{v:.3g}</text>')
    out.append(f'<line x1="{L}" x2="{W - R}" y1="{py(0):.1f}" y2="{py(0):.1f}" stroke="{INK}"/>')
    for a, b in zip(x, y):
        out.append(f'<circle cx="{px(a):.1f}" cy="{py(b):.1f}" r="3.5" fill="{COLORS[0]}" fill-opacity="0.6"/>')
    out.append("</svg>")
    path.write_text("\n".join(out))
