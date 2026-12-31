// Fictionary Daily: one strange word a day, played whenever you like, shared to WhatsApp.
const $ = id => document.getElementById(id);
const WA_ICON = '<svg viewBox="0 0 32 32" aria-hidden="true"><path fill="currentColor" d="M16 3C9 3 3.3 8.6 3.3 15.6c0 2.4.7 4.7 1.9 6.6L3 29l7-2.1c1.8 1 3.9 1.6 6 1.6 7 0 12.7-5.7 12.7-12.6S23 3 16 3zm0 23.2c-2 0-3.8-.5-5.4-1.5l-.4-.2-4.1 1.2 1.2-4-.3-.4a10.4 10.4 0 0 1-1.6-5.6C5.4 9.8 10.2 5.1 16 5.1s10.6 4.7 10.6 10.5S21.8 26.2 16 26.2zm5.8-7.8c-.3-.2-1.9-.9-2.2-1s-.5-.2-.7.2-.8 1-1 1.2-.4.2-.7.1a8.6 8.6 0 0 1-4.3-3.7c-.3-.6.3-.5 1-1.7.1-.2 0-.4 0-.5l-1-2.4c-.3-.6-.5-.5-.7-.5h-.6c-.2 0-.6.1-.9.4s-1.2 1.1-1.2 2.8 1.2 3.2 1.4 3.5c.2.2 2.4 3.6 5.7 5 2.1.9 2.9 1 4 .8.6-.1 1.9-.8 2.2-1.5s.3-1.3.2-1.5c-.1-.1-.3-.2-.6-.4z"/></svg>';

let club = (window.DAILY_CLUB || store.get('fx:club') || '').toUpperCase();
let name = store.get('fx:dailyName') || store.get('fx:name') || '';
let S = null, choice = null, editing = !name || (!club && !store.get('fx:solo') && !window.DAILY_CLUB), toastTimer;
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
  const d = await api(`/api/daily?club=${encodeURIComponent(club)}&name=${encodeURIComponent(name)}`);
  if (d) { S = d; render(); }
}

const clubUrl = () => `${BASE}/daily${club ? '/' + club : ''}`;
const waLink = text => 'https://wa.me/?text=' + encodeURIComponent(text);

function waButton(text, label) {
  return `<a class="wa big" href="${waLink(text)}" target="_blank" rel="noopener">${WA_ICON}<span>${esc(label)}</span></a>`;
}

function share(text) {
  if (window.FictionaryApp && window.FictionaryApp.share) { window.FictionaryApp.share(text); return; }
  if (navigator.share) { navigator.share({text}).catch(() => {}); return; }
  navigator.clipboard.writeText(text).then(() => toast('Copied. Paste it into any chat.', true), () => toast('Couldn\'t copy on this device.'));
}

function resultText() {
  const lines = [`*Fictionary Daily #${S.num}* 📖`, `Word: *${S.word.w}*`];
  if (S.found) lines.push('✅ Spotted the real meaning');
  else if (S.pickedWho && S.pickedWho !== 'house') lines.push(`🙈 Fell for ${S.pickedWho}'s bluff`);
  else lines.push('🙈 Fell for a decoy');
  if (club) {
    lines.push(`🎭 My bluff fooled ${S.myFooled}${S.myFooled === 1 ? ' person' : ' people'} so far`);
    lines.push(`🏆 Club ${club}: ${S.board.length} played today`);
  }
  lines.push(clubUrl());
  return lines.join('\n');
}

function inviteText() {
  return `Join our Fictionary family club *${club}* 📖\nThree quick daily word games: Daily Word (fool the family with a fake definition), Synonym Sprint, Word Bridge and Finish the Idiom.\n${clubUrl()}`;
}

const wordBlock = () => `<div><div class="headword">${esc(S.word.w)}</div><div class="pos">${esc(S.word.pos)}</div></div>`;

function untilNext() {
  const s = S.secondsLeft || 0, h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
  return h ? `${h}h ${m}m` : `${m}m`;
}

function render() {
  $('meta').textContent = `Daily #${S.num}${club ? ' · ' + club : ''}`;
  $('extra').innerHTML = '';
  if (editing) return renderSetup();
  if (S.stage === 'new') return renderBluff();
  if (S.stage === 'bluff') return renderBluff();     // started on another device but no options yet
  if (S.stage === 'vote') return renderVote();
  return renderDone();
}

function renderSetup() {
  $('main').innerHTML = `
    <span class="label">Today's word · #${S.num}</span>${wordBlock()}
    <p class="sub">One strange word a day. Write a fake definition to fool your family, then try to spot the real one.</p>
    <label class="field"><span>Your name</span><input id="nameIn" maxlength="16" autocomplete="nickname" value="${esc(name)}" placeholder="e.g. Paul"></label>
    <label class="field"><span>Family club</span><input id="clubIn" class="club-in" maxlength="16" autocapitalize="characters" value="${esc(club)}" placeholder="FISHER"></label>
    <p class="sub" style="font-size:.88rem">Everyone in the same club sees each other's bluffs and shares a scoreboard. Make one up (like your family name) and share it in your WhatsApp group. Leave it blank to play on your own.</p>
    <button class="btn big" id="go">Play today's word</button>`;
  $('go').onclick = () => {
    const n = $('nameIn').value.trim(), c = $('clubIn').value.toUpperCase().replace(/[^A-Z0-9]/g, '');
    if (!n) { toast('Enter your name first.'); return; }
    name = n; club = c;
    store.set('fx:dailyName', name); store.set('fx:club', club);
    if (!club) store.set('fx:solo', '1'); else store.del('fx:solo');
    if (window.DAILY_CLUB !== club) history.replaceState(null, '', club ? '/daily/' + club : '/daily');
    editing = false; load();
  };
}

function renderBluff() {
  if (!club) {
    $('main').innerHTML = `<span class="label">Today's word · #${S.num}</span>${wordBlock()}
      <p class="sub">Five definitions, one real. Can you spot it?</p>
      <button class="btn big" id="go">Show me the definitions</button>`;
    $('go').onclick = async () => { const d = await api('/api/daily/bluff', {club, name, bluff: ''}); if (d) { S = d; render(); } };
  } else {
    $('main').innerHTML = `<span class="label">Today's word · #${S.num}</span>${wordBlock()}
      <label class="field"><span>Your fake definition</span>
        <textarea id="bluff" maxlength="160" placeholder="Make it sound like a real dictionary…">${esc(store.get('fx:draft:' + S.date) || '')}</textarea></label>
      <p class="sub" style="font-size:.88rem">Later players in club ${esc(club)} will see your bluff next to the real definition. You get a point for everyone it fools.</p>
      <button class="btn big" id="go">Lock in my bluff</button>`;
    $('bluff').oninput = e => store.set('fx:draft:' + S.date, e.target.value);
    $('go').onclick = async () => {
      const text = $('bluff').value.trim();
      if (text.length < 4) { toast('Write a fake definition first.'); return; }
      const d = await api('/api/daily/bluff', {club, name, bluff: text});
      if (d) { store.del('fx:draft:' + S.date); S = d; render(); }
    };
  }
  footer();
}

function renderVote() {
  $('main').innerHTML = `<span class="label">Which one is real?</span>${wordBlock()}
    <div class="stack" style="gap:10px">${S.options.map((o, k) => `<button class="opt" data-t="${o.token}" aria-pressed="${choice === o.token}">
      <span class="n">${k + 1}</span><span>${esc(o.text)}</span></button>`).join('')}</div>
    <button class="btn big" id="go" ${choice ? '' : 'disabled'}>Lock it in</button>`;
  document.querySelectorAll('.opt').forEach(b => b.onclick = () => { choice = b.dataset.t; renderVote(); });
  $('go').onclick = async () => {
    const d = await api('/api/daily/vote', {club, name, token: choice});
    if (d) { S = d; choice = null; render(); window.scrollTo(0, 0); }
  };
  footer();
}

function renderDone() {
  const verdict = S.found ? `<div class="verdict win">You found it! +2</div>`
    : `<div class="verdict">Fooled${S.pickedWho && S.pickedWho !== 'house' ? ' by ' + esc(S.pickedWho) : ''}!</div>
       <div class="mine"><span class="label">You picked</span><p>${esc(S.picked)}</p>
       <small class="sub">${S.pickedWho === 'house' ? 'A real definition of a different word.' : `${esc(S.pickedWho)}'s bluff.`}</small></div>`;
  const mine = club && S.myBluff ? `<div class="mine"><span class="label">Your bluff · fooled ${S.myFooled}${S.myFooled ? ' (+' + S.myFooled + ')' : ''}</span><p>${esc(S.myBluff)}</p></div>` : '';
  $('main').innerHTML = `<span class="label">Daily #${S.num}</span>${wordBlock()}${verdict}
    <div class="realbox"><span class="label">The real definition</span><p>${esc(S.real)}</p>${S.credit ? `<small>${esc(S.credit)}</small>` : ''}</div>
    ${mine}
    ${waButton(resultText(), 'Share result to WhatsApp')}
    <button class="ghost" id="other">Share another way</button>
    <div class="preview" aria-label="Message preview">${esc(resultText())}</div>`;
  $('other').onclick = () => share(resultText());

  let extra = '';
  if (club) {
    extra += `<section class="card"><span class="label">Club ${esc(club)} · today</span>
      <ol class="board">${S.board.map((r, k) => `<li class="${r.name.toLowerCase() === name.toLowerCase() ? 'me' : ''}">
        <span class="rk">${k + 1}</span><span class="nm">${esc(r.name)}</span><span class="pt">${r.points}</span>
        <span class="why">${r.found ? '✅ found it' : '🙈 fooled'} · 🎭 fooled ${r.fooled}</span>
        ${r.bluff ? `<span class="bl">“${esc(r.bluff)}”</span>` : ''}</li>`).join('')}</ol>
      <p class="quiet">Points go up as more of the family plays. <button id="refresh">Refresh</button></p></section>
      <section class="card"><span class="label">Bring in the family</span>
        <p class="sub">Post the club link in your WhatsApp group once. Anyone who opens it can play.</p>
        ${waButton(inviteText(), 'Invite to club ' + club)}</section>`;
  } else {
    extra += `<section class="card"><span class="label">Play with your family</span>
      <p class="sub">Start a family club and your bluffs go up against each other. Everyone gets a shared scoreboard.</p>
      <button class="btn big" id="mkclub">Start or join a club</button></section>`;
  }
  extra += `<div class="how"><span>Next word in <b>${untilNext()}</b> (midnight Eastern).</span>
    <span>Want to play live together? <a href="/" style="color:#fff">Start a party game</a> on a TV and phones.</span></div>
    <a class="crosslink" href="/sprint${club ? '/' + club : ''}"><b>Also today: Synonym Sprint →</b>
    <span>One word, 60 seconds. How many synonyms can you find?</span></a>
    <a class="crosslink" href="/bridge${club ? '/' + club : ''}"><b>Also today: Word Bridge →</b>
    <span>Find the one word that links two clues. Five rounds.</span></a>
    <a class="crosslink" href="/idiom${club ? '/' + club : ''}"><b>Also today: Finish the Idiom →</b>
    <span>Five familiar sayings with the ending missing.</span></a>`;
  $('extra').innerHTML = extra;
  if ($('refresh')) $('refresh').onclick = () => load().then(() => toast('Updated.', true));
  if ($('mkclub')) $('mkclub').onclick = () => { editing = true; render(); window.scrollTo(0, 0); };
  footer();
}

function footer() {
  $('foot').innerHTML = `Playing as <b>${esc(name)}</b>${club ? ' in club ' + esc(club) : ' (solo)'} · <button id="change">Change</button>`;
  $('change').onclick = () => { editing = true; render(); window.scrollTo(0, 0); };
}

document.addEventListener('visibilitychange', () => { if (!document.hidden && S && !editing) load(); });
load();
