"""Shared axis drawing for bar/line charts (coordinates in 1x units, drawn on a supersampled canvas)."""
from ..render import fmt_num, font, text_size


def draw_value_axis(d, s, box, axis_max, step, theme, orientation="vertical", grid=True, fsize=13):
    x0, y0, x1, y1 = box
    f = font(fsize * s)
    v = 0.0
    while v <= axis_max + 1e-9:
        if orientation == "vertical":
            y = y1 - (v / axis_max) * (y1 - y0)
            if grid and v > 0:
                d.line([(x0 * s, y * s), (x1 * s, y * s)], fill=theme["grid"], width=max(1, s))
            d.line([((x0 - 5) * s, y * s), (x0 * s, y * s)], fill=theme["axis"], width=s)
            lab = fmt_num(v)
            tw, th = text_size(d, lab, f)
            d.text(((x0 - 9) * s - tw, y * s - th / 2 - 2 * s), lab, fill=theme["fg"], font=f)
        else:
            x = x0 + (v / axis_max) * (x1 - x0)
            if grid and v > 0:
                d.line([(x * s, y0 * s), (x * s, y1 * s)], fill=theme["grid"], width=max(1, s))
            d.line([(x * s, y1 * s), (x * s, (y1 + 5) * s)], fill=theme["axis"], width=s)
            lab = fmt_num(v)
            tw, th = text_size(d, lab, f)
            d.text((x * s - tw / 2, (y1 + 8) * s), lab, fill=theme["fg"], font=f)
        v += step
    d.line([(x0 * s, y0 * s), (x0 * s, y1 * s)], fill=theme["axis"], width=s)
    d.line([(x0 * s, y1 * s), (x1 * s, y1 * s)], fill=theme["axis"], width=s)


def draw_title(d, s, W, text, theme, size=18):
    f = font(size * s, bold=True)
    tw, _ = text_size(d, text, f)
    d.text(((W * s - tw) / 2, 16 * s), text, fill=theme["fg"], font=f)
