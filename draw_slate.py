#!/usr/bin/env python3
"""Draw the team logos for the large size of the Sports Guide widget, as a set of pictures.

Usage: python3 draw_slate.py data.json slate.png

slate.png has the day's first 14 games by start time. slate-1.png leaves out the first
game, slate-2.png the first two, and so on, each with up to 14 games. As games end, the
widget moves on to the next picture. Pictures of an earlier, longer day are deleted.

The widget lays one see-through picture behind its grid of 2 columns and up to 7 rows and
draws rankings, times, channels, icons and scores on top. Each game has its 2 logos at the
sides of its cell. With fewer games the rows are taller and the logos larger. The sizes
below are the same numbers as in the widget's widget.js ("SLATE"): change both or neither.
"""
import glob, io, json, os, re, sys, time, urllib.request
from functools import lru_cache
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

SCALE = 3                       # pixels per point
W, H, MOST, LEAST_ROWS = 302, 286, 14, 4
COL, COL2, PAD_Y = 142.5, 159.5, 1   # a cell's width, where column 2 starts, the space over a cell
RANK_H = 14                     # the height of a ranking, over its logo
ESPN = re.compile(r"^([a-z]+)/([a-z0-9.-]+)/(\d+)/(\d+)/(\d+)$")
SIDES = re.compile(r"^(.*?)\s+(at|vs\.?|@)\s+(.*)$", re.I)
# National teams, by the 3-letter codes of ESPN's country flags: a game of 2 of them that ESPN does
# not list (the World Juniors, say) gets their flags. The same list is in the widget's widget.js ("FLAGS").
FLAGS = {"usa": "usa", "united states": "usa", "canada": "can", "mexico": "mex", "slovakia": "svk", "czechia": "cze",
    "czech republic": "cze", "sweden": "swe", "finland": "fin", "latvia": "lat", "germany": "ger", "switzerland": "sui",
    "denmark": "den", "norway": "nor", "austria": "aut", "kazakhstan": "kaz", "russia": "rus", "slovenia": "slo",
    "france": "fra", "italy": "ita", "japan": "jpn", "england": "eng", "scotland": "sco", "wales": "wal",
    "ireland": "irl", "spain": "esp", "portugal": "por", "netherlands": "ned", "belgium": "bel", "brazil": "bra",
    "argentina": "arg", "australia": "aus", "new zealand": "nzl", "south africa": "rsa", "south korea": "kor",
    "china": "chn", "poland": "pol", "hungary": "hun", "croatia": "cro", "great britain": "gbr", "colombia": "col",
    "uruguay": "uru", "chile": "chi", "nigeria": "nga", "morocco": "mar", "egypt": "egy", "ukraine": "ukr"}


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


@lru_cache(maxsize=None)
def flag(code):
    try:
        return picture(f"https://a.espncdn.com/i/teamlogos/countries/500/{code}.png")
    except Exception as e:
        print(f"note: no flag for {code}: {e}")
        return None


def country(name):
    return FLAGS.get(re.sub(r"^#\d+\s+", "", name.strip()).lower())


@lru_cache(maxsize=None)
def logo(sport, league, team):
    if sport == "flag":
        return flag(team)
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


def sides(g):
    """The teams of a game that has logos, or None if the widget writes the names."""
    e, m = ESPN.match(str(g.get("espn", "")).strip()), SIDES.match(g["game"].strip()[:40])
    if m and not str(g.get("espn", "")).strip() and country(m.group(1)) and country(m.group(3)):
        e = re.match(r"(.*)/(.*)/(.*)/(.*)/(.*)", f"flag/-/0/{country(m.group(1))}/{country(m.group(3))}")
    if not e or not m:
        return None
    ra, rb = ranked(m.group(1)), ranked(m.group(3))
    if max(ra, rb) > 2:
        return None
    return e.groups(), bool(ra or rb), m.group(1), m.group(3)


def draw(games):
    """One picture of up to 14 games, and how many logos it has."""
    slate = Image.new("RGBA", (W * SCALE, H * SCALE), (0, 0, 0, 0))
    pen, font, drawn = ImageDraw.Draw(slate), ImageFont.load_default(11 * SCALE), 0
    row = H / max(LEAST_ROWS, (len(games) + 1) // 2)
    for i, g in enumerate(games):
        s = sides(g)
        if not s:
            continue
        (sport, league, _, ta, tb), has_rank, na, nb = s
        size = min(30, int(row - 2 - RANK_H)) if has_rank else min(32, int(row - 12))
        x0, y0 = (COL2 if i % 2 else 0), (i // 2) * row + PAD_Y
        y = y0 + (row - 2) / 2 + (RANK_H / 2 if has_rank else 0)   # the ranking stands over the logo
        for team, x, name in ((ta, x0 + size / 2, na), (tb, x0 + COL - size / 2, nb)):
            cx, cy = x * SCALE, y * SCALE
            im = logo(sport, league, team)
            if im:
                k = size * SCALE / max(im.size)
                im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
                slate.alpha_composite(im, (max(0, round(cx - im.width / 2)), max(0, round(cy - im.height / 2))))
                drawn += 1
            else:   # no logo: 3 letters of the name in its place
                pen.text((cx, cy), re.sub(r"^#\d+\s|[^A-Za-z ]", "", name)[:3].upper(), font=font, fill="white", anchor="mm")
    return slate, drawn


def main(src, out):
    data = json.load(open(src, encoding="utf-8"))
    games = [g for g in data["games"] if str(g.get("game", "")).strip()][:30]
    games = sorted(games, key=start)
    for g in games:
        if not sides(g):
            print(f"names only: {g['game']}")
    stem = os.path.splitext(out)[0]
    for old in glob.glob(glob.escape(stem) + "-*.png"):
        if re.fullmatch(r"-\d+\.png", old[len(stem):]):
            os.remove(old)
    logos = 0
    for k in range(max(1, len(games))):
        slate, drawn = draw(games[k:k + MOST])
        # 256 colors look the same at this size, and keep the repository small
        slate.quantize(256, method=Image.Quantize.FASTOCTREE).save(f"{stem}-{k}.png" if k else out, optimize=True)
        logos = logos or drawn
    print(f"slate for {data.get('date')}: {len(games)} games, {max(1, len(games))} pictures, {logos} logos in the first")


if __name__ == "__main__":
    main(*sys.argv[1:3])
