// Word Bridge: find the word that links the clues. Five rounds a day, one guess each, shares to WhatsApp.
const $ = id => document.getElementById(id);
const WA_ICON = '<svg viewBox="0 0 32 32" aria-hidden="true"><path fill="currentColor" d="M16 3C9 3 3.3 8.6 3.3 15.6c0 2.4.7 4.7 1.9 6.6L3 29l7-2.1c1.8 1 3.9 1.6 6 1.6 7 0 12.7-5.7 12.7-12.6S23 3 16 3zm0 23.2c-2 0-3.8-.5-5.4-1.5l-.4-.2-4.1 1.2 1.2-4-.3-.4a10.4 10.4 0 0 1-1.6-5.6C5.4 9.8 10.2 5.1 16 5.1s10.6 4.7 10.6 10.5S21.8 26.2 16 26.2zm5.8-7.8c-.3-.2-1.9-.9-2.2-1s-.5-.2-.7.2-.8 1-1 1.2-.4.2-.7.1a8.6 8.6 0 0 1-4.3-3.7c-.3-.6.3-.5 1-1.7.1-.2 0-.4 0-.5l-1-2.4c-.3-.6-.5-.5-.7-.5h-.6c-.2 0-.6.1-.9.4s-1.2 1.1-1.2 2.8 1.2 3.2 1.4 3.5c.2.2 2.4 3.6 5.7 5 2.1.9 2.9 1 4 .8.6-.1 1.9-.8 2.2-1.5s.3-1.3.2-1.5c-.1-.1-.3-.2-.6-.4z"/></svg>';
const PLANKS = 14;

let club = (window.DAILY_CLUB || store.get('fx:club') || '').toUpperCase();
let name = store.get('fx:dailyName') || store.get('fx:name') || '';
let S = null, editing = !name || (!club && !store.get('fx:solo') && !window.DAILY_CLUB), toastTimer;
let showing = false, started = false, busy = false;   // showing = result of the round just played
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
  const d = await api(`/api/bridge?club=${encodeURIComponent(club)}&name=${encodeURIComponent(name)}`);
  if (d) { S = d; render(); }
}

const clubUrl = () => `${BASE}/bridge${club ? '/' + club : ''}`;
const waLink = text => 'https://wa.me/?text=' + encodeURIComponent(text);
const waButton = (text, label) => `<a class="wa big" href="${waLink(text)}" target="_blank" rel="noopener">${WA_ICON}<span>${esc(label)}</span></a>`;
const ordinal = n => n + ({1: 'st', 2: 'nd', 3: 'rd'}[(n % 100 > 10 && n % 100 < 14) ? 0 : n % 10] || 'th');
const square = p => p >= 900 ? '🟩' : p >= 600 ? '🟨' : p >= 300 ? '🟧' : '🟥';
const fmt = n => n.toLocaleString('en-US');

function share(text) {
  if (window.FictionaryApp && window.FictionaryApp.share) { window.FictionaryApp.share(text); return; }
  if (navigator.share) { navigator.share({text}).catch(() => {}); return; }
  navigator.clipboard.writeText(text).then(() => toast('Copied. Paste it into any chat.', true), () => toast('Couldn\'t copy on this device.'));
}
function resultText() {
  const lines = [`*Word Bridge #${S.num}* 🌉`, S.results.map(r => square(r.points)).join(''), `${fmt(S.total)} / 5,000`];
  const perfect = S.results.filter(r => r.points === 1000).length;
  if (perfect) lines[2] += ` · ${perfect} perfect link${perfect > 1 ? 's' : ''}`;
  if (club && S.rank) lines.push(`🏆 ${ordinal(S.rank)} of ${S.board.length} in club ${club}`);
  lines.push(clubUrl());
  return lines.join('\n');
}
const inviteText = () => `Join our word games club *${club}* 📖\nWord Bridge: find the word that links two clues. Plus Synonym Sprint, Finish the Idiom and a daily Fictionary bluffing game.\n${clubUrl()}`;

function bridgeSvg(points, animate) {
  // a rope bridge of planks that fills in from both ends toward the middle
  const on = Math.round((points || 0) / 1000 * PLANKS), W = 320, H = 54, gap = 3, pw = (W - 20 - gap * (PLANKS - 1)) / PLANKS;
  const order = []; for (let k = 0; k < PLANKS / 2; k++) order.push(k, PLANKS - 1 - k);
  const lit = new Set(order.slice(0, on));
  let planks = '';
  for (let k = 0; k < PLANKS; k++) {
    const x = 10 + k * (pw + gap), sag = Math.sin(Math.PI * (k + .5) / PLANKS) * 16;
    const delay = animate ? order.indexOf(k) * 70 : 0;
    planks += `<rect class="plank${lit.has(k) && !animate ? ' on' : ''}" data-d="${delay}" data-on="${lit.has(k) ? 1 : 0}" x="${x.toFixed(1)}" y="${(14 + sag).toFixed(1)}" width="${pw.toFixed(1)}" height="12" rx="2"/>`;
  }
  return `<svg class="bridge" viewBox="0 0 ${W} ${H}" aria-hidden="true"><path class="rope" d="M6 10 Q ${W / 2} 44 ${W - 6} 10"/>${planks}</svg>`;
}
function lightUp() {
  document.querySelectorAll('.plank[data-on="1"]').forEach(p => setTimeout(() => p.classList.add('on'), 200 + +p.dataset.d));
}
function clueRow(round) {
  const cards = round.clues.map(c => `<div class="cluecard">${esc(c)}</div>`);
  return `<div class="clues n${round.clues.length}">${cards.join('<span class="plus">+</span>')}</div>`;
}
function dots(i) {
  return `<span class="dots">${S.rounds.map((_, k) => `<i class="${k < S.results.length ? 'done' : k === i ? 'now' : ''}"></i>`).join('')}</span>`;
}

function render() {
  $('meta').textContent = `Bridge #${S.num}${club ? ' · ' + club : ''}`;
  $('extra').innerHTML = '';
  if (editing) return renderSetup();
  if (S.stage === 'done' && !showing) return renderDone();
  if (showing) return renderResult();
  if (S.stage === 'new' && !started) return renderIntro();
  return renderRound();
}

function renderSetup() {
  $('main').innerHTML = `
    <span class="label">Word Bridge · #${S.num}</span><h2>Find the word in the middle.</h2>
    <p class="sub">Two clues, one word that links them. Five rounds, one guess each, 1,000 points for the strongest link.</p>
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
    if (window.DAILY_CLUB !== club) history.replaceState(null, '', club ? '/bridge/' + club : '/bridge');
    editing = false; load();
  };
}

function renderIntro() {
  $('main').innerHTML = `<span class="label">Word Bridge · #${S.num}</span><h2>How to play</h2>
    <p class="sub">Each round gives you clue words. Type one word that belongs with <b>all</b> of them. There's no single right answer: you score for how close in meaning your word is to every clue at once.</p>
    <div class="rgrid">
      <span class="c">castle + tiger</span><span class="g">dragon</span><span class="p">1,000</span>
      <span class="c">castle + tiger</span><span class="g">monster</span><span class="p">756</span>
      <span class="c">castle + tiger</span><span class="g">lion</span><span class="p">329</span>
      <span class="c">castle + tiger</span><span class="g">cat</span><span class="p">7</span>
    </div>
    <p class="sub" style="font-size:.88rem">Three two-word bridges, one three-word bridge, then the closest word to a single clue. One guess a round; a word that fits one clue but not the other scores almost nothing.</p>
    <button class="btn big" id="go">Start today's bridges</button>`;
  $('go').onclick = () => { started = true; render(); };
  crossLinks(); footer();
}

function renderRound() {
  const i = S.results.length, round = S.rounds[i];
  const ask = round.clues.length === 1 ? 'The word closest in meaning' : round.clues.length === 3 ? 'One word that fits all three' : 'One word that links both';
  $('main').innerHTML = `<div class="roundtag"><span class="label">Round ${i + 1} of 5 · ${esc(round.kind)}</span>${dots(i)}</div>
    ${clueRow(round)}${bridgeSvg(0)}
    <form class="entry" id="entry" autocomplete="off"><input id="ans" maxlength="30" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="go" placeholder="${ask}…"><button class="btn">Link it</button></form>
    <p class="sub" style="font-size:.85rem;text-align:center">One guess. Plurals and -ing forms are fine. Unknown words don't use up your guess.</p>`;
  $('ans').focus();
  $('entry').onsubmit = async e => {
    e.preventDefault();
    const text = $('ans').value.trim();
    if (!text || busy) return;
    busy = true;
    const d = await api('/api/bridge/guess', {club, name, text});
    busy = false;
    if (d) { S = d; showing = true; render(); }
  };
  footer();
}

function renderResult() {
  const i = S.results.length - 1, r = S.results[i], round = S.rounds[i], last = i === 4;
  const verdict = r.points === 1000 ? 'Perfect link!' : r.points >= 900 ? 'Superb!' : r.points >= 600 ? 'Strong link' : r.points >= 300 ? 'Some connection' : 'A stretch';
  const others = r.top.filter(w => w !== r.best && w !== r.guess).slice(0, 4);
  $('main').innerHTML = `<div class="roundtag"><span class="label">Round ${i + 1} of 5 · ${esc(round.kind)}</span>${dots(i + 1)}</div>
    ${clueRow(round)}${bridgeSvg(r.points, true)}
    <div class="linkword">${esc(r.guess)}</div>
    <div class="pts"><b>${fmt(r.points)}</b><span class="sub">${verdict}</span></div>
    <p class="rankline">${r.rank === 1 ? 'The strongest link we know.' : `#${fmt(r.rank)} closest of about 30,000 words`}</p>
    ${r.points < 1000 ? `<div class="mine"><span class="label">Strongest link · 1,000</span><p>${esc(r.best)}</p></div>` : ''}
    ${others.length ? `<span class="label">Other good links</span><div class="links">${others.map(w => `<span class="wchip">${esc(w)}</span>`).join('')}</div>` : ''}
    <button class="btn big" id="next">${last ? 'See my total' : 'Next round'}</button>`;
  lightUp();
  $('next').onclick = () => { showing = false; render(); window.scrollTo(0, 0); };
  footer();
}

function renderDone() {
  $('main').innerHTML = `<span class="label">Word Bridge · #${S.num}</span>
    <div class="pts"><b>${fmt(S.total)}</b><span class="sub">of 5,000${S.rank ? ` · ${ordinal(S.rank)} in club` : ''}</span></div>
    <div class="rgrid">${S.results.map((r, k) => `<span class="c">${esc(S.rounds[k].clues.join(' + '))}</span>
      <span class="g">${square(r.points)} ${esc(r.guess)}${r.guess !== r.best ? ` <span class="c">(best: ${esc(r.best)})</span>` : ''}</span>
      <span class="p">${fmt(r.points)}</span>`).join('')}</div>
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
        <span class="rds">${b.rounds.map(x => `${square(x.points)} ${esc(x.guess)}`).join(' · ')}</span></li>`).join('')}</ol>
      <p class="quiet">See everyone's words once you've played. <button id="refresh">Refresh</button></p></section>
      <section class="card"><span class="label">Bring in the family</span>
        <p class="sub">Post the club link in your WhatsApp group. It works for all the daily games.</p>
        ${waButton(inviteText(), 'Invite to club ' + club)}</section>`;
  } else {
    extra += `<section class="card"><span class="label">Play with your family</span>
      <p class="sub">Join a family club to compare words and scores every day.</p>
      <button class="btn big" id="mkclub">Start or join a club</button></section>`;
  }
  $('extra').innerHTML = extra;
  crossLinks(`<div class="how"><span>New bridges in <b>${untilNext()}</b> (midnight Eastern).</span></div>`);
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
    <a class="crosslink" href="/sprint${c}"><b>Also today: Synonym Sprint →</b><span>One word, 60 seconds. How many synonyms can you find?</span></a>
    <a class="crosslink" href="/daily${c}"><b>Also today: the Daily Word →</b><span>Write a fake definition to fool the family, then spot the real one.</span></a>
    <a class="crosslink" href="/idiom${c}"><b>Also today: Finish the Idiom →</b><span>Five familiar sayings with the ending missing.</span></a>`);
}
function footer() {
  $('foot').innerHTML = `Playing as <b>${esc(name)}</b>${club ? ' in club ' + esc(club) : ' (solo)'} · <button id="change">Change</button>`;
  $('change').onclick = () => { editing = true; render(); window.scrollTo(0, 0); };
}
document.addEventListener('visibilitychange', () => { if (!document.hidden && S && !editing && !showing && S.stage === 'done') load(); });
load();
