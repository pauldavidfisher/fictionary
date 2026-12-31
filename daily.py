"""Daily Word: one obscure word a day, played whenever you like.

Each player writes a fake definition (in a family club), then picks the real definition from a list
of club members' bluffs and "house" decoys. Scores: 2 for finding the real one, plus 1 for every
club member your bluff fools. Results are stored in SQLite so they survive restarts when DATA_DIR
points at a persistent disk.
"""
import datetime as dt
import json
import os
import random
import re
import secrets
import sqlite3
import threading
import time
from zoneinfo import ZoneInfo

from flask import jsonify, render_template, request

import dictionary
from words import WORDS

ET = ZoneInfo("America/New_York")
EPOCH = dt.date(2026, 12, 27)          # Daily Word #1
DATA_DIR = os.environ.get("DATA_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
DB_PATH = os.path.join(DATA_DIR, "daily.sqlite3")
OPTIONS = 5                            # definitions to choose from (always at least one "house" decoy)
MAX_CLUB_BLUFFS = 3                    # of which, at most this many come from club members
KEEP_DAYS = 14                         # older days are deleted
_lock = threading.RLock()


def today():
    fake = os.environ.get("DAILY_FAKE_DATE")   # for testing
    return dt.date.fromisoformat(fake) if fake else dt.datetime.now(ET).date()


def seconds_to_next():
    now = dt.datetime.now(ET)
    nxt = dt.datetime.combine(now.date() + dt.timedelta(days=1), dt.time(), tzinfo=ET)
    return int((nxt - now).total_seconds())


def day_number(d):
    return (d - EPOCH).days + 1


def clean_club(c):
    return re.sub(r"[^A-Z0-9]", "", str(c or "").upper())[:16]


def clean_name(n):
    return " ".join(str(n or "").split())[:16]


# ---- storage ---------------------------------------------------------------

def db():
    os.makedirs(DATA_DIR, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with _lock, db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS days (
            day TEXT PRIMARY KEY, word TEXT, pos TEXT, def TEXT, src TEXT, decoys TEXT);
        CREATE TABLE IF NOT EXISTS plays (
            id TEXT PRIMARY KEY, day TEXT, club TEXT, name_key TEXT, name TEXT,
            bluff TEXT, options TEXT, vote TEXT, found INTEGER, created TEXT, voted TEXT,
            UNIQUE(day, club, name_key));
        CREATE INDEX IF NOT EXISTS plays_day_club ON plays(day, club);
        """)


def prune(con, d):
    cutoff = (d - dt.timedelta(days=KEEP_DAYS)).isoformat()
    con.execute("DELETE FROM plays WHERE day < ?", (cutoff,))
    con.execute("DELETE FROM days WHERE day < ?", (cutoff,))


def pick_word(d):
    """Today's word: one Merriam-Webster lookup a day (a few retries), else the built-in deck."""
    rng = random.Random(f"fictionary-daily-{d.isoformat()}")
    if dictionary.enabled() and dictionary.CANDIDATES:
        start = time.monotonic()
        for w in rng.sample(dictionary.CANDIDATES, min(5, len(dictionary.CANDIDATES))):
            if time.monotonic() - start > 15:      # give up and use the built-in deck
                break
            found = dictionary.senses(w)
            if found:
                return dict(found[0], src="mw")
    w = WORDS[rng.randrange(len(WORDS))]
    return {"w": w[0], "pos": w[1], "d": w[2], "src": "deck"}


def house_decoys(d, word, n=OPTIONS):
    """Real definitions of other words: believable decoys nobody in the family wrote."""
    rng = random.Random(f"decoys-{d.isoformat()}")
    pool = [w for w in WORDS if w[0] != word["w"]]
    same = [w for w in pool if w[1] == word["pos"]]
    rng.shuffle(same)
    rest = [w for w in pool if w not in same]
    rng.shuffle(rest)
    return [dictionary._tidy(w[2]) for w in (same + rest)[:n]]


_fetch_lock = threading.Lock()     # one dictionary lookup at a time, without blocking other games


def _stored_day(key):
    with _lock, db() as con:
        row = con.execute("SELECT * FROM days WHERE day=?", (key,)).fetchone()
        return dict(row) if row else None


def get_day(d):
    key = d.isoformat()
    row = _stored_day(key)
    if row:
        return row
    with _fetch_lock:
        row = _stored_day(key)                    # another request may have just fetched it
        if row:
            return row
        word = pick_word(d)                       # network (outside the shared lock): once a day
        decoys = house_decoys(d, word)
    with _lock:
        with db() as con:
            con.execute("INSERT OR IGNORE INTO days VALUES (?,?,?,?,?,?)",
                        (key, word["w"], word["pos"], word["d"], word["src"], json.dumps(decoys)))
            prune(con, d)
            return dict(con.execute("SELECT * FROM days WHERE day=?", (key,)).fetchone())


# ---- game logic -------------------------------------------------------------

def board(con, key, club):
    """Today's club results: everyone who has voted, with points."""
    rows = con.execute("SELECT * FROM plays WHERE day=? AND club=?", (key, club)).fetchall()
    fooled = {}
    for r in rows:
        if r["vote"] and r["vote"].startswith("p:"):
            fooled[r["vote"][2:]] = fooled.get(r["vote"][2:], 0) + 1
    out = []
    for r in rows:
        if r["vote"] is None:
            continue
        f = fooled.get(r["id"], 0)
        out.append({"name": r["name"], "found": bool(r["found"]), "fooled": f,
                    "points": (2 if r["found"] else 0) + f, "bluff": r["bluff"]})
    out.sort(key=lambda x: (-x["points"], x["name"].lower()))
    return out, fooled


def build_options(con, day, play_id, club):
    """The real definition, up to 3 club bluffs (not your own), and house decoys: shuffled, opaque ids."""
    opts = [("real", day["def"])]
    if club:
        others = con.execute(
            "SELECT id, bluff FROM plays WHERE day=? AND club=? AND id<>? AND bluff IS NOT NULL AND bluff<>''",
            (day["day"], club, play_id)).fetchall()
        others = list(others)
        random.shuffle(others)
        seen = {day["def"].casefold()}
        for r in others:
            if len(opts) > MAX_CLUB_BLUFFS or r["bluff"].casefold() in seen:
                continue
            seen.add(r["bluff"].casefold())
            opts.append(("p:" + r["id"], r["bluff"]))
    for i, d in enumerate(json.loads(day["decoys"])):
        if len(opts) >= OPTIONS:
            break
        if d.casefold() not in {t.casefold() for _, t in opts}:
            opts.append((f"h:{i}", d))
    random.shuffle(opts)
    # the browser only sees random tokens, never which option is real
    return [{"token": secrets.token_hex(6), "ref": ref, "text": text} for ref, text in opts]


def public_state(con, day, club, play):
    d = dt.date.fromisoformat(day["day"])
    st = {
        "num": day_number(d), "date": day["day"], "club": club,
        "word": {"w": day["word"], "pos": day["pos"]},
        "stage": "new",
        "secondsLeft": seconds_to_next(),
        "clubPlayers": con.execute("SELECT COUNT(*) FROM plays WHERE day=? AND club=? AND vote IS NOT NULL",
                                   (day["day"], club)).fetchone()[0] if club else 0,
    }
    if play is None:
        return st
    opts = json.loads(play["options"]) if play["options"] else None
    if play["vote"] is None:
        st["stage"] = "vote" if opts else "bluff"
        if opts:
            st["options"] = [{"token": o["token"], "text": o["text"]} for o in opts]
        st["myBluff"] = play["bluff"]
        return st
    rows, fooled = board(con, day["day"], club) if club else ([], {})
    picked = next((o for o in opts if o["ref"] == play["vote"]), None)
    st.update({
        "stage": "done",
        "real": day["def"], "credit": dictionary.CREDIT if day["src"] == "mw" else None,
        "found": bool(play["found"]),
        "picked": picked["text"] if picked else None,
        "pickedWho": picked_who(con, picked),
        "myBluff": play["bluff"],
        "myFooled": fooled.get(play["id"], 0),
        "points": (2 if play["found"] else 0) + fooled.get(play["id"], 0),
        "board": rows,
    })
    return st


def picked_who(con, picked):
    """Whose definition the player fell for: a club member's name, "house" for a decoy, None if real."""
    if not picked or picked["ref"] == "real":
        return None
    if picked["ref"].startswith("h:"):
        return "house"
    row = con.execute("SELECT name FROM plays WHERE id=?", (picked["ref"][2:],)).fetchone()
    return row["name"] if row else None


def register(app, page_meta, tidy):
    init_db()

    def load(club, name):
        day = get_day(today())
        club, name = clean_club(club), clean_name(name)
        with _lock, db() as con:
            play = con.execute("SELECT * FROM plays WHERE day=? AND club=? AND name_key=?",
                               (day["day"], club, name.casefold())).fetchone() if name else None
            return day, club, name, play

    @app.route("/daily")
    @app.route("/daily/<club>")
    def daily_page(club=""):
        club = clean_club(club)
        if club:
            meta = page_meta(f"/daily/{club}", title=f"Club {club} invites you: today's Daily Word",
                             description=f"Join the {club} family club. One strange word a day: write a bluff, "
                                         "spot the real meaning, and see who you fooled. Two minutes, free.", image="daily")
        else:
            meta = page_meta("/daily", title="Daily Word: can you spot the real meaning?",
                             description="What on earth is a bumbershoot? Write a fake definition, find the real one, "
                                         "and see who in the family you fooled. Two minutes a day, free.", image="daily")
        return render_template("daily.html", meta=meta, club=club)

    @app.route("/api/daily")
    def daily_state():
        day, club, name, play = load(request.args.get("club"), request.args.get("name"))
        with _lock, db() as con:
            return jsonify(public_state(con, day, club, play))

    @app.route("/api/daily/bluff", methods=["POST"])
    def daily_bluff():
        data = request.get_json(silent=True) or {}
        day, club, name, play = load(data.get("club"), data.get("name"))
        if not name:
            return jsonify({"error": "Enter your name first."}), 400
        bluff = tidy(data.get("bluff")) if club else ""
        if club and len(bluff) < 4:
            return jsonify({"error": "Write a fake definition first."}), 400
        if club and bluff.casefold() == day["def"].casefold():
            return jsonify({"error": "That's the real definition. Write a fake one."}), 400
        with _lock, db() as con:
            if play and play["options"]:
                return jsonify({"error": "You've already played today's word."}), 409
            pid = play["id"] if play else secrets.token_hex(8)
            if not play:
                con.execute("INSERT INTO plays (id, day, club, name_key, name, created) VALUES (?,?,?,?,?,?)",
                            (pid, day["day"], club, name.casefold(), name, dt.datetime.utcnow().isoformat()))
            opts = build_options(con, day, pid, club)
            con.execute("UPDATE plays SET bluff=?, options=? WHERE id=?", (bluff or None, json.dumps(opts), pid))
            play = con.execute("SELECT * FROM plays WHERE id=?", (pid,)).fetchone()
            return jsonify(public_state(con, day, club, play))

    @app.route("/api/daily/vote", methods=["POST"])
    def daily_vote():
        data = request.get_json(silent=True) or {}
        day, club, name, play = load(data.get("club"), data.get("name"))
        with _lock, db() as con:
            if not play or not play["options"]:
                return jsonify({"error": "Start today's word first."}), 400
            if play["vote"] is not None:
                return jsonify({"error": "Your pick is already in."}), 409
            opts = json.loads(play["options"])
            choice = next((o for o in opts if o["token"] == data.get("token")), None)
            if not choice:
                return jsonify({"error": "Pick one of the definitions."}), 400
            con.execute("UPDATE plays SET vote=?, found=?, voted=? WHERE id=?",
                        (choice["ref"], 1 if choice["ref"] == "real" else 0,
                         dt.datetime.utcnow().isoformat(), play["id"]))
            play = con.execute("SELECT * FROM plays WHERE id=?", (play["id"],)).fetchone()
            return jsonify(public_state(con, day, club, play))
