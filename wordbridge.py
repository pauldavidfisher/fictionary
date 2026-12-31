"""Word Bridge: find the word that links the clues. Five rounds a day, one guess each, up to 1000 points.

A guess is scored by how close in meaning it is to *every* clue at once, using ConceptNet Numberbatch
word vectors (bridge_data/). For each clue we rank all ~30k words by closeness; a guess's closeness to a
clue is 1 - log(rank)/log(N). Its overall closeness is the *lowest* of these, so a word that fits one
clue but not the other scores almost nothing. Points come from where that lands among all words:
the strongest link we know scores 1000, the 10th best about 730, the 100th about 460.
"""
import datetime as dt
import json
import math
import os
import secrets
import threading

import numpy as np
from flask import jsonify, render_template, request

from daily import _lock, clean_club, clean_name, day_number, db, seconds_to_next, today, KEEP_DAYS

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bridge_data")
KINDS = ["Two-word bridge", "Two-word bridge", "Two-word bridge", "Three-word bridge", "Closest connection"]
R0 = 5000                      # rank at which points reach 0
CREDIT = "Word links from ConceptNet Numberbatch (CC BY-SA 4.0)"

_data = {}
_data_lock = threading.Lock()


def data():
    """Load the word vectors once (about 18 MB in memory)."""
    with _data_lock:
        if not _data:
            z = np.load(os.path.join(HERE, "words.npz"))
            words = [str(w) for w in z["words"]]
            _data.update(
                words=words, vecs=z["vecs"], idx={w: i for i, w in enumerate(words)},
                forms=json.load(open(os.path.join(HERE, "forms.json"))),
                puzzles=json.load(open(os.path.join(HERE, "puzzles.json"))),
                cache={})
            _data["n"] = len(words)
            _data["eligible"] = np.array([w not in _data["forms"] for w in words])
        return _data


def _stem(w, forms):
    w = forms.get(w, [w])[0]
    for suf in ("ies", "es", "s", "ing", "ed", "er", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[:-len(suf)]
    return w


def related(a, b, forms):
    """Same word in another form (plural, -ing...), or sharing most of its spelling."""
    if a == b or _stem(a, forms) == _stem(b, forms):
        return True
    if ({a} | set(forms.get(a, []))) & ({b} | set(forms.get(b, []))):
        return True
    return len(a) > 3 and len(b) > 3 and (a.startswith(b[:max(4, len(b) - 2)]) or b.startswith(a[:max(4, len(a) - 2)]))


def closeness(clue):
    D = data()
    c = D["cache"]
    if clue not in c:
        if len(c) > 64:
            c.clear()
        sims = D["vecs"].astype(np.float32) @ D["vecs"][D["idx"][clue]].astype(np.float32)
        order = np.argsort(-sims)
        rank = np.empty(D["n"], dtype=np.int32)
        rank[order] = np.arange(D["n"])
        c[clue] = 1 - np.log1p(rank) / math.log(D["n"])
    return c[clue]


def puzzle_scores(clues):
    """Overall closeness of every word to all the clues, with clue look-alikes ruled out."""
    D = data()
    key = ("combo",) + tuple(clues)
    if key not in D["cache"]:
        S = np.min(np.stack([closeness(c) for c in clues]), axis=0)
        ok = D["eligible"].copy()
        for c in clues:
            for i, w in enumerate(D["words"]):
                if ok[i] and w[:2] == c[:2] and related(w, c, D["forms"]):
                    ok[i] = False
            ok[D["idx"][c]] = False
        D["cache"][key] = (S, ok)
    return D["cache"][key]


def resolve(text):
    """Map what the player typed to a word we know (its base form if it's a plural etc.)."""
    D = data()
    w = "".join(ch for ch in (text or "").lower() if ch.isalpha())
    if not w:
        return None
    cands = [w]
    for suf, add in (("ies", "y"), ("es", ""), ("s", ""), ("ing", ""), ("ing", "e"), ("ed", ""), ("ed", "e")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            cands.append(w[:-len(suf)] + add)
    for c in cands:
        if c in D["idx"]:
            base = D["forms"].get(c, [c])[0]
            return base if base in D["idx"] else c
    return None


def score(guess, clues):
    S, ok = puzzle_scores(clues)
    D = data()
    g = D["idx"][guess]
    rank = int(np.sum(ok & (S > S[g]))) + 1
    points = 1000 if rank == 1 else max(0, round(1000 * (1 - math.log(rank) / math.log(R0))))
    return rank, points


def todays(d):
    D = data()
    n = day_number(d)
    return n, D["puzzles"][(n - 1) % len(D["puzzles"])]


def init_db():
    with _lock, db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS bridge_plays (
            id TEXT PRIMARY KEY, day TEXT, club TEXT, name_key TEXT, name TEXT, guesses TEXT,
            UNIQUE(day, club, name_key));
        CREATE INDEX IF NOT EXISTS bridge_day_club ON bridge_plays(day, club);
        """)


def club_board(con, key, club):
    rows = con.execute("SELECT * FROM bridge_plays WHERE day=? AND club=?", (key, club)).fetchall()
    out = []
    for r in rows:
        g = json.loads(r["guesses"] or "[]")
        if len(g) < 5:
            continue
        out.append({"name": r["name"], "total": sum(x["points"] for x in g),
                    "rounds": [{"guess": x["guess"], "points": x["points"]} for x in g]})
    out.sort(key=lambda x: (-x["total"], x["name"].lower()))
    return out


def state(con, d, club, play):
    num, puz = todays(d)
    st = {"num": num, "date": d.isoformat(), "club": club, "secondsLeft": seconds_to_next(),
          "rounds": [{"kind": KINDS[i], "clues": p["clues"]} for i, p in enumerate(puz)],
          "results": [], "stage": "new", "credit": CREDIT}
    if play is None:
        return st
    res = json.loads(play["guesses"] or "[]")
    for i, r in enumerate(res):
        r = dict(r, best=puz[i]["best"], top=puz[i]["top"][:5])
        st["results"].append(r)
    st["total"] = sum(r["points"] for r in res)
    st["stage"] = "done" if len(res) >= 5 else "play"
    if st["stage"] == "done" and club:
        board = club_board(con, d.isoformat(), club)
        st["board"] = board
        me = next((i for i, b in enumerate(board) if b["name"].casefold() == play["name"].casefold()), None)
        st["rank"] = me + 1 if me is not None else None
    return st


def summary(con, d, club):
    """For the TV: today's number and the club's board (no answers)."""
    num, _ = todays(d)
    board = club_board(con, d.isoformat(), club) if club else []
    return {"num": num, "board": [{"name": b["name"], "points": b["total"]} for b in board]}


def register(app, page_meta):
    init_db()

    def load(src):
        d = today()
        club, name = clean_club(src.get("club")), clean_name(src.get("name"))
        with _lock, db() as con:
            play = con.execute("SELECT * FROM bridge_plays WHERE day=? AND club=? AND name_key=?",
                               (d.isoformat(), club, name.casefold())).fetchone() if name else None
        return d, club, name, play

    @app.route("/bridge")
    @app.route("/bridge/<club>")
    def bridge_page(club=""):
        club = clean_club(club)
        if club:
            title = f"Club {club} invites you: Word Bridge"
            desc = (f"Join the {club} family club. Find the one word that links the clues, then compare "
                    "everyone's words. Five rounds a day, free.")
        else:
            title = "Word Bridge: what links castle and tiger?"
            desc = ("Find the one word that connects the clues. Five rounds a day; the strongest link scores "
                    "1,000. Free, on any phone.")
        meta = page_meta(f"/bridge/{club}" if club else "/bridge", title=title, description=desc, image="bridge")
        return render_template("bridge.html", meta=meta, club=club)

    @app.route("/api/bridge")
    def bridge_state():
        d, club, name, play = load(request.args)
        data()                                   # load outside the shared lock
        with _lock, db() as con:
            return jsonify(state(con, d, club, play))

    @app.route("/api/bridge/guess", methods=["POST"])
    def bridge_guess():
        body = request.get_json(silent=True) or {}
        d, club, name, play = load(body)
        if not name:
            return jsonify({"error": "Enter your name first."}), 400
        num, puz = todays(d)                     # loads the word data outside the shared lock
        done = json.loads(play["guesses"]) if play else []
        if len(done) >= 5:
            return jsonify({"error": "You've played all five rounds today."}), 409
        clues = puz[len(done)]["clues"]
        w = resolve(body.get("text"))
        if not w:
            return jsonify({"error": "We don't know that word. Try another (it won't use up your guess)."}), 400
        D = data()
        if any(related(w, c, D["forms"]) for c in clues):
            return jsonify({"error": "That's too close to a clue word. Try another."}), 400
        rank, points = score(w, clues)
        done.append({"guess": w, "typed": " ".join(str(body.get("text")).split())[:30], "rank": rank, "points": points})
        with _lock, db() as con:
            if play:
                con.execute("UPDATE bridge_plays SET guesses=? WHERE id=?", (json.dumps(done), play["id"]))
            else:
                con.execute("INSERT INTO bridge_plays (id, day, club, name_key, name, guesses) VALUES (?,?,?,?,?,?)",
                            (secrets.token_hex(8), d.isoformat(), club, name.casefold(), name, json.dumps(done)))
            cutoff = (d - dt.timedelta(days=KEEP_DAYS)).isoformat()
            con.execute("DELETE FROM bridge_plays WHERE day < ?", (cutoff,))
            play = con.execute("SELECT * FROM bridge_plays WHERE day=? AND club=? AND name_key=?",
                               (d.isoformat(), club, name.casefold())).fetchone()
            return jsonify(state(con, d, club, play))
