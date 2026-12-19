/* FahameyAI — interface web (JavaScript sans dépendance). Tout texte dynamique passe par textContent (pas d'innerHTML). */
(() => {
  'use strict';
  const $ = (s, r = document) => r.querySelector(s);
  /* append / replaceChildren tolèrent tableaux, null et false (comme h()) */
  for (const m of ['append', 'replaceChildren']) {
    const orig = Element.prototype[m];
    Element.prototype[m] = function (...a) { return orig.apply(this, a.flat(Infinity).filter((x) => x != null && x !== false)); };
  }
  const store = {
    get(k, d = null) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* stockage indisponible */ } },
  };
  const state = {
    lang: store.get('fh_lang', (navigator.language || 'fr').startsWith('en') ? 'en' : 'fr'),
    theme: store.get('fh_theme', null), student: store.get('fh_student', null), pin: store.get('fh_pin', ''),
    taxonomy: null, config: {}, draft: store.get('fh_draft', ''),
  };
  const t = (k) => (window.I18N[state.lang] && window.I18N[state.lang][k]) || window.I18N.fr[k] || k;

  function initWelcome() {
    const welcome = $('#welcome');
    const enter = $('#welcome-enter');
    if (!welcome || !enter) return;
    let closing = false;
    const close = () => {
      if (closing) return;
      closing = true;
      welcome.classList.add('is-leaving');
      welcome.setAttribute('aria-hidden', 'true');
      document.body.classList.remove('welcome-open');
      document.dispatchEvent(new CustomEvent('welcome:entered'));
      setTimeout(() => welcome.remove(), 600);
      $('#app').focus({ preventScroll: true });
    };
    document.body.classList.add('welcome-open');
    enter.addEventListener('click', close);
    enter.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') close();
    });
  }

  /* ---------- DOM helper : h('div', {class:'x', onclick}, enfants...) */
  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === false || v == null) continue;
      if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
      else if (k === 'class') el.className = v;
      else if (k === 'style') el.style.cssText = v;
      else el.setAttribute(k, v === true ? '' : v);
    }
    const add = (c) => {
      if (c == null || c === false) return;
      if (Array.isArray(c)) c.forEach(add);
      else el.append(c.nodeType ? c : document.createTextNode(String(c)));
    };
    kids.forEach(add);
    return el;
  }
  const svg = (d, size = 22) => { const n = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); n.setAttribute('viewBox', '0 0 24 24'); n.setAttribute('width', size); n.setAttribute('height', size); n.setAttribute('fill', 'none'); n.setAttribute('stroke', 'currentColor'); n.setAttribute('stroke-width', '2'); n.setAttribute('stroke-linecap', 'round'); n.setAttribute('stroke-linejoin', 'round'); const p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', d); n.append(p); return n; };
  const ICONS = { tutor: 'M4 5h16v11H8l-4 4V5z', notions: 'M4 5a2 2 0 0 1 2-2h13v17H6a2 2 0 0 0-2 2V5zM9 7h6', exercises: 'M9 11l3 3 8-8M20 12v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h9', profile: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0', teacher: 'M4 20V10M10 20V4M16 20v-7M22 20H2', eval: 'M3 3v18h18M7 15l4-4 3 3 5-6' };
  const ROUTES = [['#/', 'tutor', 'nav.tutor'], ['#/notions', 'notions', 'nav.notions'], ['#/exercices', 'exercises', 'nav.exercises'], ['#/profil', 'profile', 'nav.profile'], ['#/enseignant', 'teacher', 'nav.teacher'], ['#/evaluation', 'eval', 'nav.eval']];

  async function api(path, opts = {}) {
    const isForm = opts.body instanceof FormData;
    const headers = { ...(isForm ? {} : { 'Content-Type': 'application/json' }), ...(opts.headers || {}) };
    if (isForm) delete headers['Content-Type'];
    if (state.pin) headers['X-Teacher-Pin'] = state.pin;
    let res;
    try { res = await fetch('/api' + path, { ...opts, headers, body: opts.body && !(opts.body instanceof FormData) ? JSON.stringify(opts.body) : opts.body }); }
    catch { toast(t('toast.net')); throw new Error('network'); }
    if (!res.ok) { let d = ''; try { d = (await res.json()).detail; } catch { /* */ } const e = new Error(d || res.statusText); e.status = res.status; throw e; }
    return res.json();
  }
  let toastTimer;
  function toast(msg) { const el = $('#toast'); el.textContent = msg; el.classList.remove('hidden'); clearTimeout(toastTimer); toastTimer = setTimeout(() => el.classList.add('hidden'), 3200); }
  const spinner = (txt) => h('span', null, h('span', { class: 'spinner', 'aria-hidden': 'true' }), ' ', txt || '');
  const pct = (x) => Math.round(x * 100) + ' %';
  const tx = (o) => (o && (o[state.lang] || o.fr)) || '';

  /* ---------- coloration syntaxique minimale (nœuds DOM, jamais de HTML brut) */
  const TOK = /(#.*$)|("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')|\b(def|if|elif|else|for|while|in|return|import|from|global|nonlocal|and|or|not|is|None|True|False|break|continue|pass|class|lambda|try|except|print|range|len|input|int|float|str)\b|\b(\d+(?:\.\d+)?)\b/g;
  function highlight(line) {
    const out = []; let last = 0; TOK.lastIndex = 0; let m;
    while ((m = TOK.exec(line))) {
      if (m.index > last) out.push(line.slice(last, m.index));
      out.push(h('span', { class: m[1] ? 'c' : m[2] ? 's' : m[3] ? 'k' : 'nm' }, m[0])); last = m.index + m[0].length;
    }
    out.push(line.slice(last)); return out;
  }
  const arrow = () => { const n = svg('M4 4c0 14 10 20 30 20M26 16l8 8-8 8', 40); n.setAttribute('stroke-width', '2.4'); return n; };
  const codeBlock = (code) => h('pre', null, code);

  /* ---------- thème, langue, navigation */
  function applyTheme() { if (state.theme) document.documentElement.dataset.theme = state.theme; else delete document.documentElement.dataset.theme; }
  function renderChrome() {
    document.documentElement.lang = state.lang;
    $('#lang-fr').setAttribute('aria-pressed', state.lang === 'fr'); $('#lang-en').setAttribute('aria-pressed', state.lang === 'en');
    const cur = location.hash || '#/';
    for (const [id, cls] of [['#nav', ''], ['#bnav', '']]) {
      const box = $(id); box.replaceChildren();
      ROUTES.forEach(([href, ic, key]) => box.append(h('a', { href, 'aria-current': cur === href ? 'page' : null }, id === '#bnav' ? svg(ICONS[ic]) : null, t(key))));
    }
    const u = $('#user'); u.textContent = state.student ? '👤 ' + state.student.name : t('user.login');
  }
  function askLogin() {
    const d = $('#login'); $('#login-title').textContent = t('login.title'); $('#login-sub').textContent = t('login.sub');
    $('#login-name').placeholder = t('login.ph'); $('#login-ok').textContent = t('login.ok'); $('#login-skip').textContent = t('login.skip');
    d.showModal(); $('#login-name').focus();
  }
  $('#login-form').addEventListener('submit', async (e) => {
    const name = $('#login-name').value.trim(); const who = e.submitter && e.submitter.value;
    if (who === 'ok' && name) { try { state.student = await api('/students', { method: 'POST', body: { name } }); store.set('fh_student', state.student); } catch { /* */ } }
    renderChrome(); route();
  });
  $('#user').addEventListener('click', () => { if (state.student && !confirm(state.lang === 'fr' ? 'Changer de compte ?' : 'Switch account?')) return; askLogin(); });
  $('#lang-fr').addEventListener('click', () => setLang('fr')); $('#lang-en').addEventListener('click', () => setLang('en'));
  $('#theme').addEventListener('click', () => { const dark = matchMedia('(prefers-color-scheme: dark)').matches; const cur = state.theme || (dark ? 'dark' : 'light'); state.theme = cur === 'dark' ? 'light' : 'dark'; store.set('fh_theme', state.theme); applyTheme(); });
  async function setLang(l) { state.lang = l; store.set('fh_lang', l); state.taxonomy = null; renderChrome(); await route(); }

  async function taxonomy() { if (!state.taxonomy) state.taxonomy = await api('/taxonomy?lang=' + state.lang); return state.taxonomy; }
  const pageHead = (title, sub) => h('div', { class: 'page-h' }, h('h1', null, title), sub ? h('p', null, sub) : null);

  /* ================================================================ PAGE : TUTEUR */
  const SAMPLES = [
    ['ex.1', 'a = [10, 12, 14]\nb = a\nb.append(20)\nprint(a)'],
    ['ex.2', 'compteur = 0\n\ndef incrementer():\n    compteur += 1\n\nincrementer()\nprint(compteur)'],
    ['ex.3', 'prix = [5, 8, 12]\nfor i in range(len(prix) + 1):\n    print(prix[i])'],
    ['ex.4', 'age = input("Age ? ")\nprint("Dans un an :", age + 1)'],
    ['ex.5', 'L = [1, 2, 2, 3]\nfor x in L:\n    if x == 2:\n        L.remove(x)\nprint(L)'],
  ];

  function makeEditor(initial, rows) {
    const ta = h('textarea', { class: 'code-in', spellcheck: 'false', autocapitalize: 'off', autocomplete: 'off', 'aria-label': t('tab.code'), rows: rows || 11, placeholder: t('ed.placeholder') });
    ta.value = initial || '';
    const gut = h('div', { class: 'gutter', 'aria-hidden': 'true' });
    const upd = () => { const n = Math.max(ta.value.split('\n').length, 11); gut.textContent = Array.from({ length: n }, (_, i) => i + 1).join('\n'); };
    ta.addEventListener('input', upd); ta.addEventListener('scroll', () => { gut.scrollTop = ta.scrollTop; });
    ta.addEventListener('keydown', (e) => {
      if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); document.execCommand('insertText', false, '    '); }
    });
    upd();
    return { ta, gut, el: h('div', { class: 'editor' }, gut, ta), set(v) { ta.value = v; upd(); }, upd };
  }

  async function pageTutor(root) {
    root.append(pageHead(t('hero.title'), t('hero.sub')));
    const ed = makeEditor(state.draft);
    const comment = h('input', { class: 'input', placeholder: t('ed.comment.ph'), 'aria-label': t('ed.comment'), style: 'flex:1;min-width:220px' });
    const stdin = h('textarea', { class: 'input', rows: 3, 'aria-label': t('adv.stdin'), style: 'font-family:var(--f-code)' });
    const expected = h('textarea', { class: 'input', rows: 3, 'aria-label': t('adv.expected'), style: 'font-family:var(--f-code)' });
    const result = h('div', { id: 'result', 'aria-live': 'polite' });
    const go = h('button', { class: 'btn' }, t('ed.analyse'));
    const runBtn = h('button', { class: 'btn ghost' }, t('ed.run'));
    const panelCode = h('div', null, ed.el,
      h('div', { class: 'copie-foot' }, comment, runBtn, go),
      h('details', { class: 'adv' }, h('summary', null, t('adv.title')),
        h('div', { class: 'grid' }, h('div', { class: 'field' }, h('label', null, t('adv.stdin')), stdin), h('div', { class: 'field' }, h('label', null, t('adv.expected')), expected))));
    // --- onglet photo
    const photoOut = h('div'); const file = h('input', { type: 'file', accept: 'image/*', class: 'sr', id: 'photo-file' });
    const panelPhoto = h('div', { class: 'hidden', style: 'padding:18px' }, h('p', null, t('photo.help')),
      h('label', { class: 'btn ghost', for: 'photo-file', style: 'cursor:pointer' }, t('photo.pick')), file, photoOut);
    file.addEventListener('change', async () => {
      if (!file.files[0]) return; photoOut.replaceChildren(spinner(t('photo.reading')));
      const fd = new FormData(); fd.append('file', file.files[0]);
      try {
        const r = await api('/ocr', { method: 'POST', body: fd });
        photoOut.replaceChildren();
        if (!r.text) { photoOut.append(h('div', { class: 'note' }, t('photo.none'))); return; }
        if (r.warning === 'tesseract_printed_only') photoOut.append(h('div', { class: 'note', style: 'margin:12px 0' }, t('photo.warn')));
        photoOut.append(h('p', { style: 'margin-top:12px;font-weight:700' }, t('photo.confirm')));
        const e2 = makeEditor(r.text, 8); const use = h('button', { class: 'btn', style: 'margin-top:12px', onclick: () => { ed.set(e2.ta.value); setTab('code'); analyse(); } }, t('ed.analyse'));
        photoOut.append(h('div', { class: 'copie', style: 'margin-top:8px' }, e2.el), use);
      } catch (e) { photoOut.replaceChildren(h('div', { class: 'note' }, e.message)); }
    });
    // --- onglet message d'erreur
    const errIn = h('textarea', { class: 'input', rows: 6, placeholder: t('err.ph'), style: 'font-family:var(--f-code)', 'aria-label': t('tab.error') });
    const errOut = h('div', { style: 'margin-top:12px' });
    const panelErr = h('div', { class: 'hidden', style: 'padding:18px' }, h('p', null, t('err.help')), errIn,
      h('button', { class: 'btn', style: 'margin-top:12px', onclick: async () => {
        if (!errIn.value.trim()) return; const r = await api('/translate-error', { method: 'POST', body: { text: errIn.value, lang: state.lang } });
        errOut.replaceChildren(h('div', { class: 'note info' }, h('b', null, r.raw), h('p', { style: 'margin:8px 0 0' }, r.explanation), r.tip ? h('p', { style: 'margin:6px 0 0' }, '💡 ' + r.tip) : null));
      } }, t('err.btn')), errOut);
    const tabs = {}; const panels = { code: panelCode, photo: panelPhoto, error: panelErr };
    const tabBar = h('div', { class: 'tabs', role: 'tablist' });
    for (const k of ['code', 'photo', 'error']) { tabs[k] = h('button', { class: 'tab', role: 'tab', 'aria-selected': k === 'code', onclick: () => setTab(k) }, t('tab.' + k)); tabBar.append(tabs[k]); }
    function setTab(k) { for (const x in tabs) { tabs[x].setAttribute('aria-selected', x === k); panels[x].classList.toggle('hidden', x !== k); } }
    const copie = h('div', { class: 'copie' }, h('div', { class: 'copie-bar' }, tabBar), panelCode, panelPhoto, panelErr);

    const side = h('aside', { class: 'card' }, h('h3', null, t('ex.title')),
      h('div', { class: 'examples' }, SAMPLES.map(([k, code]) => h('button', { class: 'ex-btn', onclick: () => { ed.set(code); setTab('code'); result.replaceChildren(); ed.ta.focus(); } }, t(k), h('small', null, code.split('\n')[0] + (code.includes('\n') ? ' …' : ''))))),
      h('p', { class: 'tiny', style: 'margin-top:14px' }, '✔ ' + t('ex.note')));
    root.append(h('div', { class: 'grid cols-2' }, copie, side), result);

    ed.ta.addEventListener('input', () => { state.draft = ed.ta.value; store.set('fh_draft', state.draft); });
    let busy = false;
    async function analyse() {
      if (busy || !ed.ta.value.trim()) return; busy = true; go.disabled = true; go.replaceChildren(spinner(t('ed.analysing')));
      try {
        const r = await api('/diagnose', { method: 'POST', body: { code: ed.ta.value, comment: comment.value, lang: state.lang, stdin: stdin.value || null, expected_output: expected.value || null, student_id: state.student ? state.student.id : null } });
        renderResult(result, r, ed.ta.value, (code) => { ed.set(code); window.scrollTo({ top: 0, behavior: 'smooth' }); });
        result.scrollIntoView({ behavior: 'smooth', block: 'start' });
      } catch (e) { result.replaceChildren(h('div', { class: 'note' }, e.message)); }
      finally { busy = false; go.disabled = false; go.textContent = t('ed.analyse'); }
    }
    go.addEventListener('click', analyse);
    runBtn.addEventListener('click', async () => {
      const r = await api('/run', { method: 'POST', body: { code: ed.ta.value, stdin: stdin.value || null } });
      result.replaceChildren(h('div', { class: 'card res' }, h('h3', null, t('run.title')), runOutput(r)));
    });
    ed.ta.addEventListener('keydown', (e) => { if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') analyse(); });
  }

  function runOutput(r) {
    const nodes = [];
    if (r.timed_out) nodes.push(h('div', { class: 'badge bad' }, '⏱ ' + t('res.timeout')));
    nodes.push(h('div', { class: 'out' }, r.stdout || '∅'));
    if (r.error_type) nodes.push(h('div', { class: 'out err', style: 'margin-top:8px' }, r.traceback || (r.error_type + ': ' + r.error_message)));
    else if (r.warnings && r.warnings.length) nodes.push(h('div', { class: 'out err', style: 'margin-top:8px' }, r.warnings.join('\n')));
    return h('div', null, nodes);
  }

  function renderResult(root, r, code, onUseFix) {
    root.replaceChildren();
    const box = h('div', { class: 'res' }); root.append(box);
    const stampKind = r.verdict === 'ok' ? 'ok' : r.verdict === 'suspect' ? 'warn' : 'bad';
    const stampText = r.verdict === 'ok' ? t('res.ok.title') : r.verdict === 'suspect' ? t('res.suspect') : t('res.found');
    // --- verdict
    const head = h('div', { class: 'card' }, h('div', { class: 'verdict-row' }, h('span', { class: 'stamp ' + stampKind }, stampText),
      r.verdict === 'ok' ? h('p', { style: 'margin:0' }, t('res.ok.text')) : h('div', null, h('div', { class: 'tiny' }, t('res.cause') + ' · ' + t('res.conf') + ' ' + pct(r.confidence)), h('div', { class: 'cause-title' }, r.cause.name))));
    if (r.verdict !== 'ok') {
      head.append(h('div', { class: 'bars', style: 'margin-top:18px' }, r.ranking.map((x, i) => h('div', { class: 'bar' + (i === 0 ? ' top' : '') }, h('span', null, x.name), h('div', { class: 'track' }, h('div', { class: 'fill', style: `width:${Math.round(x.p * 100)}%` })), h('b', null, pct(x.p))))));
    } else { head.append(h('div', { style: 'margin-top:14px' }, runOutput(r.run))); }
    box.append(head);
    if (r.verdict === 'ok') return;

    // --- la copie annotée
    const lines = code.replace(/\r\n/g, '\n').replace(/\n+$/, '').split('\n'); const review = h('div', { class: 'review' });
    lines.forEach((ln, i) => {
      const culprit = r.line === i + 1;
      review.append(h('div', { class: 'ln' + (culprit ? ' culprit' : '') }, h('span', { class: 'n' }, i + 1), h('span', { class: 't' }, highlight(ln) , ln === '' ? ' ' : '')));
      if (culprit) review.append(h('div', { class: 'annot' },
        arrow(),
        h('span', { class: 'strike' }, r.cause.belief), h('span', null, '→ ' + r.cause.truth)));
    });
    box.append(h('div', null, h('h3', { style: 'margin:0 0 10px;font-size:20px' }, t('res.annotated') + (r.line ? ` — ${t('res.line')} ${r.line}` : '')), h('div', { class: 'copie' }, review)));

    // --- message d'erreur traduit
    if (r.error) box.append(h('div', { class: 'card' }, h('h3', null, t('res.err')), h('div', { class: 'note info' }, h('b', { style: 'font-family:var(--f-code);font-size:14px' }, r.error.raw), h('p', { style: 'margin:8px 0 0' }, r.error.explanation), r.error.tip ? h('p', { style: 'margin:6px 0 0' }, '💡 ' + r.error.tip) : null)));

    // --- pourquoi
    const why = h('div', { class: 'card' }, h('h3', null, t('res.why')));
    if (r.evidence_text && r.evidence_text.length) why.append(h('div', { class: 'note info', style: 'margin-bottom:14px' }, h('b', null, t('res.evidence') + ' : '), r.evidence_text[0].replace(/`/g, '')));
    why.append(h('p', null, h('b', null, t('res.truth') + ' : '), r.cause.truth), h('p', null, h('b', null, t('res.fix') + ' : '), r.cause.fix),
      h('div', { class: 'pair' }, h('div', { class: 'pane bad-pane' }, h('h4', null, t('res.bad')), codeBlock(r.cause.bad)), h('div', { class: 'pane good-pane' }, h('h4', null, t('res.good')), codeBlock(r.cause.good))));
    if (r.llm_note) why.append(h('div', { class: 'note info', style: 'margin-top:14px' }, h('b', null, '✨ ' + t('res.ai') + ' : '), r.llm_note));
    if (r.sources && r.sources.length) why.append(h('h4', { style: 'margin:18px 0 4px;font-size:16px' }, t('res.course')), r.sources.map((s) => h('div', { class: 'src' }, h('b', null, s.source + ' › ' + s.section), h('p', { style: 'margin:4px 0 0' }, s.text))));
    why.append(h('div', { style: 'display:flex;gap:10px;flex-wrap:wrap;margin-top:16px' }, h('a', { class: 'btn ghost small', href: '#/notions', onclick: () => store.set('fh_notion', r.cause.id) }, t('res.level')),
      r.next_exercise ? h('a', { class: 'btn small', href: '#/exercices', onclick: () => store.set('fh_ex', r.next_exercise.id) }, t('res.practice') + ' : ' + r.next_exercise.title) : null));
    box.append(why);

    // --- correction
    const fixCard = h('div', { class: 'card' }, h('h3', null, t('res.fixcard')));
    if (!r.fix) fixCard.append(h('div', { class: 'note' }, t('res.nofix')), h('p', { style: 'margin-top:10px' }, r.cause.fix));
    else {
      const v = r.fix.verification; const ok = v.status === 'verified';
      fixCard.append(h('span', { class: 'badge ' + (ok ? 'ok' : 'bad') }, (ok ? '✔ ' : '✖ ') + (ok ? t('res.verified') : t('res.unverified'))));
      if (!ok) fixCard.append(h('div', { class: 'note', style: 'margin-top:10px' }, t('res.failedfix')));
      const dot = (val, label) => h('li', null, h('span', { class: 'dot ' + (val === true ? '' : val === false ? 'no' : 'na') }, val === true ? '✓' : val === false ? '✕' : '–'), label);
      fixCard.append(h('ul', { class: 'checks' }, dot(v.checks.executes, t('res.chk.exec')), dot(v.checks.syntax_valid, t('res.chk.syntax')), dot(v.checks.diagnosis_cleared, t('res.chk.clear')), v.checks.expected_match === null ? null : dot(v.checks.expected_match, t('res.chk.expected'))));
      fixCard.append(h('div', { class: 'diff' }, r.fix.diff.map((d) => h('div', { class: d.t === 'same' ? '' : d.t }, h('span', { class: 'no' }, d.new || d.old || ''), d.text || ' '))));
      if (r.fix.notes && r.fix.notes.length) fixCard.append(h('p', { class: 'muted', style: 'margin-top:10px' }, r.fix.notes.join(' ')));
      fixCard.append(h('h4', { style: 'margin:16px 0 6px;font-size:16px' }, t('res.output')), runOutput(v.run));
      const copy = h('button', { class: 'btn ghost small', style: 'margin-top:14px', onclick: async () => { try { await navigator.clipboard.writeText(r.fix.code); copy.textContent = '✓ ' + t('res.copied'); } catch { onUseFix(r.fix.code); } } }, t('res.copy'));
      fixCard.append(h('div', { style: 'display:flex;gap:8px' }, copy, h('button', { class: 'btn ghost small', style: 'margin-top:14px', onclick: () => onUseFix(r.fix.code) }, '↑ ' + t('tab.code'))));
    }
    box.append(fixCard);
    box.append(h('details', { class: 'card' }, h('summary', { style: 'cursor:pointer;font-weight:700' }, t('res.orig')), h('div', { style: 'margin-top:12px' }, runOutput(r.run))));
  }

  /* ================================================================ PAGE : NOTIONS */
  async function pageNotions(root) {
    root.append(pageHead(t('notions.title'), t('notions.sub')));
    const tax = await taxonomy(); let cur = store.get('fh_notion', null); store.set('fh_notion', null);
    cur = tax.classes.find((c) => c.id === cur) || tax.classes[0]; let level = 'beginner';
    const list = h('div', { class: 'card notion-list' }); const detail = h('div', { class: 'card' });
    root.append(h('div', { class: 'grid', style: 'grid-template-columns:minmax(0,300px) minmax(0,1fr);align-items:start' }, list, detail));
    document.querySelector('main').classList.add('notions-wrap');
    const style = h('style', null, '@media(max-width:960px){.notions-wrap .grid{grid-template-columns:1fr!important}}'); root.append(style);
    function draw() {
      list.replaceChildren(); for (const [nk, nl] of Object.entries(tax.notions)) {
        list.append(h('div', null, h('h3', null, nl), tax.classes.filter((c) => c.notion === nk).map((c) => h('button', { class: 'pill-btn', 'aria-current': c.id === cur.id, onclick: () => { cur = c; draw(); } }, c.name))));
      }
      detail.replaceChildren(h('h2', { style: 'font-size:30px;font-weight:800;margin-bottom:10px' }, cur.name),
        h('div', { class: 'terms' }, h('span', null, '🇫🇷 ' + cur.term.fr), '↔', h('span', null, '🇬🇧 ' + cur.term.en)),
        h('p', { class: 'belief', style: 'margin:18px 0 6px' }, cur.belief), h('p', null, cur.truth),
        h('div', { class: 'tabs', role: 'tablist', style: 'margin:14px 0' }, ['beginner', 'intermediate', 'advanced'].map((l) => h('button', { class: 'tab', role: 'tab', 'aria-selected': l === level, onclick: () => { level = l; draw(); } }, t('lvl.' + l)))),
        h('div', { class: 'note info' }, cur.levels[level]),
        h('div', { class: 'pair', style: 'margin-top:16px' }, h('div', { class: 'pane bad-pane' }, h('h4', null, t('res.bad')), codeBlock(cur.bad)), h('div', { class: 'pane good-pane' }, h('h4', null, t('res.good')), codeBlock(cur.good))),
        h('p', { style: 'margin-top:14px' }, h('b', null, t('res.fix') + ' : '), cur.fix),
        h('div', { style: 'display:flex;gap:10px;flex-wrap:wrap' }, h('a', { class: 'btn ghost small', href: '#/', onclick: () => { state.draft = cur.bad.replace(/ +#.*$/gm, ''); store.set('fh_draft', state.draft); } }, t('notions.try')),
          h('a', { class: 'btn small', href: '#/exercices', onclick: () => store.set('fh_ex', cur.id + '-1') }, t('notions.train'))));
    }
    draw();
  }

  /* ================================================================ PAGE : EXERCICES */
  async function pageExercises(root) {
    root.append(pageHead(t('ex2.title'), t('ex2.sub')));
    const data = await api(`/exercises?lang=${state.lang}` + (state.student ? `&student_id=${state.student.id}` : ''));
    const list = h('div', { class: 'card' }); const work = h('div'); let fails = 0;
    root.append(h('div', { class: 'grid cols-2', style: 'grid-template-columns:minmax(0,1fr) minmax(0,1.6fr)' }, list, work));
    const want = store.get('fh_ex', null); store.set('fh_ex', null);
    const row = (e, reco) => h('button', { class: 'pill-btn', onclick: () => open(e.id) }, h('div', { style: 'display:flex;justify-content:space-between;gap:8px' }, h('span', null, e.title), e.solved ? h('span', { class: 'badge ok' }, '✓') : reco ? h('span', { class: 'badge info' }, '★') : null), h('div', { class: 'tiny' }, e.concept + ' · ' + t('ex2.level') + ' ' + e.level));
    const solvedSet = new Set(data.all.filter((e) => e.solved).map((e) => e.id));
    list.append(h('h3', null, t('ex2.reco')), data.recommended.map((e) => row({ ...e, solved: solvedSet.has(e.id) }, true)), h('h3', { style: 'margin-top:20px' }, t('ex2.all')), data.all.map((e) => row(e, false)));
    list.append(h('button', { class: 'btn ghost small', style: 'margin-top:16px', onclick: async () => {
      const cid = (data.weak[0]) || 'REF_COPY'; try { const ex = await api('/exercises/generate', { method: 'POST', body: { cid, lang: state.lang } }); data.all.push(ex); open(ex.id, ex); } catch (e) { toast(e.status === 503 ? t('ex2.genfail') : e.message); } } }, '✨ ' + t('ex2.gen')));
    function openEx(ex) {
      fails = 0; const ed = makeEditor(ex.starter, 9); const out = h('div'); const sol = h('div');
      const hintEl = h('div', { class: 'note info hidden', style: 'margin-top:12px' }, '💡 ' + ex.hint);
      const run = h('button', { class: 'btn' }, t('ex2.run'));
      run.addEventListener('click', async () => {
        run.disabled = true; out.replaceChildren(spinner());
        try {
          const r = await api(`/exercises/${ex.id}/submit`, { method: 'POST', body: { code: ed.ta.value, student_id: state.student ? state.student.id : null, lang: state.lang } });
          out.replaceChildren(h('div', null, h('span', { class: 'stamp ' + (r.passed ? 'ok' : 'bad') }, r.passed ? t('ex2.pass') : t('ex2.fail'))),
            r.error && !(r.tests || []).length ? h('div', { class: 'out err', style: 'margin-top:12px' }, r.error) : null,
            h('ul', { class: 'tests' }, (r.tests || []).map((x) => h('li', null, h('span', { class: 'dot ' + (x.passed ? '' : 'no'), style: 'width:20px;height:20px;border-radius:50%;display:grid;place-items:center;color:#fff;font-size:12px;flex:none;background:' + (x.passed ? 'var(--ok)' : 'var(--bad)') }, x.passed ? '✓' : '✕'), h('div', null, x.name, x.message ? h('div', { class: 'msg' }, x.message) : null)))),
            r.passed && r.next ? h('button', { class: 'btn small', onclick: () => open(r.next.id) }, t('ex2.next') + ' : ' + r.next.title) : null);
          if (!r.passed) { fails++; if (fails >= 2) { sol.replaceChildren(h('button', { class: 'btn ghost small', onclick: async () => { const s = await api(`/exercises/${ex.id}/solution`); sol.replaceChildren(h('div', { class: 'pane good-pane' }, h('h4', null, t('ex2.solution')), codeBlock(s.solution))); } }, t('ex2.solution'))); } }
          else if (state.student) { solvedSet.add(ex.id); }
        } catch (e) { out.replaceChildren(h('div', { class: 'note' }, e.message)); } finally { run.disabled = false; }
      });
      work.replaceChildren(h('div', { class: 'card' }, h('div', { style: 'display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px' }, h('span', { class: 'badge info' }, ex.concept), h('span', { class: 'badge warn' }, t('ex2.level') + ' ' + ex.level), ex.generated ? h('span', { class: 'badge ok' }, '✨ ' + t('ex2.gen.tag')) : null),
        h('h2', { style: 'font-size:28px;margin-bottom:8px' }, ex.title), h('p', null, ex.statement),
        h('div', { class: 'copie', style: 'margin:14px 0' }, ed.el),
        h('div', { style: 'display:flex;gap:10px;flex-wrap:wrap' }, run, h('button', { class: 'btn ghost', onclick: () => hintEl.classList.toggle('hidden') }, t('ex2.hint'))),
        hintEl, h('div', { style: 'margin-top:16px' }, out), h('div', { style: 'margin-top:12px' }, sol), h('p', { class: 'tiny', style: 'margin-top:10px' }, t('ex2.reveal'))));
    }
    async function open(id, known) { const ex = known || await api(`/exercises/${id}?lang=${state.lang}`); openEx(ex); if (window.innerWidth < 960) work.scrollIntoView({ behavior: 'smooth' }); }
    if (want) open(want); else if (data.recommended[0]) open(data.recommended[0].id); else work.append(h('div', { class: 'empty' }, t('ex2.pick')));
  }

  /* ================================================================ PAGE : PROFIL */
  async function pageProfile(root) {
    root.append(pageHead(t('prof.title'), t('prof.sub')));
    if (!state.student) { root.append(h('div', { class: 'empty' }, h('p', null, t('prof.login')), h('button', { class: 'btn', onclick: askLogin }, t('user.login')))); return; }
    const p = await api(`/students/${state.student.id}/profile?lang=${state.lang}`);
    root.append(h('div', { class: 'grid cols-4' }, [[p.totals.errors, 'prof.errors'], [p.totals.passed, 'prof.passed'], [p.totals.attempts, 'prof.attempts'], [p.due.length, 'prof.due']].map(([n, k]) => h('div', { class: 'card tile' }, h('div', { class: 'big' }, n), h('div', { class: 'lbl' }, t(k))))));
    if (!p.mastery.length && !p.history.length) { root.append(h('div', { class: 'empty', style: 'margin-top:20px' }, t('prof.empty'))); return; }
    const due = p.due.length ? h('div', { class: 'note', style: 'margin-top:20px' }, h('b', null, '🔔 ' + t('prof.review') + ' : '), p.due.map((m) => h('a', { href: '#/exercices', style: 'margin-right:12px', onclick: () => store.set('fh_ex', m.cid + '-1') }, m.name))) : null;
    const mast = h('div', { class: 'card', style: 'margin-top:20px' }, h('h3', null, t('prof.mastery')), p.mastery.map((m) => h('div', { class: 'mrow' }, h('b', null, m.name), h('div', { class: 'tiny' }, `${m.errors} ${t('prof.errcount')} · ${m.passes} ${t('prof.okcount')} · ${t('prof.next')} ${m.due_at.slice(0, 10)}`), h('div', { class: 'boxes', title: t('prof.box') + ' ' + m.box }, [1, 2, 3, 4, 5].map((i) => h('i', { class: i <= m.box ? 'on' : '' }))))));
    const hist = h('div', { class: 'card', style: 'margin-top:20px' }, h('h3', null, t('prof.history')), h('table', { class: 'tbl' }, h('tbody', null, p.history.map((x) => h('tr', null, h('td', null, x.created_at.slice(0, 16).replace('T', ' ')), h('td', null, x.name), h('td', null, h('span', { class: 'badge ' + (x.verified === 'verified' ? 'ok' : 'warn') }, x.verified === 'verified' ? '✔' : '–')))))));
    root.append(due, mast, hist);
  }

  /* ================================================================ PAGE : ENSEIGNANT */
  async function pageTeacher(root) {
    root.append(pageHead(t('t.title'), t('t.sub')));
    const body = h('div'); root.append(body);
    async function load() {
      let d; try { d = await api('/teacher/dashboard?lang=' + state.lang); } catch (e) {
        if (e.status !== 401) throw e;
        const pin = h('input', { class: 'input', type: 'password', placeholder: t('t.pin'), 'aria-label': t('t.pin'), style: 'max-width:220px' });
        const msg = h('span', { class: 'badge bad hidden' }, t('t.bad'));
        body.replaceChildren(h('div', { class: 'card', style: 'max-width:460px' }, h('div', { class: 'field' }, h('label', null, t('t.pin')), pin), h('div', { style: 'display:flex;gap:10px;align-items:center' }, h('button', { class: 'btn', onclick: () => { state.pin = pin.value; store.set('fh_pin', state.pin); load(); msg.classList.remove('hidden'); } }, t('t.enter')), msg), h('p', { class: 'tiny', style: 'margin-top:12px' }, 'FAHAMEY_TEACHER_PIN (défaut : 1234)')));
        return;
      }
      body.replaceChildren();
      const demo = h('div', { class: 'card', style: 'margin-top:20px' }, h('h3', null, t('t.demo')), h('div', { style: 'display:flex;gap:10px;flex-wrap:wrap' },
        h('button', { class: 'btn small', onclick: async () => { await api('/teacher/seed-demo', { method: 'POST' }); load(); } }, t('t.seed')),
        h('button', { class: 'btn ghost small', onclick: async () => { await api('/teacher/demo', { method: 'DELETE' }); load(); } }, t('t.clear'))));
      if (!d.n_submissions) { body.append(h('div', { class: 'empty' }, t('t.empty')), demo); return; }
      body.append(h('div', { class: 'grid cols-3' }, [[d.n_submissions, 't.subs'], [d.n_students, 't.studs'], [pct(d.verified_rate), 't.ver']].map(([n, k]) => h('div', { class: 'card tile' }, h('div', { class: 'big' }, n), h('div', { class: 'lbl' }, t(k))))));
      const max = Math.max(...d.frequencies.map((f) => f.count), 1);
      body.append(h('div', { class: 'card', style: 'margin-top:20px' }, h('h3', null, t('t.freq')), d.frequencies.filter((f) => f.count).map((f) => h('div', { class: 'hbar' }, h('span', null, f.name), h('div', { class: 'track' }, h('div', { class: 'fill', style: `width:${(f.count / max) * 100}%` })), h('b', null, `${f.count} · ${f.students} ${t('t.students')}`)))));
      body.append(h('div', { class: 'grid cols-3', style: 'margin-top:20px' }, d.by_notion.map((n) => h('div', { class: 'card tile' }, h('div', { class: 'big' }, n.count), h('div', { class: 'lbl' }, d.notions[n.notion])))));
      if (d.clusters.length) body.append(h('div', { class: 'card', style: 'margin-top:20px' }, h('h3', null, t('t.clusters')), h('p', { class: 'tiny' }, t('t.clusters.note') + ' silhouette = ' + d.clusters[0].silhouette),
        h('div', { class: 'grid', style: 'grid-template-columns:repeat(auto-fill,minmax(280px,1fr))' }, d.clusters.map((c) => h('div', { class: 'cluster' }, h('b', null, c.name), h('div', { class: 'tiny' }, `${c.size} ${t('t.size')} · ${c.students} ${t('t.students')} · ${t('t.purity')} ${pct(c.purity)}`), h('pre', null, c.example), c.example_error ? h('div', { class: 'tiny', style: 'font-family:var(--f-code)' }, c.example_error) : null)))));
      // mini-leçon
      const sel = h('select', { class: 'select', style: 'max-width:340px', 'aria-label': t('t.lesson') }, d.frequencies.map((f) => h('option', { value: f.cid }, `${f.name} (${f.count})`)));
      const lessonBox = h('div', { style: 'margin-top:16px' });
      body.append(h('div', { class: 'card', style: 'margin-top:20px' }, h('h3', null, t('t.lesson')), h('div', { style: 'display:flex;gap:10px;flex-wrap:wrap' }, sel, h('button', { class: 'btn', onclick: async () => { lessonBox.replaceChildren(spinner()); const L = await api('/teacher/lesson', { method: 'POST', body: { cid: sel.value, lang: state.lang } }); renderLesson(lessonBox, L); } }, t('t.gen'))), lessonBox));
      // cours RAG
      const courses = await api('/teacher/course'); const title = h('input', { class: 'input', placeholder: t('t.title.f') }); const text = h('textarea', { class: 'input', rows: 5, placeholder: t('t.text') }); const lg = h('select', { class: 'select', style: 'max-width:120px' }, h('option', { value: 'fr' }, 'FR'), h('option', { value: 'en' }, 'EN'));
      body.append(h('div', { class: 'card', style: 'margin-top:20px' }, h('h3', null, t('t.course')), h('ul', null, courses.map((c) => h('li', null, `${c.source} (${c.lang}, ${c.sections} sections)${c.origin === 'upload' ? ' ⬆' : ''}`))),
        h('h4', { style: 'margin:16px 0 8px' }, t('t.addcourse')), h('div', { class: 'grid' }, title, text, h('div', { style: 'display:flex;gap:10px' }, lg, h('button', { class: 'btn small', onclick: async () => { if (!title.value || text.value.length < 20) return; await api('/teacher/course', { method: 'POST', body: { title: title.value, text: text.value, lang: lg.value } }); toast('✓'); load(); } }, t('t.add'))))));
      body.append(demo);
    }
    await load();
  }
  function renderLesson(box, L) {
    box.replaceChildren(h('div', { class: 'lesson' }, h('div', { class: 'tiny' }, L.notion + ' · ' + t('t.objective')), h('h2', null, L.title), h('p', { class: 'belief' }, L.belief), h('p', null, L.truth),
      h('h4', null, t('res.bad') + ' / ' + t('res.good')), h('div', { class: 'pair' }, h('div', { class: 'pane bad-pane' }, h('h4', null, t('res.bad')), codeBlock(L.bad)), h('div', { class: 'pane good-pane' }, h('h4', null, t('res.good')), codeBlock(L.good))),
      h('h4', null, t('t.checks')), L.quick_checks.map((q) => h('div', { class: 'pair', style: 'margin-bottom:10px' }, h('div', { class: 'pane' }, codeBlock(q.code)), h('div', { class: 'pane' }, h('h4', null, t('t.answer')), codeBlock(q.answer)))),
      h('h4', null, t('res.fix')), h('p', null, L.fix),
      L.course_sources.length ? [h('h4', null, t('t.sources')), L.course_sources.map((s) => h('div', { class: 'src' }, h('b', null, s.source + ' › ' + s.section), h('p', null, s.text)))] : null,
      L.exercise ? [h('h4', null, t('t.exercise')), h('p', null, h('b', null, L.exercise.title + ' — '), L.exercise.statement)] : null,
      h('button', { class: 'btn ghost small', onclick: () => window.print() }, '🖨 ' + t('t.print'))));
  }

  /* ================================================================ PAGE : ÉVALUATION */
  async function pageEval(root) {
    root.append(pageHead(t('ev.title'), t('ev.sub')));
    const d = await api('/evaluation'); const names = Object.keys(d.systems || {});
    if (!names.length) { root.append(h('div', { class: 'empty' }, t('ev.empty'))); return; }
    const best = Math.max(...names.map((n) => d.systems[n].accuracy));
    root.append(h('div', { class: 'card' }, h('p', { class: 'tiny' }, `${d.n} ${t('ev.n')} · ${d.protocol} · ${d.generated_at}`),
      h('div', { style: 'overflow-x:auto' }, h('table', { class: 'tbl' }, h('thead', null, h('tr', null, [t('ev.system'), t('ev.acc'), t('ev.f1'), t('ev.fr'), t('ev.en'), t('ev.silent')].map((x) => h('th', null, x)))),
        h('tbody', null, names.map((n) => { const s = d.systems[n]; return h('tr', null, h('td', null, h('b', null, t('ev.' + n))), h('td', null, h('span', { class: 'badge ' + (s.accuracy === best ? 'ok' : 'info') }, pct(s.accuracy))), h('td', null, s.macro_f1.toFixed(3)), h('td', null, pct(s.accuracy_fr)), h('td', null, pct(s.accuracy_en)), h('td', null, pct(s.silent_bug_accuracy))); })))),
      state.pin ? h('button', { class: 'btn ghost small', style: 'margin-top:12px', onclick: async (e) => { e.target.disabled = true; try { await api('/evaluation/run', { method: 'POST' }); } catch (x) { toast(x.message); } route(); } }, t('ev.run')) : null));
    const H = d.systems.hybrid; const ids = d.classes;
    if (H) {
      const grid = h('div', { class: 'cm' }); grid.append(h('div', null, h('span'), ids.map((c) => h('span', { class: 'h' }, c.slice(0, 5)))));
      H.confusion.forEach((r, i) => { const mx = Math.max(...r, 1); grid.append(h('div', null, h('span', { class: 'rl' }, ids[i].slice(0, 9)), r.map((v, j) => h('span', { class: 'cell', title: `${ids[i]} → ${ids[j]} : ${v}`, style: `background:${v ? (i === j ? `color-mix(in srgb,var(--ok) ${Math.round((v / mx) * 85)}%,var(--paper-2))` : 'var(--bad-soft)') : ''};color:${v && i !== j ? 'var(--bad)' : 'inherit'}` }, v || '')))); });
      root.append(h('div', { class: 'card', style: 'margin-top:20px' }, h('h3', null, t('ev.cm')), grid));
    }
    root.append(h('div', { class: 'note', style: 'margin-top:20px' }, h('b', null, '⚠ ' + t('ev.limits') + ' : '), t('ev.limits.text')));
  }

  /* ================================================================ routeur */
  const PAGES = { '#/': pageTutor, '#/notions': pageNotions, '#/exercices': pageExercises, '#/profil': pageProfile, '#/enseignant': pageTeacher, '#/evaluation': pageEval };
  async function route() {
    const root = $('#app'); root.replaceChildren(); renderChrome();
    const fn = PAGES[location.hash || '#/'] || pageTutor;
    document.title = 'FahameyAI — ' + t(ROUTES.find((r) => r[0] === (location.hash || '#/'))?.[2] || 'nav.tutor');
    try { await fn(root); } catch (e) { if (e.message !== 'network') root.append(h('div', { class: 'note' }, e.message)); }
    window.scrollTo(0, 0);
  }
  window.addEventListener('hashchange', route);
  applyTheme();
  initWelcome();
  api('/config').then((c) => { state.config = c; }).catch(() => {});
  route();
  if (!state.student && !store.get('fh_asked', false)) {
    document.addEventListener('welcome:entered', () => {
      store.set('fh_asked', true);
      setTimeout(askLogin, 350);
    }, { once: true });
  }
})();
