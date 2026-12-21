#!/usr/bin/env python3
"""Draw slate.png: the team logos for the large size of the Sports Guide widget.

Usage: python3 draw_slate.py data.json slate.png

The widget lays this see-through picture behind its grid of 2 columns x 7 rows and
draws rankings, times, channels, icons and scores on top. The sizes below are the same
numbers as in the widget's widget.js ("SLATE"): change both or neither.
"""
import io, json, re, sys, time, urllib.request
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

SCALE = 3                       # pixels per point
W, H, ROWS, MOST = 302, 286, 7, 14
COL2, PAD_Y = 159.5, 1          # where column 2 starts, the space over a cell
LOGO, GAP, STAR, SEP = 20, 4, 18, 16
RANK = {0: 0, 1: 10, 2: 19}     # width of a ranking by its number of digits
ESPN = re.compile(r"^([a-z]+)/([a-z0-9.-]+)/(\d+)/(\d+)/(\d+)$")
SIDES = re.compile(r"^(.*?)\s+(at|vs\.?|@)\s+(.*)$", re.I)


def get(url, tries=3):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "sports-guide"}), timeout=20) as r:
                return r.read()
        except Exception as e:
            err = e
            time.sleep(1 + n)
    raise err


def picture(url):
    im = Image.open(io.BytesIO(get(url))).convert("RGBA")
    box = im.getchannel("A").getbbox()
    return im.crop(box) if box else None


def too_dark(im):
    """True if most of the logo would vanish on the widget's black ground."""
    small = im.resize((40, 40))
    px = [small.getpixel((x, y)) for x in range(40) for y in range(40)]
    px = [p for p in px if p[3] > 128]
    dark = sum(1 for r, g, b, _ in px if 0.299 * r + 0.587 * g + 0.114 * b < 55)
    return not px or dark / len(px) > 0.6


def logo(sport, league, team):
    urls = {}
    try:
        t = json.loads(get(f"https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/teams/{team}"))["team"]
        for l in t.get("logos", []):
            urls.setdefault("dark" if "dark" in l.get("rel", []) else "default", l["href"])
    except Exception as e:
        print(f"note: no team page for {sport}/{league}/{team}: {e}")
    if "default" not in urls:
        kind = "ncaa" if "college" in league else "soccer" if sport == "soccer" else None
        if not kind:
            return None
        urls["default"] = f"https://a.espncdn.com/i/teamlogos/{kind}/500/{team}.png"
    try:
        im = picture(urls["default"])
    except Exception as e:
        print(f"note: no logo for {sport}/{league}/{team}: {e}")
        return None
    if im and "dark" in urls and too_dark(im):
        try:
            im = picture(urls["dark"]) or im
        except Exception:
            pass
    return im


def start(g):
    try:
        return datetime.fromisoformat(str(g.get("start", "")).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0


def ranked(name):
    m = re.match(r"^#(\d+)\s", name)
    return len(m.group(1)) if m else 0


def spots(g):
    """The x of both logos in a cell, or None if the widget writes the names."""
    e, m = ESPN.match(str(g.get("espn", "")).strip()), SIDES.match(g["game"].strip()[:40])
    if not e or not m:
        return None
    ra, rb = ranked(m.group(1)), ranked(m.group(3))
    if max(ra, rb) > 2:
        return None
    x = STAR + GAP if g.get("mine") is True else 0
    x += RANK[ra] + GAP if ra else 0
    a = x
    x += LOGO + GAP + SEP + GAP
    x += RANK[rb] + GAP if rb else 0
    return e.groups(), a, x, m.group(1), m.group(3)


def main(src, out):
    data = json.load(open(src, encoding="utf-8"))
    games = [g for g in data["games"] if str(g.get("game", "")).strip()][:30]
    games = sorted(games, key=start)[:MOST]
    slate = Image.new("RGBA", (W * SCALE, H * SCALE), (0, 0, 0, 0))
    draw, font, drawn = ImageDraw.Draw(slate), ImageFont.load_default(8 * SCALE), 0
    for i, g in enumerate(games):
        s = spots(g)
        if not s:
            print(f"names only: {g['game']}")
            continue
        (sport, league, _, ta, tb), xa, xb, na, nb = s
        x0, y0 = (COL2 if i % 2 else 0), (i // 2) * H / ROWS + PAD_Y
        for team, x, name in ((ta, xa, na), (tb, xb, nb)):
            cx, cy = (x0 + x + LOGO / 2) * SCALE, (y0 + LOGO / 2) * SCALE
            im = logo(sport, league, team)
            if im:
                k = LOGO * SCALE / max(im.size)
                im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
                slate.alpha_composite(im, (max(0, round(cx - im.width / 2)), max(0, round(cy - im.height / 2))))
                drawn += 1
            else:   # no logo: 3 letters of the name in its place
                draw.text((cx, cy), re.sub(r"^#\d+\s|[^A-Za-z ]", "", name)[:3].upper(), font=font, fill="white", anchor="mm")
    slate.save(out)
    print(f"slate for {data.get('date')}: {len(games)} games, {drawn} logos, {out}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
