"""Finish the Idiom: five familiar idioms a day with a word or two missing. Type the ending.

Scoring (up to 1000 a round):
    1000  the exact words (case, punctuation, a/the and my/your/his... don't matter)
     900  a small spelling slip
     700  a *different real idiom* ("bite the dust" for "bite the bullet"), shown with its meaning
  0-600  otherwise, by how close in meaning your words are to the missing ones (word vectors)
A hint (the idiom's meaning) can be shown before guessing; that round then scores 70%.
"""
import datetime as dt
import difflib
import json
import os
import re
import secrets
import threading

import numpy as np
from flask import jsonify, render_template, request

import wordbridge
from daily import _lock, clean_club, clean_name, day_number, db, seconds_to_next, today, KEEP_DAYS

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "idiom_data")
ROUNDS = 5
HINT_FACTOR = 0.7
CREDIT = "Idioms and meanings from Wiktionary (CC BY-SA 4.0)"
_data, _data_lock = {}, threading.Lock()
PRONOUNS = {"my": "your", "his": "your", "her": "your", "their": "your", "our": "your", "thy": "your",
            "one's": "your", "someone's": "your", "myself": "yourself", "himself": "yourself",
            "herself": "yourself", "themselves": "yourself", "oneself": "yourself"}
ARTICLES = {"a", "an", "the"}


def data():
    with _data_lock:
        if not _data:
            _data["puzzles"] = json.load(open(os.path.join(HERE, "puzzles.json")))
            _data["all"] = json.load(open(os.path.join(HERE, "all_idioms.json")))
        return _data


def words(text):
    t = (text or "").lower().replace("’", "'").replace("‘", "'")
    t = re.sub(r"[^a-z' ]", " ", t)
    return [PRONOUNS.get(w, w) for w in t.split()]


def key(text, drop_articles=True):
    w = words(text)
    return " ".join(x for x in w if not (drop_articles and x in ARTICLES))


def todays(d):
    P = data()["puzzles"]
    n = day_number(d)
    start = ((n - 1) * ROUNDS) % len(P)
    day = [P[(start + i) % len(P)] for i in range(ROUNDS)]
    day.sort(key=lambda p: (len(p["hidden"].split()), len(p["text"])))      # easier first
    return n, day


def meaning_points(answer, hidden):
    """0-600 by how close in meaning the typed words are to the missing ones."""
    D = wordbridge.data()
    H = [wordbridge.resolve(w) for w in words(hidden) if w not in ARTICLES and len(w) > 2]
    A = [wordbridge.resolve(w) for w in words(answer) if w not in ARTICLES and len(w) > 2]
    H, A = [h for h in H if h], [a for a in A if a]
    if not H or not A:
        return 0
    V = D["vecs"]
    hv = np.stack([V[D["idx"][h]].astype(np.float32) for h in H])
    av = np.stack([V[D["idx"][a]].astype(np.float32) for a in A])
    sim = float(np.mean(np.max(hv @ av.T, axis=1)))
    return int(round(600 * max(0.0, min(1.0, (sim - 0.15) / 0.55))))


def score(p, typed):
    """{"points","kind","alt"?} for what the player typed as the missing words."""
    ans = key(typed)
    pre = key(p["prefix"])
    if pre and ans.startswith(pre + " "):          # they typed the whole idiom
        ans = ans[len(pre) + 1:]
    suf = key(p["suffix"])
    if suf and ans.endswith(" " + suf):
        ans = ans[: -len(suf) - 1]
    target = key(p["hidden"])
    if not ans:
        return None
    if ans == target:
        return {"points": 1000, "kind": "exact"}
    if difflib.SequenceMatcher(None, ans, target).ratio() >= 0.84:
        return {"points": 900, "kind": "close"}
    full = key(f'{p["prefix"]} {typed} {p["suffix"]}', drop_articles=False)
    full_na = key(full)
    target_full = key(p["text"])
    for k, gloss in data()["all"].items():
        if k != target_full and key(k) == full_na:
            return {"points": 700, "kind": "alt", "alt": k, "altMeaning": gloss}
    return {"points": meaning_points(typed, p["hidden"]), "kind": "meaning"}


def init_db():
    with _lock, db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS idiom_plays (
            id TEXT PRIMARY KEY, day TEXT, club TEXT, name_key TEXT, name TEXT, rounds TEXT,
            UNIQUE(day, club, name_key));
        CREATE INDEX IF NOT EXISTS idiom_day_club ON idiom_plays(day, club);
        """)


def club_board(con, key_, club):
    out = []
    for r in con.execute("SELECT * FROM idiom_plays WHERE day=? AND club=?", (key_, club)):
        rs = [x for x in json.loads(r["rounds"] or "[]") if "points" in x]
        if len(rs) < ROUNDS:
            continue
        out.append({"name": r["name"], "total": sum(x["points"] for x in rs),
                    "rounds": [{"typed": x["typed"], "points": x["points"]} for x in rs]})
    out.sort(key=lambda x: (-x["total"], x["name"].lower()))
    return out


def summary(con, d, club):
    n, _ = todays(d)
    board = club_board(con, d.isoformat(), club) if club else []
    return {"num": n, "board": [{"name": b["name"], "points": b["total"]} for b in board]}


def public_round(p, i, rec):
    """What the player may see of round i: the blanked idiom, plus everything once it's played."""
    out = {"prefix": p["prefix"], "suffix": p["suffix"], "blanks": len(p["hidden"].split())}
    if rec and rec.get("hint"):
        out["meaning"] = p["meaning"]
    if rec and "points" in rec:
        out.update(rec, answer=p["hidden"], text=p["text"], meaning=p["meaning"], example=p.get("example"),
                   region=p.get("region"))
    return out


def state(con, d, club, play):
    n, day = todays(d)
    recs = json.loads(play["rounds"]) if play else []
    rounds = [public_round(p, i, recs[i] if i < len(recs) else None) for i, p in enumerate(day)]
    done = sum(1 for r in recs if "points" in r)
    st = {"num": n, "club": club, "secondsLeft": seconds_to_next(), "credit": CREDIT, "rounds": rounds,
          "current": done, "stage": "new" if not play else ("done" if done >= ROUNDS else "play"),
          "total": sum(r.get("points", 0) for r in recs)}
    if st["stage"] == "done" and club:
        st["board"] = club_board(con, d.isoformat(), club)
        me = next((i for i, b in enumerate(st["board"]) if b["name"].casefold() == play["name"].casefold()), None)
        st["rank"] = me + 1 if me is not None else None
    return st


def register(app, page_meta):
    init_db()

    def load(src):
        d = today()
        club, name = clean_club(src.get("club")), clean_name(src.get("name"))
        with _lock, db() as con:
            play = con.execute("SELECT * FROM idiom_plays WHERE day=? AND club=? AND name_key=?",
                               (d.isoformat(), club, name.casefold())).fetchone() if name else None
        return d, club, name, play

    def save(d, club, name, play, recs):
        with _lock, db() as con:
            if play:
                con.execute("UPDATE idiom_plays SET rounds=? WHERE id=?", (json.dumps(recs), play["id"]))
            else:
                con.execute("INSERT INTO idiom_plays (id, day, club, name_key, name, rounds) VALUES (?,?,?,?,?,?)",
                            (secrets.token_hex(8), d.isoformat(), club, name.casefold(), name, json.dumps(recs)))
            con.execute("DELETE FROM idiom_plays WHERE day < ?", ((d - dt.timedelta(days=KEEP_DAYS)).isoformat(),))
            play = con.execute("SELECT * FROM idiom_plays WHERE day=? AND club=? AND name_key=?",
                               (d.isoformat(), club, name.casefold())).fetchone()
            return jsonify(state(con, d, club, play))

    @app.route("/idiom")
    @app.route("/idiom/<club>")
    def idiom_page(club=""):
        club = clean_club(club)
        if club:
            title = f"Club {club} invites you: Finish the Idiom"
            desc = (f"Join the {club} family club. Five familiar sayings a day with the endings missing. "
                    "See who in the family knows them word for word.")
        else:
            title = "Finish the Idiom: don't count your chickens before they…"
            desc = ("Five familiar sayings a day with the endings missing. Word-perfect scores 1,000; a different "
                    "real idiom still scores 700. Free, on any phone.")
        meta = page_meta(f"/idiom/{club}" if club else "/idiom", title=title, description=desc, image="idiom")
        return render_template("idiom.html", meta=meta, club=club)

    @app.route("/api/idiom")
    def idiom_state():
        d, club, name, play = load(request.args)
        data()
        with _lock, db() as con:
            return jsonify(state(con, d, club, play))

    @app.route("/api/idiom/hint", methods=["POST"])
    def idiom_hint():
        body = request.get_json(silent=True) or {}
        d, club, name, play = load(body)
        if not name:
            return jsonify({"error": "Enter your name first."}), 400
        recs = json.loads(play["rounds"]) if play else []
        if len(recs) and "points" not in recs[-1]:
            recs[-1]["hint"] = True
        elif sum(1 for r in recs if "points" in r) < ROUNDS:
            recs.append({"hint": True})
        return save(d, club, name, play, recs)

    @app.route("/api/idiom/guess", methods=["POST"])
    def idiom_guess():
        body = request.get_json(silent=True) or {}
        d, club, name, play = load(body)
        if not name:
            return jsonify({"error": "Enter your name first."}), 400
        recs = json.loads(play["rounds"]) if play else []
        done = sum(1 for r in recs if "points" in r)
        if done >= ROUNDS:
            return jsonify({"error": "You've finished today's idioms."}), 409
        _, day = todays(d)
        res = score(day[done], body.get("text"))
        if res is None:
            return jsonify({"error": "Type the missing words."}), 400
        hint = bool(recs and "points" not in recs[-1] and recs[-1].get("hint"))
        if hint:
            res["points"] = int(round(res["points"] * HINT_FACTOR))
        rec = dict(res, typed=" ".join(str(body.get("text")).split())[:40], hint=hint)
        if recs and "points" not in recs[-1]:
            recs[-1] = rec
        else:
            recs.append(rec)
        return save(d, club, name, play, recs)
