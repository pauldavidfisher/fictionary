"""Synonym Sprint: one everyday word a day, 60 seconds to type as many synonyms as you can.

Answers are scored by the Merriam-Webster thesaurus (see thesaurus.py): 3 for a synonym of today's
sense, 2 for a close word, 1 for a related word, 0 otherwise. In a family club, every scoring answer
nobody else in the club came up with earns +1. One thesaurus lookup a day.
"""
import datetime as dt
import json
import os
import random
import secrets
import threading
import time

from flask import jsonify, render_template, request

import thesaurus
from daily import (_lock, clean_club, clean_name, day_number, db, seconds_to_next, today, KEEP_DAYS)

SECONDS = 60
GRACE = 6                  # network slack after the clock runs out
MAX_ANSWERS = 40
_here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(_here, "sprint_words.txt")) as f:
    WORDS = [w.strip() for w in f if w.strip()]


def init_db():
    with _lock, db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS sprint_days (day TEXT PRIMARY KEY, word TEXT, pos TEXT, hint TEXT, data TEXT);
        CREATE TABLE IF NOT EXISTS sprint_plays (
            id TEXT PRIMARY KEY, day TEXT, club TEXT, name_key TEXT, name TEXT,
            started REAL, answers TEXT, done INTEGER DEFAULT 0, UNIQUE(day, club, name_key));
        CREATE INDEX IF NOT EXISTS sprint_day_club ON sprint_plays(day, club);
        """)


_fetch_lock = threading.Lock()
_failed_until = 0.0


def _stored(key):
    with _lock, db() as con:
        row = con.execute("SELECT * FROM sprint_days WHERE day=?", (key,)).fetchone()
        return dict(row) if row else None


def get_day(d):
    """Today's word and its thesaurus lists (one lookup a day, retrying a couple of words if thin).
    The lookup runs outside the shared lock, so a slow thesaurus never freezes the other games."""
    global _failed_until
    key = d.isoformat()
    row = _stored(key)
    if row or not thesaurus.enabled() or time.time() < _failed_until:
        return row
    with _fetch_lock:
        row = _stored(key)
        if row:
            return row
        rng = random.Random(f"sprint-{key}")
        chosen = None
        start = time.monotonic()
        for w in rng.sample(WORDS, min(3, len(WORDS))):
            if time.monotonic() - start > 15:
                break
            info = thesaurus.lookup(w)
            k = thesaurus.pick_sense(info)
            if k is not None:
                chosen = (info, k)
                break
        if not chosen:
            _failed_until = time.time() + 300   # try again in 5 minutes
            return None
    info, k = chosen
    sense = info["senses"][k]
    data = {"info": info, "sense": k}
    with _lock:
        with db() as con:
            con.execute("INSERT OR IGNORE INTO sprint_days VALUES (?,?,?,?,?)",
                        (key, info["w"], sense["pos"], sense["d"], json.dumps(data)))
            cutoff = (d - dt.timedelta(days=KEEP_DAYS)).isoformat()
            con.execute("DELETE FROM sprint_days WHERE day < ?", (cutoff,))
            con.execute("DELETE FROM sprint_plays WHERE day < ?", (cutoff,))
            return dict(con.execute("SELECT * FROM sprint_days WHERE day=?", (key,)).fetchone())


def index_for(day):
    data = json.loads(day["data"])
    idx, ants = thesaurus.build_index(data["info"], data["sense"])
    return data, idx, ants


def finished(play):
    return bool(play["done"]) or (play["started"] and time.time() > play["started"] + SECONDS + GRACE)


def club_board(con, key, club):
    """Finished club players: base points + unique bonus (scoring answers no one else in the club had)."""
    rows = [r for r in con.execute("SELECT * FROM sprint_plays WHERE day=? AND club=?", (key, club)) if finished(r)]
    hits = {}
    for r in rows:
        for m in {a["match"] for a in json.loads(r["answers"] or "[]") if a["tier"] > 0}:
            hits[m] = hits.get(m, 0) + 1
    out = []
    for r in rows:
        ans = json.loads(r["answers"] or "[]")
        base = sum(a["tier"] for a in ans)
        uniq = [a["match"] for a in ans if a["tier"] > 0 and hits.get(a["match"]) == 1]
        out.append({"name": r["name"], "base": base, "unique": len(uniq), "uniqueWords": uniq,
                    "points": base + len(uniq), "count": sum(1 for a in ans if a["tier"] > 0),
                    "words": [a["match"] for a in ans if a["tier"] > 0]})
    out.sort(key=lambda x: (-x["points"], x["name"].lower()))
    return out


def state(con, day, club, play):
    d = dt.date.fromisoformat(day["day"])
    st = {"num": day_number(d), "date": day["day"], "club": club, "stage": "new", "seconds": SECONDS,
          "secondsLeft": seconds_to_next(),
          "clubPlayers": len(club_board(con, day["day"], club)) if club else 0}
    if play is None:
        return st
    answers = json.loads(play["answers"] or "[]")
    st.update(word={"w": day["word"], "pos": day["pos"]}, hint=day["hint"], answers=answers,
              points=sum(a["tier"] for a in answers))
    if not finished(play):
        st.update(stage="play", timeLeft=max(0, round(play["started"] + SECONDS - time.time(), 1)))
        return st
    data = json.loads(day["data"])
    sense = data["info"]["senses"][data["sense"]]
    others = [w for i, s in enumerate(data["info"]["senses"]) if i != data["sense"] for w in s["syn"]]
    board = club_board(con, day["day"], club) if club else []
    me = next((b for b in board if b["name"].casefold() == play["name"].casefold()), None)
    st.update(stage="done", credit=thesaurus.CREDIT,
              reveal={"syn": sense["syn"], "rel": sense["rel"], "ant": sense["ant"] + sense["near"],
                      "other": [w for w in dict.fromkeys(others) if w not in sense["syn"]][:12]},
              found=sorted({a["match"] for a in answers if a["tier"] > 0}),
              unique=me["unique"] if me else 0, uniqueWords=me["uniqueWords"] if me else [],
              total=(me["points"] if me else st["points"]), board=board,
              rank=(board.index(me) + 1 if me else None))
    return st


def register(app, page_meta):
    init_db()

    def load(src):
        d = today()
        club, name = clean_club(src.get("club")), clean_name(src.get("name"))
        day = get_day(d)
        with _lock, db() as con:
            play = con.execute("SELECT * FROM sprint_plays WHERE day=? AND club=? AND name_key=?",
                               (d.isoformat(), club, name.casefold())).fetchone() if (name and day) else None
        return day, club, name, play

    def unavailable():
        return jsonify({"error": "Synonym Sprint needs the Merriam-Webster thesaurus, which isn't connected yet.",
                        "unavailable": True}), 503

    @app.route("/sprint")
    @app.route("/sprint/<club>")
    def sprint_page(club=""):
        club = clean_club(club)
        if club:
            title = f"Club {club} invites you: Synonym Sprint"
            desc = (f"Join the {club} family club. One word, 60 seconds: how many synonyms can you find? "
                    "Bonus points for words nobody else in the family thought of.")
        else:
            title = "Synonym Sprint: how many synonyms in 60 seconds?"
            desc = ("How many ways can you say brave? Race the clock; the Merriam-Webster thesaurus scores "
                    "every answer. A new word every day, free.")
        meta = page_meta(f"/sprint/{club}" if club else "/sprint", title=title, description=desc, image="sprint")
        return render_template("sprint.html", meta=meta, club=club, seconds=SECONDS)

    @app.route("/api/sprint")
    def sprint_state():
        day, club, name, play = load(request.args)
        if not day:
            return unavailable()
        with _lock, db() as con:
            return jsonify(state(con, day, club, play))

    @app.route("/api/sprint/start", methods=["POST"])
    def sprint_start():
        data = request.get_json(silent=True) or {}
        day, club, name, play = load(data)
        if not day:
            return unavailable()
        if not name:
            return jsonify({"error": "Enter your name first."}), 400
        with _lock, db() as con:
            if not play:
                con.execute("INSERT INTO sprint_plays (id, day, club, name_key, name, started, answers) VALUES (?,?,?,?,?,?,?)",
                            (secrets.token_hex(8), day["day"], club, name.casefold(), name, time.time(), "[]"))
            play = con.execute("SELECT * FROM sprint_plays WHERE day=? AND club=? AND name_key=?",
                               (day["day"], club, name.casefold())).fetchone()
            return jsonify(state(con, day, club, play))

    @app.route("/api/sprint/answer", methods=["POST"])
    def sprint_answer():
        data = request.get_json(silent=True) or {}
        day, club, name, play = load(data)
        if not day:
            return unavailable()
        if not play:
            return jsonify({"error": "Start the sprint first."}), 400
        with _lock, db() as con:
            play = con.execute("SELECT * FROM sprint_plays WHERE id=?", (play["id"],)).fetchone()
            if finished(play):
                out = state(con, day, club, play)
                out["last"] = {"kind": "late"}
                return jsonify(out)
            answers = json.loads(play["answers"] or "[]")
            _, idx, ants = index_for(day)
            res = thesaurus.score_answer(data.get("text"), day["word"], idx, ants)
            if res is None:
                return jsonify({"error": "Type a word."}), 400
            if res["tier"] > 0 and any(a["match"] == res["match"] for a in answers):
                res["kind"], res["tier"] = "dup", 0
            elif any(thesaurus.norm(a["text"]) == thesaurus.norm(res["text"]) for a in answers):
                res["kind"], res["tier"] = "dup", 0
            if res["kind"] != "dup" and len(answers) < MAX_ANSWERS:
                answers.append(res)
                con.execute("UPDATE sprint_plays SET answers=? WHERE id=?", (json.dumps(answers), play["id"]))
            play = con.execute("SELECT * FROM sprint_plays WHERE id=?", (play["id"],)).fetchone()
            out = state(con, day, club, play)
            out["last"] = res
            return jsonify(out)

    @app.route("/api/sprint/finish", methods=["POST"])
    def sprint_finish():
        data = request.get_json(silent=True) or {}
        day, club, name, play = load(data)
        if not day:
            return unavailable()
        if not play:
            return jsonify({"error": "Start the sprint first."}), 400
        with _lock, db() as con:
            con.execute("UPDATE sprint_plays SET done=1 WHERE id=?", (play["id"],))
            play = con.execute("SELECT * FROM sprint_plays WHERE id=?", (play["id"],)).fetchone()
            return jsonify(state(con, day, club, play))
