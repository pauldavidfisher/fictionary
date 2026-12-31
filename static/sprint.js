// Synonym Sprint: one everyday word, 60 seconds, as many synonyms as you can. Shares to WhatsApp.
const $ = id => document.getElementById(id);
const WA_ICON = '<svg viewBox="0 0 32 32" aria-hidden="true"><path fill="currentColor" d="M16 3C9 3 3.3 8.6 3.3 15.6c0 2.4.7 4.7 1.9 6.6L3 29l7-2.1c1.8 1 3.9 1.6 6 1.6 7 0 12.7-5.7 12.7-12.6S23 3 16 3zm0 23.2c-2 0-3.8-.5-5.4-1.5l-.4-.2-4.1 1.2 1.2-4-.3-.4a10.4 10.4 0 0 1-1.6-5.6C5.4 9.8 10.2 5.1 16 5.1s10.6 4.7 10.6 10.5S21.8 26.2 16 26.2zm5.8-7.8c-.3-.2-1.9-.9-2.2-1s-.5-.2-.7.2-.8 1-1 1.2-.4.2-.7.1a8.6 8.6 0 0 1-4.3-3.7c-.3-.6.3-.5 1-1.7.1-.2 0-.4 0-.5l-1-2.4c-.3-.6-.5-.5-.7-.5h-.6c-.2 0-.6.1-.9.4s-1.2 1.1-1.2 2.8 1.2 3.2 1.4 3.5c.2.2 2.4 3.6 5.7 5 2.1.9 2.9 1 4 .8.6-.1 1.9-.8 2.2-1.5s.3-1.3.2-1.5c-.1-.1-.3-.2-.6-.4z"/></svg>';
const SQUARE = {3: '🟩', 2: '🟨', 1: '🟧', 0: '⬜'};
const TIER = {3: 'Synonym', 2: 'Close', 1: 'Related', 0: ''};

let club = (window.DAILY_CLUB || store.get('fx:club') || '').toUpperCase();
let name = store.get('fx:dailyName') || store.get('fx:name') || '';
let S = null, editing = !name || (!club && !store.get('fx:solo') && !window.DAILY_CLUB), toastTimer;
let deadline = 0, tick = null, queue = Promise.resolve(), flash = null, finishing = false;
if (window.DAILY_CLUB) store.set('fx:club', club);

function toast(msg, ok) {
  $('toast').innerHTML = `<div class="toast${ok ? ' ok' : ''}" role="${ok ? 'status' : 'alert'}">${esc(msg)}</div>`;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => $('toast').innerHTML = '', 4500);
}

async function api(path, body) {
  const r = await fetch(path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  const d = await r.json().catch(() => ({error: 'Something went wrong. Try again.'}));
  if (d.unavailable) { renderUnavailable(d.error); return null; }
  if (d.error) { toast(d.error); return null; }
  return d;
}

async function load() {
  const d = await api(`/api/sprint?club=${encodeURIComponent(club)}&name=${encodeURIComponent(name)}`);
  if (d) { S = d; render(); }
}

const clubUrl = () => `${BASE}/sprint${club ? '/' + club : ''}`;
const waLink = text => 'https://wa.me/?text=' + encodeURIComponent(text);
const waButton = (text, label) => `<a class="wa big" href="${waLink(text)}" target="_blank" rel="noopener">${WA_ICON}<span>${esc(label)}</span></a>`;
const ordinal = n => n + ({1: 'st', 2: 'nd', 3: 'rd'}[(n % 100 > 10 && n % 100 < 14) ? 0 : n % 10] || 'th');

function share(text) {
  if (window.FictionaryApp && window.FictionaryApp.share) { window.FictionaryApp.share(text); return; }
  if (navigator.share) { navigator.share({text}).catch(() => {}); return; }
  navigator.clipboard.writeText(text).then(() => toast('Copied. Paste it into any chat.', true), () => toast('Couldn\'t copy on this device.'));
}

function grid() {
  const sq = S.answers.map(a => SQUARE[a.tier]);
  return sq.length > 16 ? sq.slice(0, 16).join('') + ` +${sq.length - 16}` : (sq.join('') || '⬜');
}

function resultText() {
  const found = S.found.length;
  const lines = [`*Synonym Sprint #${S.num}* ⏱️`, `Word: *${S.word.w}*`, grid(),
    `${found} found · ${S.total} pts${S.unique ? ` (${S.unique} only I got)` : ''}`];
  if (club && S.rank) lines.push(`🏆 ${ordinal(S.rank)} of ${S.board.length} in club ${club}`);
  lines.push(clubUrl());
  return lines.join('\n');
}

const inviteText = () => `Join our word games club *${club}* 📖\nSynonym Sprint: one word, 60 seconds, how many synonyms can you find? Plus Word Bridge, Finish the Idiom and a daily Fictionary bluffing game.\n${clubUrl()}`;

function render() {
  $('meta').textContent = `Sprint #${S.num}${club ? ' · ' + club : ''}`;
  $('extra').innerHTML = '';
  if (editing) return renderSetup();
  if (S.stage === 'new') return renderIntro();
  if (S.stage === 'play') return renderPlay();
  return renderDone();
}

function renderUnavailable(msg) {
  $('main').innerHTML = `<span class="label">Synonym Sprint</span><h2>Coming soon</h2><p class="sub">${esc(msg)}</p>
    <a class="btn big" href="/daily" style="text-align:center;text-decoration:none">Play today's Daily Word instead</a>`;
}

function renderSetup() {
  $('main').innerHTML = `
    <span class="label">Synonym Sprint · #${S.num}</span><h2>One word. 60 seconds.</h2>
    <p class="sub">How many synonyms can you find? The Merriam-Webster thesaurus keeps score.</p>
    <label class="field"><span>Your name</span><input id="nameIn" maxlength="16" autocomplete="nickname" value="${esc(name)}" placeholder="e.g. Paul"></label>
    <label class="field"><span>Family club</span><input id="clubIn" class="club-in" maxlength="16" autocapitalize="characters" value="${esc(club)}" placeholder="FISHER"></label>
    <p class="sub" style="font-size:.88rem">Same club as the Daily Word. Everyone in the club shares a scoreboard, and answers nobody else found earn a bonus. Leave it blank to play on your own.</p>
    <button class="btn big" id="go">Continue</button>`;
  $('go').onclick = () => {
    const n = $('nameIn').value.trim(), c = $('clubIn').value.toUpperCase().replace(/[^A-Z0-9]/g, '');
    if (!n) { toast('Enter your name first.'); return; }
    name = n; club = c;
    store.set('fx:dailyName', name); store.set('fx:club', club);
    if (!club) store.set('fx:solo', '1'); else store.del('fx:solo');
    if (window.DAILY_CLUB !== club) history.replaceState(null, '', club ? '/sprint/' + club : '/sprint');
    editing = false; load();
  };
}

function renderIntro() {
  $('main').innerHTML = `<span class="label">Synonym Sprint · #${S.num}</span><h2>Ready?</h2>
    <p class="sub">You'll see one everyday word. Type as many words that mean the same thing as you can in ${window.SPRINT_SECONDS} seconds. Press Enter after each one.</p>
    <div class="key"><span>🟩</span><span><b>3</b> · a synonym</span><span>🟨</span><span><b>2</b> · close in meaning</span>
      <span>🟧</span><span><b>1</b> · related word</span>${club ? '<span>⭐</span><span><b>+1</b> · nobody else in the club found it</span>' : ''}</div>
    <p class="sub" style="font-size:.88rem">Plurals, endings like -ed or -ing, and small typos still count. You get one try a day.</p>
    <button class="btn big" id="go">Start the clock</button>`;
  $('go').onclick = async () => { const d = await api('/api/sprint/start', {club, name}); if (d) { S = d; flash = null; render(); } };
  crossLink(); footer();
}

function chips(list) {
  return `<div class="chips">${list.slice().reverse().map(a => `<span class="wchip t${a.tier}">${esc(a.tier ? a.match : a.text)}${a.tier ? `<small>+${a.tier}</small>` : ''}</span>`).join('')}</div>`;
}

function renderPlay() {
  deadline = Date.now() + S.timeLeft * 1000;
  $('main').innerHTML = `<div class="clock"><div class="bar" id="bar"><i style="width:100%"></i></div><b id="secs">${Math.ceil(S.timeLeft)}</b></div>
    <div><div class="headword">${esc(S.word.w)}</div><div class="pos">${esc(S.word.pos)}</div></div>
    <p class="hint">as in: ${esc(S.hint)}</p>
    <form class="entry" id="entry" autocomplete="off"><input id="ans" maxlength="40" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="send" placeholder="Type a synonym…"><button class="btn">Add</button></form>
    <div class="flash" id="flash" aria-live="polite"></div>
    <div class="tally"><span class="label">Your words</span><b id="pts">${S.points}</b></div>
    <div id="mine">${chips(S.answers)}</div>`;
  $('ans').focus();
  $('entry').onsubmit = e => {
    e.preventDefault();
    const text = $('ans').value.trim(); $('ans').value = ''; $('ans').focus();
    if (!text || Date.now() > deadline) return;
    queue = queue.then(() => submit(text));
  };
  clearInterval(tick); tick = setInterval(clock, 200); clock();
  footer();
}

async function submit(text) {
  const d = await api('/api/sprint/answer', {club, name, text});
  if (!d) return;
  const a = d.last || {};
  const msg = a.kind === 'late' ? 'Time was up.' : a.kind === 'dup' ? `Already have “${a.text}”`
    : a.kind === 'self' ? 'That\'s the word itself!' : a.kind === 'ant' ? `“${a.text}” is an opposite!`
    : a.tier ? `${SQUARE[a.tier]} ${a.match} · ${TIER[a.tier]} +${a.tier}` : `“${a.text}” isn't in the thesaurus`;
  S = d;
  if (S.stage !== 'play') { finishUp(); return; }
  $('flash').className = 'flash t' + (a.tier || 0); $('flash').textContent = msg;
  $('pts').textContent = S.points; $('mine').innerHTML = chips(S.answers);
}

function clock() {
  const left = Math.max(0, (deadline - Date.now()) / 1000);
  if (!$('secs')) { clearInterval(tick); return; }
  $('secs').textContent = Math.ceil(left);
  const bar = $('bar'); bar.firstElementChild.style.width = (left / window.SPRINT_SECONDS * 100) + '%';
  bar.classList.toggle('low', left <= 10);
  if (left <= 0) { clearInterval(tick); $('ans').disabled = true; $('ans').placeholder = 'Time!'; finishUp(); }
}

async function finishUp() {
  if (finishing) return; finishing = true;
  await queue;                                     // let typed answers land first
  const d = await api('/api/sprint/finish', {club, name});
  finishing = false;
  if (d) { S = d; render(); window.scrollTo(0, 0); }
}

function revealList(words, cls) {
  const got = new Set(S.found);
  return `<div class="chips">${words.map(w => `<span class="wchip ${got.has(w) ? cls + ' got' : 'miss'}">${esc(w)}</span>`).join('')}</div>`;
}

function renderDone() {
  clearInterval(tick);
  $('main').innerHTML = `<span class="label">Synonym Sprint · #${S.num}</span>
    <div><div class="headword">${esc(S.word.w)}</div><div class="pos">${esc(S.word.pos)}</div></div>
    <p class="hint">as in: ${esc(S.hint)}</p>
    <div class="tally"><span><span class="big-score">${S.total}</span> pts</span>
      <span class="sub">${S.found.length} found${S.unique ? ` · ⭐ ${S.unique} only you` : ''}${S.rank ? ` · ${ordinal(S.rank)} in club` : ''}</span></div>
    ${chips(S.answers)}
    ${waButton(resultText(), 'Share result to WhatsApp')}
    <button class="ghost" id="other">Share another way</button>
    <div class="preview" aria-label="Message preview">${esc(resultText())}</div>`;
  $('other').onclick = () => share(resultText());

  const R = S.reveal;
  let extra = `<section class="card"><span class="label">The thesaurus says</span>
    <p class="sub" style="font-size:.88rem">Words you found are outlined.</p>
    <span class="label">Synonyms · 3 pts</span>${revealList(R.syn, 't3')}
    ${R.rel.length ? `<span class="label">Close · 2 pts</span>${revealList(R.rel, 't2')}` : ''}
    ${R.other.length ? `<span class="label">Other meanings · 2 pts</span>${revealList(R.other, 't2')}` : ''}
    ${R.ant.length ? `<span class="label">Opposites</span><div class="chips">${R.ant.map(w => `<span class="wchip miss">${esc(w)}</span>`).join('')}</div>` : ''}
    <small class="sub" style="font-size:.75rem">${esc(S.credit)}</small></section>`;
  if (club) {
    extra += `<section class="card"><span class="label">Club ${esc(club)} · today</span>
      <ol class="board">${S.board.map((r, k) => `<li class="${r.name.toLowerCase() === name.toLowerCase() ? 'me' : ''}">
        <span class="rk">${k + 1}</span><span class="nm">${esc(r.name)}</span><span class="pt">${r.points}</span>
        <span class="why">${r.count} found${r.unique ? ` · ⭐ ${r.unique} only they got` : ''}</span>
        ${r.uniqueWords.length ? `<span class="bl">${r.uniqueWords.map(esc).join(', ')}</span>` : ''}</li>`).join('')}</ol>
      <p class="quiet">Bonuses change as more of the family plays. <button id="refresh">Refresh</button></p></section>
      <section class="card"><span class="label">Bring in the family</span>
        <p class="sub">Post the club link in your WhatsApp group. It works for both daily games.</p>
        ${waButton(inviteText(), 'Invite to club ' + club)}</section>`;
  } else {
    extra += `<section class="card"><span class="label">Play with your family</span>
      <p class="sub">Join a family club to share a scoreboard and earn bonuses for words nobody else found.</p>
      <button class="btn big" id="mkclub">Start or join a club</button></section>`;
  }
  $('extra').innerHTML = extra;
  crossLink(`<div class="how"><span>Next sprint in <b>${untilNext()}</b> (midnight Eastern).</span></div>`);
  if ($('refresh')) $('refresh').onclick = () => load().then(() => toast('Updated.', true));
  if ($('mkclub')) $('mkclub').onclick = () => { editing = true; render(); window.scrollTo(0, 0); };
  footer();
}

function untilNext() {
  const s = S.secondsLeft || 0, h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
  return h ? `${h}h ${m}m` : `${m}m`;
}

function crossLink(before = '') {
  $('extra').insertAdjacentHTML('beforeend', `${before}<a class="crosslink" href="/daily${club ? '/' + club : ''}">
    <b>Also today: the Daily Word →</b><span>Write a fake definition to fool the family, then spot the real one.</span></a>
    <a class="crosslink" href="/bridge${club ? '/' + club : ''}"><b>Also today: Word Bridge →</b><span>Find the one word that links two clues. Five rounds.</span></a>
    <a class="crosslink" href="/idiom${club ? '/' + club : ''}"><b>Also today: Finish the Idiom →</b><span>Five familiar sayings with the ending missing.</span></a>`);
}

function footer() {
  const playing = S && S.stage === 'play';
  $('foot').innerHTML = `Playing as <b>${esc(name)}</b>${club ? ' in club ' + esc(club) : ' (solo)'}${playing ? '' : ' · <button id="change">Change</button>'}`;
  if (!playing) $('change').onclick = () => { editing = true; render(); window.scrollTo(0, 0); };
}

document.addEventListener('visibilitychange', () => { if (!document.hidden && S && !editing && S.stage !== 'play') load(); });
load();
