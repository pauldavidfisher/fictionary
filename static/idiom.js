// Finish the Idiom: five familiar sayings a day with the ending missing. Shares to WhatsApp.
const $ = id => document.getElementById(id);
const WA_ICON = '<svg viewBox="0 0 32 32" aria-hidden="true"><path fill="currentColor" d="M16 3C9 3 3.3 8.6 3.3 15.6c0 2.4.7 4.7 1.9 6.6L3 29l7-2.1c1.8 1 3.9 1.6 6 1.6 7 0 12.7-5.7 12.7-12.6S23 3 16 3zm0 23.2c-2 0-3.8-.5-5.4-1.5l-.4-.2-4.1 1.2 1.2-4-.3-.4a10.4 10.4 0 0 1-1.6-5.6C5.4 9.8 10.2 5.1 16 5.1s10.6 4.7 10.6 10.5S21.8 26.2 16 26.2zm5.8-7.8c-.3-.2-1.9-.9-2.2-1s-.5-.2-.7.2-.8 1-1 1.2-.4.2-.7.1a8.6 8.6 0 0 1-4.3-3.7c-.3-.6.3-.5 1-1.7.1-.2 0-.4 0-.5l-1-2.4c-.3-.6-.5-.5-.7-.5h-.6c-.2 0-.6.1-.9.4s-1.2 1.1-1.2 2.8 1.2 3.2 1.4 3.5c.2.2 2.4 3.6 5.7 5 2.1.9 2.9 1 4 .8.6-.1 1.9-.8 2.2-1.5s.3-1.3.2-1.5c-.1-.1-.3-.2-.6-.4z"/></svg>';

let club = (window.DAILY_CLUB || store.get('fx:club') || '').toUpperCase();
let name = store.get('fx:dailyName') || store.get('fx:name') || '';
let S = null, editing = !name || (!club && !store.get('fx:solo') && !window.DAILY_CLUB), toastTimer;
let showing = false, started = false, busy = false;
if (window.DAILY_CLUB) store.set('fx:club', club);

function toast(msg, ok) {
  $('toast').innerHTML = `<div class="toast${ok ? ' ok' : ''}" role="${ok ? 'status' : 'alert'}">${esc(msg)}</div>`;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => $('toast').innerHTML = '', 4500);
}
async function api(path, body) {
  const r = await fetch(path, body ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {});
  const d = await r.json().catch(() => ({error: 'Something went wrong. Try again.'}));
  if (d.error) { toast(d.error); return null; }
  return d;
}
async function load() {
  const d = await api(`/api/idiom?club=${encodeURIComponent(club)}&name=${encodeURIComponent(name)}`);
  if (d) { S = d; render(); }
}

const clubUrl = () => `${BASE}/idiom${club ? '/' + club : ''}`;
const waLink = text => 'https://wa.me/?text=' + encodeURIComponent(text);
const waButton = (text, label) => `<a class="wa big" href="${waLink(text)}" target="_blank" rel="noopener">${WA_ICON}<span>${esc(label)}</span></a>`;
const ordinal = n => n + ({1: 'st', 2: 'nd', 3: 'rd'}[(n % 100 > 10 && n % 100 < 14) ? 0 : n % 10] || 'th');
const square = p => p >= 900 ? '🟩' : p >= 600 ? '🟨' : p >= 300 ? '🟧' : '🟥';
const fmt = n => n.toLocaleString('en-US');
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s;

function share(text) {
  if (window.FictionaryApp && window.FictionaryApp.share) { window.FictionaryApp.share(text); return; }
  if (navigator.share) { navigator.share({text}).catch(() => {}); return; }
  navigator.clipboard.writeText(text).then(() => toast('Copied. Paste it into any chat.', true), () => toast('Couldn\'t copy on this device.'));
}
function resultText() {
  const done = S.rounds.filter(r => 'points' in r);
  const lines = [`*Finish the Idiom #${S.num}* 💬`, done.map(r => square(r.points)).join(''), `${fmt(S.total)} / 5,000`];
  if (club && S.rank) lines.push(`🏆 ${ordinal(S.rank)} of ${S.board.length} in club ${club}`);
  lines.push(clubUrl());
  return lines.join('\n');
}
const inviteText = () => `Join our word games club *${club}* 📖\nFinish the Idiom: "Don't count your chickens…" Five sayings a day. Plus Word Bridge, Synonym Sprint and a daily Fictionary bluffing game.\n${clubUrl()}`;

function saying(r, filled) {
  // the idiom with its gap: blank while playing, filled in (gold = what you typed, green = the real words) after
  const gap = filled ? `<span class="fill${filled.miss ? ' miss' : ''}">${esc(filled.text)}</span>` : `<span class="gap"></span>`.repeat(1);
  return `<div class="saying">${esc(cap(r.prefix))} ${gap}${r.suffix ? ' ' + esc(r.suffix) : ''}</div>`;
}
function dots(i) {
  return `<span class="dots">${S.rounds.map((_, k) => `<i class="${k < S.current ? 'done' : k === i ? 'now' : ''}"></i>`).join('')}</span>`;
}

function render() {
  $('meta').textContent = `Idiom #${S.num}${club ? ' · ' + club : ''}`;
  $('extra').innerHTML = '';
  if (editing) return renderSetup();
  if (S.stage === 'done' && !showing) return renderDone();
  if (showing) return renderResult();
  if (S.stage === 'new' && !started) return renderIntro();
  return renderRound();
}

function renderSetup() {
  $('main').innerHTML = `
    <span class="label">Finish the Idiom · #${S.num}</span><h2>Don't count your chickens…</h2>
    <p class="sub">Five familiar sayings a day, each with the ending missing. Type the missing words.</p>
    <label class="field"><span>Your name</span><input id="nameIn" maxlength="16" autocomplete="nickname" value="${esc(name)}" placeholder="e.g. Paul"></label>
    <label class="field"><span>Family club</span><input id="clubIn" class="club-in" maxlength="16" autocapitalize="characters" value="${esc(club)}" placeholder="FISHER"></label>
    <p class="sub" style="font-size:.88rem">Same club as the other daily games. Leave it blank to play on your own.</p>
    <button class="btn big" id="go">Continue</button>`;
  $('go').onclick = () => {
    const n = $('nameIn').value.trim(), c = $('clubIn').value.toUpperCase().replace(/[^A-Z0-9]/g, '');
    if (!n) { toast('Enter your name first.'); return; }
    name = n; club = c;
    store.set('fx:dailyName', name); store.set('fx:club', club);
    if (!club) store.set('fx:solo', '1'); else store.del('fx:solo');
    if (window.DAILY_CLUB !== club) history.replaceState(null, '', club ? '/idiom/' + club : '/idiom');
    editing = false; load();
  };
}

function renderIntro() {
  $('main').innerHTML = `<span class="label">Finish the Idiom · #${S.num}</span><h2>How to play</h2>
    <div class="saying" style="font-size:1.4rem">Break the <span class="fill">ice</span></div>
    <div class="rgrid">
      <span class="c">The exact words</span><span class="g">ice</span><span class="p">1,000</span>
      <span class="c">A spelling slip</span><span class="g">icce</span><span class="p">900</span>
      <span class="c">Another real idiom</span><span class="g">bank</span><span class="p">700</span>
      <span class="c">Close in meaning</span><span class="g">snow</span><span class="p">~500</span>
    </div>
    <p class="sub" style="font-size:.88rem">One try per idiom. Stuck? Show the meaning as a hint; that idiom then scores 70%.</p>
    <button class="btn big" id="go">Start today's idioms</button>`;
  $('go').onclick = () => { started = true; render(); };
  crossLinks(); footer();
}

function renderRound() {
  const i = S.current, r = S.rounds[i], n = r.blanks;
  $('main').innerHTML = `<div class="roundtag"><span class="label">Idiom ${i + 1} of 5</span>${dots(i)}</div>
    ${saying(r)}
    ${r.meaning ? `<div class="hintbox">Means: ${esc(r.meaning)}</div>` : ''}
    <form class="entry" id="entry" autocomplete="off"><input id="ans" maxlength="40" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="go" placeholder="${n > 1 ? `The missing ${n} words…` : 'The missing word…'}"><button class="btn">Finish it</button></form>
    ${r.meaning ? '' : '<button class="ghost" id="hint">Show the meaning (scores 70%)</button>'}`;
  $('ans').focus();
  if ($('hint')) $('hint').onclick = async () => { const d = await api('/api/idiom/hint', {club, name}); if (d) { S = d; render(); } };
  $('entry').onsubmit = async e => {
    e.preventDefault();
    const text = $('ans').value.trim();
    if (!text || busy) return;
    busy = true;
    const d = await api('/api/idiom/guess', {club, name, text});
    busy = false;
    if (d) { S = d; showing = true; render(); }
  };
  footer();
}

function renderResult() {
  const i = S.current - 1, r = S.rounds[i], last = S.current >= 5;
  const verdict = {exact: 'Spot on!', close: 'Close enough: a spelling slip', alt: 'That\'s a real idiom too!',
    meaning: r.points >= 300 ? 'Close in meaning' : 'Not quite'}[r.kind];
  const region = r.region === 'US' ? '<span class="tag">AMERICAN</span>' : '';
  $('main').innerHTML = `<div class="roundtag"><span class="label">Idiom ${i + 1} of 5</span>${dots(i + 1)}</div>
    ${saying(r, {text: r.typed})}
    <div class="pts"><b>${fmt(r.points)}</b><span class="sub">${verdict}${r.hint ? ' · hint used' : ''}</span></div>
    ${r.kind === 'alt' ? `<div class="mine"><span class="label">You made: ${esc(r.alt)}</span><p>${esc(cap(r.altMeaning))}.</p></div>` : ''}
    <div class="realbox"><span class="label">The idiom${region}</span><p><b>${esc(cap(r.text))}</b></p>
      <p style="font-size:1rem">${esc(r.meaning)}.</p>${r.example ? `<small>“${esc(r.example)}”</small>` : ''}</div>
    <button class="btn big" id="next">${last ? 'See my total' : 'Next idiom'}</button>`;
  $('next').onclick = () => { showing = false; render(); window.scrollTo(0, 0); };
  footer();
}

function renderDone() {
  $('main').innerHTML = `<span class="label">Finish the Idiom · #${S.num}</span>
    <div class="pts"><b>${fmt(S.total)}</b><span class="sub">of 5,000${S.rank ? ` · ${ordinal(S.rank)} in club` : ''}</span></div>
    <div class="rgrid">${S.rounds.map(r => `<span class="c">${esc(cap(r.text))}</span>
      <span class="g">${square(r.points)} ${r.kind === 'exact' ? '' : esc(r.typed)}</span><span class="p">${fmt(r.points)}</span>`).join('')}</div>
    ${waButton(resultText(), 'Share result to WhatsApp')}
    <button class="ghost" id="other">Share another way</button>
    <div class="preview" aria-label="Message preview">${esc(resultText())}</div>
    <small class="sub" style="font-size:.72rem">${esc(S.credit)}</small>`;
  $('other').onclick = () => share(resultText());
  let extra = '';
  if (club) {
    extra += `<section class="card"><span class="label">Club ${esc(club)} · today</span>
      <ol class="board">${S.board.map((b, k) => `<li class="${b.name.toLowerCase() === name.toLowerCase() ? 'me' : ''}">
        <span class="rk">${k + 1}</span><span class="nm">${esc(b.name)}</span><span class="pt">${fmt(b.total)}</span>
        <span class="rds">${b.rounds.map(x => `${square(x.points)} ${esc(x.typed)}`).join(' · ')}</span></li>`).join('')}</ol>
      <p class="quiet">See everyone's endings once you've played. <button id="refresh">Refresh</button></p></section>
      <section class="card"><span class="label">Bring in the family</span>
        <p class="sub">Post the club link in your WhatsApp group. It works for all the daily games.</p>
        ${waButton(inviteText(), 'Invite to club ' + club)}</section>`;
  } else {
    extra += `<section class="card"><span class="label">Play with your family</span>
      <p class="sub">Join a family club to compare endings and scores every day.</p>
      <button class="btn big" id="mkclub">Start or join a club</button></section>`;
  }
  $('extra').innerHTML = extra;
  crossLinks(`<div class="how"><span>New idioms in <b>${untilNext()}</b> (midnight Eastern).</span></div>`);
  if ($('refresh')) $('refresh').onclick = () => load().then(() => toast('Updated.', true));
  if ($('mkclub')) $('mkclub').onclick = () => { editing = true; render(); window.scrollTo(0, 0); };
  footer();
}

function untilNext() {
  const s = S.secondsLeft || 0, h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
  return h ? `${h}h ${m}m` : `${m}m`;
}
function crossLinks(before = '') {
  const c = club ? '/' + club : '';
  $('extra').insertAdjacentHTML('beforeend', `${before}
    <a class="crosslink" href="/bridge${c}"><b>Also today: Word Bridge →</b><span>Find the one word that links two clues.</span></a>
    <a class="crosslink" href="/sprint${c}"><b>Also today: Synonym Sprint →</b><span>One word, 60 seconds. How many synonyms?</span></a>
    <a class="crosslink" href="/daily${c}"><b>Also today: the Daily Word →</b><span>Fool the family with a fake definition.</span></a>`);
}
function footer() {
  $('foot').innerHTML = `Playing as <b>${esc(name)}</b>${club ? ' in club ' + esc(club) : ' (solo)'} · <button id="change">Change</button>`;
  $('change').onclick = () => { editing = true; render(); window.scrollTo(0, 0); };
}
document.addEventListener('visibilitychange', () => { if (!document.hidden && S && !editing && !showing && S.stage === 'done') load(); });
load();
