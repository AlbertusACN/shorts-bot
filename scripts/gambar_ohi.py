"""Gambar maskot Ohi (gelembung ungu dari logo OhTernyata) dalam beberapa ekspresi.

Hasil: assets/ohi/<ekspresi>.svg dan .png (600x660, latar transparan).
Jalankan sekali saja kalau mau mengubah desain Ohi:  python scripts/gambar_ohi.py
(butuh: pip install playwright && playwright install chromium)
"""
from __future__ import annotations

from pathlib import Path

UNGU, UNGU_TERANG, KUNING, PINK, NAVY = "#5B2EFF", "#8A6BFF", "#FFD23F", "#FF4D8D", "#16133A"
OUT = Path(__file__).resolve().parent.parent / "assets" / "ohi"

# badan gelembung (diambil dari bentuk logo, ekor di kiri bawah)
BADAN = ("M300 90 C455 90 545 185 545 300 C545 420 450 505 300 505 C272 505 250 502 225 496 "
         "L128 566 L150 470 C92 432 55 372 55 300 C55 185 145 90 300 90Z")


def mata(cx, cy, rx=50, ry=60, px=0, py=0, pr=26):
    return (f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="#fff" stroke="{NAVY}" stroke-width="9"/>'
            f'<circle cx="{cx + px}" cy="{cy + py}" r="{pr}" fill="{NAVY}"/>'
            f'<circle cx="{cx + px + pr * 0.35}" cy="{cy + py - pr * 0.4}" r="{pr * 0.32}" fill="#fff"/>')


def mata_tutup(cx, cy, w=46):  # ^ ^
    return (f'<path d="M{cx - w} {cy + 14} Q{cx} {cy - 34} {cx + w} {cy + 14}" fill="none" stroke="{NAVY}" '
            f'stroke-width="13" stroke-linecap="round"/>')


def alis(x1, y1, x2, y2):
    return f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{NAVY}" stroke-width="12" stroke-linecap="round"/>'


def pipi():
    return (f'<ellipse cx="178" cy="345" rx="30" ry="17" fill="{PINK}" opacity=".75"/>'
            f'<ellipse cx="422" cy="345" rx="30" ry="17" fill="{PINK}" opacity=".75"/>')


def lengan(d):
    return (f'<path d="{d}" fill="none" stroke="#fff" stroke-width="64" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="none" stroke="{NAVY}" stroke-width="40" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="{d}" fill="none" stroke="{UNGU}" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"/>')


def tanda(teks, x, y, s=90, rot=0, warna=KUNING):
    return (f'<text x="{x}" y="{y}" font-family="Inter Display, Inter, sans-serif" font-weight="900" font-size="{s}" '
            f'fill="{warna}" stroke="{NAVY}" stroke-width="7" paint-order="stroke" text-anchor="middle" '
            f'transform="rotate({rot} {x} {y})">{teks}</text>')


def kilau(x, y, r=26, warna=KUNING):
    k = r * 0.28
    return (f'<path d="M{x} {y - r} Q{x + k} {y - k} {x + r} {y} Q{x + k} {y + k} {x} {y + r} Q{x - k} {y + k} '
            f'{x - r} {y} Q{x - k} {y - k} {x} {y - r}Z" fill="{warna}" stroke="{NAVY}" stroke-width="5"/>')


MULUT_SENYUM = f'<path d="M248 372 Q300 440 352 372 Z" fill="{NAVY}"/><path d="M272 402 Q300 425 328 402 Q300 392 272 402Z" fill="{PINK}"/>'

EKSPRESI = {
    "senang": dict(
        muka=mata(235, 255) + mata(365, 255) + pipi() + MULUT_SENYUM,
        depan=lengan("M70 330 Q30 300 38 250") + lengan("M530 330 Q570 300 562 250")),
    "kaget": dict(
        muka=mata(235, 250, 56, 68, 0, 6, 20) + mata(365, 250, 56, 68, 0, 6, 20) + alis(190, 160, 260, 148)
        + alis(340, 148, 410, 160) + f'<ellipse cx="300" cy="400" rx="34" ry="42" fill="{NAVY}"/>'
        + f'<ellipse cx="300" cy="415" rx="20" ry="18" fill="{PINK}"/>',
        depan=lengan("M70 320 Q20 260 50 190") + lengan("M530 320 Q580 260 550 190"),
        atas=tanda("!", 120, 120, 120, -14) + tanda("!", 492, 110, 120, 14)),
    "mikir": dict(
        muka=mata(235, 260, px=14, py=-20) + mata(365, 260, px=14, py=-20) + alis(195, 182, 265, 190)
        + alis(330, 168, 405, 150) + f'<path d="M262 395 Q300 380 345 392" fill="none" stroke="{NAVY}" stroke-width="12" stroke-linecap="round"/>',
        depan=lengan("M530 330 Q570 330 575 300"),
        atas=lengan("M140 470 Q230 470 255 425") + tanda("?", 505, 118, 130, 12)),
    "nunjuk": dict(
        muka=mata(235, 255, px=-18, py=-6) + mata(365, 255, px=-18, py=-6) + pipi() + MULUT_SENYUM,
        depan=lengan("M75 300 Q10 250 -5 175") + lengan("M530 330 Q570 300 562 250"),
        atas=kilau(-5, 120, 24)),
    "ketawa": dict(
        muka=mata_tutup(235, 255) + mata_tutup(365, 255) + pipi()
        + f'<path d="M225 355 Q300 480 375 355 Z" fill="{NAVY}"/><path d="M262 420 Q300 455 338 420 Q300 400 262 420Z" fill="{PINK}"/>',
        depan=lengan("M70 330 Q20 330 25 270") + lengan("M530 330 Q580 330 575 270"),
        atas=tanda("ha", 110, 140, 64, -16) + tanda("ha", 500, 120, 64, 16)),
    "bingung": dict(
        muka=mata(235, 258, px=-14, py=-10, pr=22) + mata(365, 258, 44, 52, px=12, py=10, pr=22)
        + alis(190, 175, 265, 188) + alis(335, 195, 405, 175)
        + f'<path d="M255 400 Q275 380 295 400 Q315 420 340 398" fill="none" stroke="{NAVY}" stroke-width="12" stroke-linecap="round"/>'
        + f'<path d="M470 170 Q490 205 470 222 Q450 205 470 170Z" fill="#7FD3FF" stroke="{NAVY}" stroke-width="5"/>',
        depan=lengan("M70 330 Q30 330 30 290") + lengan("M520 250 Q590 200 545 140"),
        atas=tanda("?", 120, 120, 110, -14) + tanda("?", 480, 95, 80, 14)),
    "bangga": dict(
        muka=mata_tutup(235, 262) + mata_tutup(365, 262) + pipi()
        + f'<path d="M245 370 Q300 430 360 365" fill="none" stroke="{NAVY}" stroke-width="13" stroke-linecap="round"/>',
        depan=lengan("M70 320 Q20 270 40 200") + lengan("M530 320 Q580 270 560 200"),
        atas=kilau(95, 130, 30) + kilau(510, 110, 36) + kilau(540, 230, 20, PINK)),
}


def svg(e: dict) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="600" height="660" viewBox="-30 20 640 660">
<g>
<path d="{BADAN}" fill="#fff" stroke="#fff" stroke-width="34" stroke-linejoin="round"/>
<path d="{BADAN}" fill="{UNGU}" stroke="{NAVY}" stroke-width="10" stroke-linejoin="round"/>
<path d="M150 200 Q190 130 270 118" fill="none" stroke="{UNGU_TERANG}" stroke-width="22" stroke-linecap="round"/>
{e["muka"]}
</g>
{e.get("depan", "")}
{e.get("atas", "")}
</svg>'''


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for nama, e in EKSPRESI.items():
        (OUT / f"{nama}.svg").write_text(svg(e))
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("SVG selesai. Untuk PNG: pip install playwright && playwright install chromium, lalu ulangi.")
        return
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 600, "height": 660})
        for nama, e in EKSPRESI.items():
            s = svg(e)
            (OUT / f"{nama}.svg").write_text(s)
            pg.set_content(f'<html><body style="margin:0;background:transparent">{s}</body></html>')
            pg.locator("svg").screenshot(path=str(OUT / f"{nama}.png"), omit_background=True)
        b.close()
    print("selesai:", ", ".join(EKSPRESI))


if __name__ == "__main__":
    main()
