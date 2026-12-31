// TV screen: shows a room. Any number of TVs, anywhere, can show the same room.
const $app = document.getElementById('app');
const sock = io({ transports: ['websocket', 'polling'] });
let S = null;
let code = (params.get('r') || store.get('fx:tv') || '').toUpperCase();
let landingErr = '';
// "Today's daily games" screen (no room needed): QR codes plus the family club's scoreboards
let mode = params.get('daily') !== null ? 'daily' : '', T = null, tvClub = (store.get('fx:tvclub') || '').toUpperCase(), askClub = false, pollT = null;

sock.on('connect', () => { if (code && mode !== 'daily') sock.emit('join_tv', { code }); else render(); });
sock.on('joined', d => { code = d.code; store.set('fx:tv', code); history.replaceState(null, '', `/tv?r=${code}`); });
sock.on('state', st => { S = st; if (mode === 'daily') { mode = ''; clearInterval(pollT); } render(); });
sock.on('err', e => {
  if (e.noRoom) { code = ''; S = null; store.del('fx:tv'); history.replaceState(null, '', '/tv'); }
  landingErr = e.msg; render();
});
sock.on('ended', e => sock.listeners('err')[0]({ msg: e.msg, noRoom: true }));
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && code && sock.connected) sock.emit('join_tv', { code });
});
sock.on('disconnect', () => { if (S) { S.offline = true; render(); } });

function topBar() {
  const meta = S.phase === 'lobby' ? `Room <b>${esc(S.code)}</b>` :
    S.phase === 'final' ? `Room <b>${esc(S.code)}</b> · Final` :
    `Room <b>${esc(S.code)}</b> · Round ${S.round} of ${S.rounds}`;
  const tvs = S.screens > 1 ? `<br>${S.screens} TVs connected` : '';
  return `<header class="top"><div class="brand">Fiction<span>ary</span></div><div class="meta">${meta}${tvs}${S.offline ? '<br><span class="err">Reconnecting…</span>' : ''}</div></header>`;
}

function wordBlock(size) {
  const long = S.word.w.length > 22 ? ' longer' : S.word.w.length > 14 ? ' long' : '';
  return `<div class="${size}"><div class="headword${long}">${esc(S.word.w)}</div><div class="pos">${esc(S.word.pos)}</div></div>`;
}

const views = {
  landing() {
    return `<section class="landing">
      <div class="brand">Fiction<span>ary</span></div>
      <p class="status">The bluffing dictionary game. Everyone plays on their phone. Every house can have its own TV.</p>
      <button class="btn" id="host" data-act="host" autofocus>Host a new game</button>
      <button class="ghost" id="dailyBtn" data-act="daily">Today's daily games</button>
      <div class="stack">
        <span class="label">Or show a game that's already running</span>
        <div class="row"><input id="code" maxlength="4" placeholder="CODE" autocomplete="off" aria-label="Room code" value="${esc(code)}">
        <button class="ghost" data-act="show">Show it on this TV</button></div>
      </div>
      ${landingErr ? `<p class="err">${esc(landingErr)}</p>` : ''}
    </section>`;
  },
  lobby() {
    const n = S.players.filter(p => p.connected).length;
    const status = n < S.minPlayers
      ? `Waiting for players. You need at least ${S.minPlayers}.`
      : `${esc(S.vipName)} starts the game from their phone.`;
    return `${topBar()}<div class="cols">
      <section class="panel">
        <span class="label">Join on your phone</span>
        <div class="row" style="gap:2rem;align-items:center">
          <img class="qr" src="/qr/${esc(S.code)}.svg" alt="QR code to join room ${esc(S.code)}">
          <div class="stack" style="gap:.4rem">
            <div class="url">${esc(S.host)}</div>
            <div class="hint">then enter the room code</div>
            <div class="code">${esc(S.code)}</div>
          </div>
        </div>
        <p class="hint">Playing from another house? On that TV, open <b>${esc(S.host)}/tv</b> and enter <b>${esc(S.code)}</b>.</p>
      </section>
      <section class="panel">
        <span class="label">Players · ${S.players.length} of 10</span>
        ${S.players.length ? people(S, 'lobby') : '<p class="hint">Nobody yet.</p>'}
        <p class="status">${status}</p>
        <p class="hint"><b>${S.game === 'meaning' ? 'Guess the Meaning' : 'Fictionary'}</b> · Words: ${S.mode === 'deck' ? 'drawn from the word deck' : `a ${S.game === 'meaning' ? 'judge' : 'dasher'} brings a real word each round`} · ${S.rounds} rounds</p>
      </section>
    </div>`;
  },
  dasher() {
    return `${topBar()}<section class="panel big" style="max-width:48rem">
      <span class="label">Round ${S.round}</span>
      <h1 style="font-size:3.6rem">${esc(S.dasherName)} is picking a word</h1>
      <p class="status">They're finding something obscure in the dictionary. Nobody peek.</p>
    </section>`;
  },
  write() {
    return `${topBar()}<section class="panel big">
      <span class="label">${S.mode === 'dasher' ? `${esc(S.dasherName)} found this ${isIdiom() ? 'idiom' : 'word'}` : `Tonight's ${isIdiom() ? 'idiom' : 'word'} is`}</span>
      ${wordBlock('big')}
      <p class="status">${S.game === 'meaning'
        ? `What does it mean? Write your best guess on your phone. ${esc(S.dasherName)} is judging this round.`
        : `Write a fake ${DEF()} on your phone that's convincing enough to fool everyone.`}</p>
      ${people(S, 'progress')}
    </section>`;
  },
  board() {
    return `${topBar()}<section class="panel mid">
      ${wordBlock('mid')}
      <ol class="defs ${S.defs.length > 4 ? 'two' : ''}">${S.defs.map((t, k) => `<li class="def"><span class="n">${k + 1}</span><span class="t">${esc(t)}</span></li>`).join('')}</ol>
      <p class="status">One of these is real. Read each one aloud with a straight face. ${esc(S.vipName)} opens voting.</p>
    </section>`;
  },
  vote() {
    return `${topBar()}<section class="panel mid">
      ${wordBlock('mid')}
      <ol class="defs ${S.defs.length > 4 ? 'two' : ''}">${S.defs.map((t, k) => `<li class="def"><span class="n">${k + 1}</span><span class="t">${esc(t)}</span></li>`).join('')}</ol>
      <div class="row"><span class="label">Vote on your phone</span>${people(S, 'progress')}</div>
    </section>`;
  },
  reveal() {
    return `${topBar()}<div class="cols reveal">
      <section class="panel mid">${wordBlock('mid')}${revealCards(S)}
        ${S.done ? (S.credit ? `<p class="hint">Definition: ${esc(S.credit)}</p>` : '') : `<p class="hint">${esc(S.vipName)} reveals the next one.</p>`}</section>
      <section class="panel">
        <span class="label">Scores</span>
        ${standings(S, { gains: S.done })}
        ${S.dasherBonus ? `<p class="status">Nobody found the real one. ${esc(S.dasherName)} takes 3.</p>` : ''}
        <p class="hint">${RULES}${S.mode === 'dasher' ? ' The dasher gets 3 if nobody finds the real one.' : ''}</p>
      </section>
    </div>`;
  },
  judge() {
    return `${topBar()}<div class="cols reveal">
      <section class="panel mid">${wordBlock('mid')}${realCard()}${tvGuesses(false)}</section>
      <section class="panel">
        <span class="label">Judging</span>
        <p class="status">${esc(S.judgeName)} is rating each guess on their phone.</p>
        <div class="board">${[3, 2, 1, 0].map(t => `<div class="score"><span class="rk">${t}</span><span class="nm">${TIERS[t]}</span><span></span><span></span></div>`).join('')}</div>
        <p class="hint">Any real sense of the word counts. Guesses stay anonymous until the scores.</p>
      </section>
    </div>`;
  },
  results() {
    return `${topBar()}<div class="cols reveal">
      <section class="panel mid">${wordBlock('mid')}${realCard()}${tvGuesses(true)}</section>
      <section class="panel"><span class="label">Scores</span>${standings(S, { gains: true })}
        <p class="hint">${esc(S.vipName)} starts the next round.</p></section>
    </div>`;
  },
  final() {
    const ranked = S.players.slice().sort((a, b) => b.score - a.score);
    const winners = ranked.filter(p => p.score === ranked[0].score).map(p => esc(p.name));
    return `${topBar()}<div class="cols">
      <section class="panel big">
        <span class="label">${S.game === 'meaning' ? `The sharpest guesser${winners.length > 1 ? 's are' : ' is'}` : `The most convincing liar${winners.length > 1 ? 's are' : ' is'}`}</span>
        <div class="winner">${winners.join(' & ')}</div>
        <p class="status">${esc(S.vipName)} can start another game from their phone.</p>
      </section>
      <section class="panel"><span class="label">Final scores</span>${standings(S)}</section>
    </div>`;
  }
};

function realCard() {
  return `<div class="def real"><span class="n">✓</span><span class="t">${esc(S.real)}<span class="tag"><span class="chip real">Real ${DEF()}</span>${S.credit ? `<span>${esc(S.credit)}</span>` : ''}</span></span></div>`;
}

function tvGuesses(named) {
  return `<ol class="defs ${S.guesses.length > 4 ? 'two' : ''}">${S.guesses.map((g, k) => `<li class="def ${g.tier === null || g.tier === undefined ? '' : 'pop'}"><span class="n">${k + 1}</span><span class="t">${esc(g.text)}<span class="tag">${
    g.tier === null || g.tier === undefined ? '<span>waiting for the judge</span>' : `<span class="chip tier-chip t${g.tier}">${TIERS[g.tier]} · ${g.tier}</span>`}${named && g.by ? `<span class="chip">${esc(g.by)}</span>` : ''}</span></span></li>`).join('')}</ol>`;
}

const GAMES = [
  {key: 'daily', title: 'Daily Word', blurb: 'Write a fake definition to fool the family, then spot the real one.'},
  {key: 'sprint', title: 'Synonym Sprint', blurb: 'One word, 60 seconds. How many synonyms can you find?'},
  {key: 'bridge', title: 'Word Bridge', blurb: 'Find the one word that links two clues. Five rounds.'},
  {key: 'idiom', title: 'Finish the Idiom', blurb: 'Five familiar sayings with the ending missing.'},
];
function dailyView() {
  const c = tvClub, host = BASE.replace(/^https?:\/\//, '');
  const head = `<header class="top"><div class="brand">Fiction<span>ary</span></div>
    <div class="meta">Today's word games${c ? ` · Club <b>${esc(c)}</b>` : ''}</div></header>`;
  if (askClub || (!c && !store.get('fx:tvsolo'))) {
    return `${head}<section class="landing" style="margin-top:2vh">
      <h2 style="font-size:2.4rem">Which family club?</h2>
      <p class="status">Everyone in a club shares a scoreboard. Use the same name your family typed on their phones (like FISHER).</p>
      <div class="row"><input id="clubIn" maxlength="16" placeholder="CLUB" autocomplete="off" aria-label="Club name" value="${esc(c)}" style="max-width:16rem">
      <button class="btn" data-act="setclub">Show our club</button></div>
      <button class="ghost" data-act="noclub">No club, just show the games</button>
      <button class="ghost" data-act="home">Back</button></section>`;
  }
  const g = T || {};
  const cols = GAMES.map(x => {
    const info = g[x.key] || {}, board = (info.board || []).slice(0, 5);
    const path = `/${x.key}${c ? '/' + c : ''}`;
    return `<section class="panel daily-card">
      <div><span class="label">${x.title} · #${info.num || ''}</span>
        ${x.key === 'daily' && info.word ? `<div class="headword" style="font-size:2rem">${esc(info.word.w)}</div><div class="pos" style="font-size:1.1rem">${esc(info.word.pos)}</div>` : `<h2 style="font-size:1.8rem">${x.title}</h2>`}
        <p class="hint" style="margin-top:.4rem">${x.blurb}</p></div>
      <div class="row" style="gap:1rem;align-items:center"><img class="qr" style="width:5.6rem;height:5.6rem" src="/qr/play/${x.key}${c ? '/' + c : ''}.svg" alt="QR code for ${x.title}">
        <div class="hint" style="min-width:0">Scan to play<br><span class="url">${esc(host + path)}</span></div></div>
      ${x.key === 'sprint' && info.ready === false ? '<p class="hint">Needs the thesaurus key to be set up.</p>' : ''}
      ${c ? `<div><span class="label">${board.length ? `${(info.board || []).length} played today` : 'Nobody has played yet'}</span>
        <ol class="tvboard">${board.map((r, k) => `<li><span class="rk">${k + 1}</span><span class="nm">${esc(r.name)}</span><span class="pt">${r.points.toLocaleString('en-US')}</span></li>`).join('')}</ol></div>` : ''}
    </section>`;
  }).join('');
  const s = (g.secondsLeft || 0), h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
  return `${head}<div class="daily-cols">${cols}</div>
    <div class="row" style="justify-content:space-between;align-items:center;margin-top:1rem">
      <span class="hint">New games in ${h ? h + 'h ' : ''}${m}m (midnight Eastern). Scores update every 30 seconds.</span>
      <div class="row" style="gap:.8rem"><button class="ghost" data-act="askclub">${c ? 'Change club' : 'Pick a club'}</button>
      <button class="btn" data-act="home">Play a live party game</button></div></div>`;
}
async function loadToday() {
  try {
    const r = await fetch(`/api/today?club=${encodeURIComponent(tvClub)}`);
    if (r.ok) { T = await r.json(); if (mode === 'daily') render(); }
  } catch (e) {}
}
function openDaily() {
  mode = 'daily'; history.replaceState(null, '', '/tv?daily');
  loadToday(); clearInterval(pollT); pollT = setInterval(loadToday, 30000); render();
}

function render() {
  if (mode === 'daily') {
    $app.innerHTML = dailyView();
    const f = document.getElementById('clubIn') || document.querySelector('[data-act="askclub"]');
    f && f.focus();
    return;
  }
  $app.innerHTML = (S ? views[S.phase] : views.landing)();
  if (!S) { const b = document.getElementById(code ? 'code' : 'host'); b && b.focus(); }
}

$app.addEventListener('click', e => {
  const b = e.target.closest('[data-act]'); if (!b) return;
  if (b.dataset.act === 'host') { landingErr = ''; sock.emit('create', { kind: 'tv', base: BASE }); }
  if (b.dataset.act === 'daily') openDaily();
  if (b.dataset.act === 'askclub') { askClub = true; render(); }
  if (b.dataset.act === 'setclub') {
    const v = document.getElementById('clubIn').value.toUpperCase().replace(/[^A-Z0-9]/g, '');
    if (!v) return;
    tvClub = v; store.set('fx:tvclub', v); store.del('fx:tvsolo'); askClub = false; T = null; loadToday(); render();
  }
  if (b.dataset.act === 'noclub') { tvClub = ''; store.del('fx:tvclub'); store.set('fx:tvsolo', '1'); askClub = false; T = null; loadToday(); render(); }
  if (b.dataset.act === 'home') { mode = ''; askClub = false; clearInterval(pollT); history.replaceState(null, '', '/tv'); render(); }
  if (b.dataset.act === 'show') {
    code = document.getElementById('code').value.trim().toUpperCase();
    landingErr = code.length === 4 ? '' : 'Enter the 4-letter room code.';
    if (!landingErr) sock.emit('join_tv', { code }); else render();
  }
  wake();
});
$app.addEventListener('keydown', e => {
  if (e.target.id === 'code' && e.key === 'Enter') document.querySelector('[data-act="show"]').click();
  if (e.target.id === 'clubIn' && e.key === 'Enter') { e.preventDefault(); document.querySelector('[data-act="setclub"]').click(); }
});

// TV remotes send arrow keys: move focus between controls
document.addEventListener('keydown', e => {
  const dir = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
  if (!dir) return;
  if (e.target.tagName === 'INPUT' && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) return;
  const f = [...document.querySelectorAll('button:not([disabled]), input')].filter(el => el.offsetParent);
  if (!f.length) return;
  let i = f.indexOf(document.activeElement);
  f[i < 0 ? 0 : (i + dir + f.length) % f.length].focus();
  e.preventDefault();
});

// Keep the TV awake during a game where the browser allows it
let lock = null;
async function wake() { try { if (!lock && navigator.wakeLock) { lock = await navigator.wakeLock.request('screen'); lock.addEventListener('release', () => lock = null); } } catch (e) {} }
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') wake(); });
wake();
if (mode === 'daily') openDaily(); else render();
