#!/usr/bin/env python3
"""Keep the home page "Real cars. Real jobs." gallery in sync with Instagram.

  python instagram.py            fetch latest posts (needs IG_TOKEN), save images + data, update index.html
  python instagram.py --render   only re-draw the gallery in index.html from assets/data/instagram.json

Environment:
  IG_TOKEN           Instagram long-lived access token (Instagram API with Instagram Login)
  GH_PAT             optional: GitHub token allowed to write this repo's secrets, used to save the
                     refreshed IG_TOKEN so it never expires
  GITHUB_REPOSITORY  set automatically inside GitHub Actions
The access token is never printed.
"""
import datetime
import html
import io
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(ROOT, "assets", "data", "instagram.json")
IMG_DIR = os.path.join(ROOT, "assets", "img", "insta")
INDEX = os.path.join(ROOT, "index.html")
COUNT = 8
API = "https://graph.instagram.com"
START, END = "<!-- IG:START -->", "<!-- IG:END -->"

KEEP_UPPER = {"BMW", "MINI", "UK", "LCI", "FRM", "FEM", "BDC", "BDC2", "BDC3", "NBT", "EVO", "DME", "ISN", "CIC",
              "MGU", "SOS", "TPMS", "RPA", "SLI", "ECU", "DSC", "VIN", "OBD", "USB", "ID4", "ID5", "ID6", "ID7", "ID8",
              "CAS", "KM", "MPH", "LED", "M", "XDRIVE", "ISTA", "ESYS", "AA", "RDC", "KOMBI", "CAN", "ENET"}


FB_API = "https://graph.facebook.com/v23.0"


def is_fb_token(token):
    """Unified login / system-user tokens (start with EAA) use graph.facebook.com and never expire."""
    return token.startswith("EAA")


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "gc-lab-site-updater"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


def api(path, token, base=API, **params):
    params["access_token"] = token
    try:
        return json.loads(http_get(f"{base}/{path}?{urllib.parse.urlencode(params)}"))
    except urllib.error.HTTPError as e:  # never echo the URL: it contains the token
        detail = e.read().decode("utf-8", "replace")
        detail = re.sub(r"access_token=[^&\s\"]+", "access_token=***", detail)
        raise SystemExit(f"Instagram API error {e.code} on /{path}: {detail[:300]}")


SPECIAL = {"CARPLAY": "CarPlay", "WIFI": "WiFi", "ENTRYNAV": "EntryNav", "ENTRYNAV2": "EntryNav2", "MINIS": "MINIs",
           "IDRIVE": "iDrive", "ANDROID": "Android"}
FLAG_NAMES = {"GB": "UK", "JP": "Japan", "ID": "Indonesia", "IE": "Ireland", "US": "USA", "DE": "Germany"}


def _is_emoji(ch):
    o = ord(ch)
    return o >= 0x1F000 or 0x2600 <= o <= 0x27BF or 0x2B00 <= o <= 0x2BFF or o in (0xFE0F, 0x200D, 0x20E3)


def _flags_to_text(s):
    def repl(m):
        code = "".join(chr(ord(c) - 0x1F1E6 + 65) for c in m.group(0))
        return " " + FLAG_NAMES.get(code, code) + " "
    return re.sub(r"[\U0001F1E6-\U0001F1FF]{2}", repl, s)


def nice_title(caption):
    if not caption:
        return "Recent job"
    first = next((l for l in caption.strip().splitlines() if l.strip()), "")
    first = re.sub(r"https?://\S+|www\.\S+|[#@][\w.\-]+", " ", first)
    # drop leading emoji/flags, then turn flags inside the sentence into words (🇬🇧 -> UK)
    i = 0
    while i < len(first) and (not first[i].isalnum()):
        i += 1
    first = _flags_to_text(first[i:])
    # headline = text up to the first emoji, "!" / "?" or sentence end
    cut = len(first)
    for j, ch in enumerate(first):
        if _is_emoji(ch) or ch in "!?" or (ch == "." and first[j + 1:j + 2] == " "):
            cut = j
            break
    first = first[:cut]
    keep = " .,:;&()'’/+-–—→%°"
    first = "".join(ch if (ch.isalnum() or ch in keep) else " " for ch in first)
    first = re.sub(r"\s+", " ", first).strip(" -–—:!.,")
    letters = [c for c in first if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.7:  # SHOUTY caption -> Title Case
        words = []
        for w in first.split(" "):
            if "-" in w.strip("-") and len(w) > 3:  # e.g. PRE-LCI -> Pre-LCI
                parts = w.split("-")
                words.append("-".join(p.upper() if p.upper() in KEEP_UPPER or re.search(r"\d", p) else p[:1].upper() + p[1:].lower() for p in parts))
                continue
            bare = re.sub(r"[^A-Za-z0-9]", "", w).upper()
            if bare in SPECIAL:
                words.append(SPECIAL[bare])
            elif bare in KEEP_UPPER or re.search(r"\d", w):
                words.append(w.upper())
            elif w.lower() in {"to", "and", "on", "of", "for", "the", "a", "with", "from", "in", "by"} and words:
                words.append(w.lower())
            else:
                words.append(w[:1].upper() + w[1:].lower())
        first = " ".join(words)
    if len(first) > 80:
        first = first[:77].rsplit(" ", 1)[0] + "…"
    return first or "Recent job"


def save_image(url, path):
    raw = http_get(url)
    try:
        from PIL import Image  # resize + strip metadata (incl. GPS) when Pillow is available
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        w, h = im.size
        side = min(w, h)
        im = im.crop(((w - side) // 2, (h - side) // 2, (w - side) // 2 + side, (h - side) // 2 + side))
        im = im.resize((800, 800), Image.LANCZOS)
        im.save(path, "JPEG", quality=82, optimize=True, progressive=True)
    except ImportError:
        with open(path, "wb") as f:
            f.write(raw)


def find_ig_user_id(token):
    """For Facebook-style tokens: IG_USER_ID env, else look it up through the connected Facebook Page."""
    if os.environ.get("IG_USER_ID", "").strip():
        return os.environ["IG_USER_ID"].strip()
    # 1) the token itself lists the Instagram accounts it was granted (granular scopes)
    try:
        dbg = api("debug_token", token, base=FB_API, input_token=token).get("data", {})
        for scope in dbg.get("granular_scopes", []):
            if scope.get("scope", "").startswith("instagram") and scope.get("target_ids"):
                print("Instagram account found from token permissions.")
                return scope["target_ids"][0]
    except SystemExit as e:
        print(f"debug_token lookup failed: {e}")
    # 2) Instagram accounts linked to Facebook Pages the token can see
    try:
        pages = api("me/accounts", token, base=FB_API, fields="instagram_business_account{id,username}")
        for p in pages.get("data", []):
            acct = p.get("instagram_business_account")
            if acct and acct.get("id"):
                print("Instagram account found through a Facebook Page.")
                return acct["id"]
    except SystemExit as e:
        print(f"Page lookup failed: {e}")
    raise SystemExit("Could not find the Instagram account ID for this token.")


def fetch(token):
    fields = "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp"
    if is_fb_token(token):
        try:
            data = api(f"{find_ig_user_id(token)}/media", token, base=FB_API, fields=fields, limit=30)
        except SystemExit as first_error:  # IG_USER_ID wrong? look the account up from the token instead
            if not os.environ.get("IG_USER_ID"):
                raise
            print(f"IG_USER_ID did not work ({first_error}); looking the account up automatically.")
            os.environ.pop("IG_USER_ID")
            data = api(f"{find_ig_user_id(token)}/media", token, base=FB_API, fields=fields, limit=30)
    else:
        data = api("me/media", token, fields=fields, limit=30)
    items = []
    for m in data.get("data", []):
        img = m.get("thumbnail_url") if m.get("media_type") == "VIDEO" else m.get("media_url")
        if not img or not m.get("permalink"):
            continue
        items.append({"id": m["id"], "title": nice_title(m.get("caption")), "permalink": m["permalink"],
                      "date": (m.get("timestamp") or "")[:10], "video": m.get("media_type") == "VIDEO", "img": img})
        if len(items) == COUNT:
            break
    if not items:
        raise SystemExit("Instagram returned no posts; keeping the current gallery.")
    os.makedirs(IMG_DIR, exist_ok=True)
    keep = set()
    for it in items:
        name = f"{it['id']}.jpg"
        keep.add(name)
        dest = os.path.join(IMG_DIR, name)
        if not os.path.exists(dest):
            save_image(it.pop("img"), dest)
        else:
            it.pop("img")
        it["file"] = name
    for old in os.listdir(IMG_DIR):  # drop images that left the latest 8
        if old.endswith(".jpg") and old not in keep:
            os.remove(os.path.join(IMG_DIR, old))
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    with open(DATA, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"updated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                   "items": items}, f, ensure_ascii=False, indent=1)
    print(f"Saved {len(items)} posts.")
    return items


def refresh_token(token):
    """Extend the 60-day token and store the new one as the IG_TOKEN secret (needs GH_PAT)."""
    if is_fb_token(token):
        print("System-user token: never expires, no refresh needed.")
        return
    pat, repo = os.environ.get("GH_PAT"), os.environ.get("GITHUB_REPOSITORY")
    if not pat or not repo:
        print("GH_PAT not set: token not refreshed (it lasts 60 days from creation).")
        return
    try:
        new = api("refresh_access_token", token, grant_type="ig_refresh_token").get("access_token")
    except SystemExit as e:
        print(f"Token refresh skipped: {e}")
        return
    if new:
        env = dict(os.environ, GH_TOKEN=pat)
        r = subprocess.run(["gh", "secret", "set", "IG_TOKEN", "--repo", repo, "--body", new],
                           env=env, capture_output=True, text=True)
        print("Token refreshed and saved." if r.returncode == 0 else f"Could not save refreshed token: {r.stderr[:200]}")


def render():
    if not os.path.exists(DATA) or not os.path.exists(INDEX):
        return False
    items = json.load(open(DATA, encoding="utf-8"))["items"]
    tiles = []
    for it in items:
        t = html.escape(it["title"])
        badge = '<span class="shot-play" aria-hidden="true">▶</span>' if it.get("video") else ""
        tiles.append(f'<a class="shot reveal" href="{html.escape(it["permalink"])}" target="_blank" rel="noopener">'
                     f'<img src="/assets/img/insta/{it["file"]}" alt="{t}" loading="lazy" width="800" height="800">'
                     f'{badge}<span class="shot-cap">{t}</span></a>')
    page = open(INDEX, encoding="utf-8").read()
    if START not in page or END not in page:
        return False
    new = re.sub(re.escape(START) + ".*?" + re.escape(END), lambda _: START + "".join(tiles) + END, page, flags=re.S)
    if new != page:
        with open(INDEX, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
    print("Gallery drawn from", len(items), "posts.")
    return True


if __name__ == "__main__":
    if "--render" not in sys.argv:
        token = os.environ.get("IG_TOKEN", "").strip()
        if not token:
            raise SystemExit("IG_TOKEN is not set.")
        fetch(token)
        refresh_token(token)
    render()
