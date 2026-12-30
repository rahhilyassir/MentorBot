// MentorBot — logique de l'interface (Projet H : AI Programming Mentor Avatar)
import { MentorAvatar } from './avatar.js';

const $ = (id) => document.getElementById(id);
const STATE_FR = {
  idle: 'veille', thinking: 'réflexion', speaking: 'parole', explaining: 'explication',
  pointing: 'désignation', warning: 'alerte', celebrating: 'félicitations', listening: 'écoute'
};
const STATE_ICON = { warning: '⚠️', celebrating: '🎉', pointing: '👉', explaining: '💬', thinking: '🤔', idle: '🤖' };
const TEST_FR = {
  passed: ['✅', 'Tests réussis'], failed: ['❌', 'Tests en échec — le défaut est reproduit'],
  timeout: ['⏱️', 'Délai dépassé — la fonction ne se termine pas (boucle infinie)'],
  skipped: ['⏭️', 'Tests ignorés'], error: ['💥', "Erreur lors de l'exécution des tests"]
};

let avatar = null;
let samples = [];
let currentSample = 0;
let currentResult = null;
let lastSpeech = { text: '', audioUrl: null, duration: 0 };
let busy = false;
let qaEntries = [];

/* ------------------------------------------------------------------ */
/* Utilitaires                                                         */
/* ------------------------------------------------------------------ */
function esc(s) {
  return String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
function renderInline(text) {
  let s = esc(text || '');
  s = s.replace(/```([\s\S]*?)```/g, (_, code) => `<pre class="code-block">${code.trim()}</pre>`);
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  s = s.replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>');
  return s;
}
function toast(msg) {
  const t = $('toast'); t.textContent = msg; t.hidden = false;
  clearTimeout(t._timer); t._timer = setTimeout(() => { t.hidden = true; }, 3200);
}
function setStatus(text, spinner = false) {
  $('status-text').textContent = text;
  $('status-spinner').hidden = !spinner;
}
function setSpeech(text, highlight = false) {
  $('speech-text').textContent = text;
  $('speech-text').style.color = highlight ? '#0f2a5c' : '#21324f';
  $('speech-bubble').animate([{ transform: 'scale(0.985)' }, { transform: 'scale(1)' }], { duration: 220 });
}
function updateChips(state, emotion) {
  const cs = $('chip-state'); cs.textContent = STATE_FR[state] || state; cs.className = 'chip chip-' + state;
  const ce = $('chip-emotion'); ce.textContent = emotion || 'neutre'; ce.className = 'chip chip-' + (emotion || 'neutral');
  const names = { neutral: 'neutre', concerned: 'inquiet', serious: 'sérieux', happy: 'joyeux', surprised: 'surpris', encouraging: 'encourageant' };
  ce.textContent = names[emotion] || emotion || 'neutre';
  $('stage-caption').textContent = `MentorBot — ${STATE_FR[state] || state}`;
}

/* ------------------------------------------------------------------ */
/* Éditeur & numéros de ligne                                          */
/* ------------------------------------------------------------------ */
let highlightInfo = { lines: [], primary: null, type: 'error' };
function renderLineNumbers() {
  const lines = $('code-editor').value.split('\n');
  const box = $('line-numbers');
  const hl = new Set(highlightInfo.lines.map(Number));
  box.innerHTML = lines.map((_, i) => {
    const n = i + 1;
    let cls = 'ln';
    if (hl.has(n)) { cls += ' hl'; if (highlightInfo.type === 'success') cls += ' success'; if (n === Number(highlightInfo.primary)) cls += ' primary'; }
    return `<span class="${cls}">${n}</span>`;
  }).join('');
  box.scrollTop = $('code-editor').scrollTop;
}
function setHighlight(lines, primary, type) {
  highlightInfo = { lines: (lines || []).map(Number), primary: primary ? Number(primary) : null, type: type || 'error' };
  renderLineNumbers();
  if (primary) {
    const ed = $('code-editor');
    ed.scrollTop = Math.max(0, (Number(primary) - 3) * 20.2);
    $('line-numbers').scrollTop = ed.scrollTop;
  }
}
function loadSample(index) {
  currentSample = Number(index) || 0;
  const s = samples[currentSample];
  if (!s) return;
  $('code-editor').value = s.code;
  $('sample-desc').textContent = `${s.title} — ${s.description}`;
  $('sample-select').value = String(currentSample);
  setHighlight([], null, 'error');
  resetResults();
  setStatus('Prêt');
  if (avatar) avatar.setState('idle', 'neutral');
  updateChips('idle', 'neutral');
  setSpeech("Nouvel exemple chargé. Clique sur « Analyser le code » pour que je l'examine.");
}
function resetResults() {
  currentResult = null;
  $('diag-empty').hidden = false; $('diag-content').hidden = true;
  $('docs-empty').hidden = false; $('docs-content').hidden = true;
  $('tests-empty').hidden = false; $('tests-content').hidden = true;
  $('agent-empty').hidden = false; $('agent-content').hidden = true;
  qaEntries = []; renderQa();
}

/* ------------------------------------------------------------------ */
/* Onglets                                                             */
/* ------------------------------------------------------------------ */
function switchTab(name) {
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === name));
  document.querySelectorAll('.tab-content').forEach(t => t.classList.toggle('active', t.id === 'tab-' + name));
}

/* ------------------------------------------------------------------ */
/* Rendu des résultats                                                 */
/* ------------------------------------------------------------------ */
function renderDiagnostic(res) {
  const cl = res.classification || {};
  const plan = res.behavior || {};
  const clsBanner = plan.highlight === 'success' ? 'success' : (plan.highlight === 'error' ? 'error' : 'info');
  const icon = STATE_ICON[plan.state] || '🩺';
  $('diag-empty').hidden = true;
  const host = $('diag-content');
  host.hidden = false;
  let html = '';
  if (cl.available === false) {
    html += `<div class="diag-banner error"><div class="diag-icon">⚠️</div><div><p class="diag-title">Classifieur Deep Learning indisponible</p>
      <p class="diag-sub">${esc(cl.error || '')}</p></div></div>`;
  } else {
    html += `<div class="diag-banner ${clsBanner}">
      <div class="diag-icon">${icon}</div><div style="flex:1">
        <p class="diag-title">${esc(cl.label_fr || cl.label)}</p>
        <p class="diag-sub">Classe <code class="inline-code">${esc(cl.label)}</code> · confiance ${(cl.confidence * 100).toFixed(1)} %
          · ${esc(cl.model || 'CodeDefectTransformer')}${res.llm && res.llm.used_fallback ? ' · explication en repli sans LLM' : ' · explication LLM'}</p>
        <div class="conf-bar"><span style="width:${Math.round((cl.confidence || 0) * 100)}%"></span></div>
      </div></div>`;
    const probs = (cl.probabilities || []).slice(0, 7);
    html += `<div class="section-title">📊 Probabilités par classe (softmax)</div>`;
    html += probs.map((p, i) => `<div class="prob-row ${i === 0 ? 'top' : ''}">
      <span class="prob-label" title="${esc(p.label_fr)}">${i === 0 ? '▸ ' : ''}${esc(p.label_fr)}</span>
      <span class="prob-track"><span class="prob-fill" style="width:${Math.max(1, p.probability * 100).toFixed(1)}%"></span></span>
      <span class="prob-val">${(p.probability * 100).toFixed(1)}%</span></div>`).join('');
  }

  html += `<div class="section-title">🧠 Explication du mentor</div>
    <div class="explanation-box">${renderInline(res.explanation || '')}</div>`;
  if (res.question) html += `<div class="rag-query"><strong>Question associée :</strong> ${esc(res.question)}</div>`;
  if (res.correction) {
    html += `<div class="code-head"><span>🛠️ Correction proposée</span>
      <button class="btn-ghost" id="btn-copy-correction">📋 Copier</button></div>
      <pre class="code-block" id="correction-block">${esc(res.correction)}</pre>`;
  }
  const st = res.static_analysis || {};
  html += `<div class="section-title">🔎 Analyse statique (AST)</div>`;
  if (st.syntax_ok === false && st.syntax_error) {
    html += `<div class="finding"><span class="sev haute">Syntaxe</span><div>
      <p class="finding-title"><span class="line-tag">ligne ${st.syntax_error.line}</span>Erreur de syntaxe</p>
      <p class="finding-desc">${esc(st.syntax_error.message)} — <code class="inline-code">${esc(st.syntax_error.text || '')}</code></p></div></div>`;
  } else if ((st.findings || []).length === 0) {
    html += `<div class="doc-card" style="border-color:#c7e8d5;background:#f5fcf8;color:#1c6b40;font-size:12px">
      ✅ Aucune anomalie structurelle détectée par l'analyse statique.</div>`;
  } else {
    html += st.findings.map(f => `<div class="finding">
      <span class="sev ${esc(f.severity)}">${esc(f.severity)}</span>
      <div><p class="finding-title"><span class="line-tag">ligne ${f.line}</span>${esc(f.message)}</p>
      <p class="finding-desc">${esc(f.explanation)}</p>
      ${f.snippet ? `<pre class="code-block" style="margin-top:6px;max-height:70px">${esc(f.snippet)}</pre>` : ''}</div></div>`).join('');
  }
  host.innerHTML = html;
  const copyBtn = $('btn-copy-correction');
  if (copyBtn) copyBtn.onclick = () => {
    navigator.clipboard?.writeText(res.correction || '').then(() => toast('Correction copiée dans le presse-papiers.')).catch(() => toast('Copie impossible dans ce navigateur.'));
  };
}

function renderDocs(res) {
  const rag = res.rag || {};
  $('docs-empty').hidden = true;
  const host = $('docs-content'); host.hidden = false;
  let html = `<div class="rag-query"><strong>Requête RAG :</strong> ${esc(rag.query || '')}
    <br><span style="opacity:.8">Backend : ${esc((rag.status || {}).backend || '—')} · ${(rag.docs || []).length} extrait(s) retenu(s)</span></div>`;
  (rag.docs || []).forEach((d, i) => {
    html += `<div class="doc-card">
      <div class="doc-head"><span class="doc-title">[Doc ${i + 1}] ${esc(d.title)}</span>
        <span class="doc-section">${esc(d.section)}</span>
        <span class="doc-score">score ${Number(d.score || 0).toFixed(3)} · ${esc(d.source || '')}</span></div>
      <p class="doc-text">${esc(d.text)}</p></div>`;
  });
  if (!(rag.docs || []).length) html += `<div class="doc-card">Aucun document pertinent retourné.</div>`;
  host.innerHTML = html;
  renderQa();
}
function renderQa() {
  const log = $('qa-log');
  if (!qaEntries.length) { log.hidden = true; log.innerHTML = ''; return; }
  log.hidden = false;
  log.innerHTML = `<div class="section-title">💬 Échanges avec le mentor</div>` + qaEntries.map(e => `
    <div class="qa-item"><p class="qa-q">🧑 ${esc(e.question)}</p><div class="qa-a">${renderInline(e.answer)}</div>
    <p class="qa-src">Sources : ${(e.sources || []).map(s => `${esc(s.title)} › ${esc(s.section)}`).join(' · ') || '—'}</p></div>`).join('');
}

function renderTests(res) {
  const t = res.tests || {};
  $('tests-empty').hidden = true;
  const host = $('tests-content'); host.hidden = false;
  const [icon, label] = TEST_FR[t.status] || ['🧪', t.status || 'inconnu'];
  let html = `<div class="test-status ${esc(t.status || 'skipped')}"><span style="font-size:18px">${icon}</span>
    <div><div>${esc(label)}</div>
    <div style="font-weight:500;font-size:11.5px;opacity:.85;margin-top:2px">${esc(t.description || '')}</div></div></div>`;
  if (t.ran) {
    html += `<div class="test-meta">
      <span class="meta-pill">⏱️ durée ${t.duration_s} s</span>
      <span class="meta-pill">code de sortie ${t.exit_code}</span>
      <span class="meta-pill">preuve #${esc(t.proof_id)}</span>
      <span class="meta-pill">timeout ${t.timeout_s} s</span></div>`;
    if ((t.tests || []).length) {
      html += `<div class="section-title">🧪 Tests exécutés</div><div class="test-list">` +
        t.tests.map(x => `<span class="test-chip ${esc(x.status)}">${x.status === 'passed' ? '✓' : '✗'} ${esc(x.name)}</span>`).join('') + `</div>`;
    }
    html += `<div class="section-title">💻 Commande exécutée (sandbox isolé)</div>
      <pre class="code-block">${esc(t.command || '')}</pre>`;
  }
  if (t.generated_test_code) {
    html += `<div class="section-title">📝 Test généré (format pytest : fonctions test_* + assert)</div><pre class="code-block">${esc(t.generated_test_code)}</pre>`;
  }
  html += `<div class="section-title">📜 Journal d'exécution réel (preuve)</div>
    <div class="log-box">${esc(t.stdout || t.stderr || '(aucune sortie)')}</div>`;
  html += `<p style="font-size:11px;color:#6d7d98;line-height:1.5;margin-top:8px">ℹ️ Le mentor ne déclare jamais un test réussi sans preuve :
    le statut affiché provient du code de sortie et du journal ci-dessus. Les tests s'exécutent dans un dossier temporaire isolé
    (python -I) via un harnais léger compatible pytest, avec un délai maximal de ${t.timeout_s || 8} secondes.</p>`;
  host.innerHTML = html;
}

function renderAgent(res) {
  $('agent-empty').hidden = true;
  const host = $('agent-content'); host.hidden = false;
  let html = `<div class="section-title">🧭 Décisions de l'agent</div><ul class="decision-list">` +
    (res.decision_log || []).map(d => `<li>${esc(d)}</li>`).join('') + `</ul>`;
  html += `<div class="section-title">🛠️ Outils exécutés (${(res.trace || []).length}) — durée totale ${res.total_duration_s} s</div>`;
  html += (res.trace || []).map(step => `<div class="trace-row ${esc(step.status)}">
      <span class="trace-dot"></span>
      <div><p class="trace-label">${esc(step.label)}</p><p class="trace-summary">${esc(step.summary || '')}</p></div>
      <span class="trace-dur">${step.duration_s} s</span></div>`).join('');
  html += `<div class="section-title">📦 Sortie structurée (extrait)</div>
    <pre class="code-block">${esc(JSON.stringify({
      id: res.id, timestamp: res.timestamp, classification: { label: res.classification?.label, confidence: res.classification?.confidence },
      tests: { status: res.tests?.status, proof_id: res.tests?.proof_id, exit_code: res.tests?.exit_code },
      rag_docs: (res.rag?.docs || []).length, behavior: { state: res.behavior?.state, emotion: res.behavior?.emotion,
        focus_lines: res.behavior?.focus_lines, speech: res.behavior?.speech }, audio: res.behavior?.audio?.audio_url
    }, null, 2))}</pre>`;
  host.innerHTML = html;
}

function speakPlan(behavior, textFallback) {
  const text = behavior.speech || textFallback || '';
  setSpeech(text, true);
  lastSpeech = { text, audioUrl: behavior.audio?.audio_url || null, duration: behavior.audio?.duration_s || 4 };
  updateChips(behavior.state || 'explaining', behavior.emotion || 'neutral');
  if (avatar) {
    avatar.playPlan(behavior);
    avatar.speak(behavior.audio?.ok ? behavior.audio.audio_url : null, behavior.audio?.duration_s || 4);
  } else if (behavior.audio?.ok) {
    try { new Audio(behavior.audio.audio_url).play().catch(() => {}); } catch (e) {}
  }
}

function renderResult(res) {
  currentResult = res;
  renderDiagnostic(res);
  renderDocs(res);
  renderTests(res);
  renderAgent(res);
  const plan = res.behavior || {};
  setHighlight(plan.focus_lines || [], plan.primary_line, plan.highlight === 'success' ? 'success' : 'error');
  speakPlan(plan);
  const nf = (res.static_analysis?.findings || []).length;
  setStatus(`Analyse terminée en ${res.total_duration_s} s · ${nf} anomalie(s) statique(s) · tests : ${res.tests?.status}`);
}

/* ------------------------------------------------------------------ */
/* Actions réseau                                                     */
/* ------------------------------------------------------------------ */
async function analyze() {
  if (busy) return;
  const code = $('code-editor').value;
  if (!code.trim()) { toast('Le code est vide.'); return; }
  busy = true;
  $('btn-analyze').disabled = true; $('btn-ask').disabled = true;
  setStatus('Analyse en cours…', true);
  if (avatar) avatar.setState('thinking', 'neutral');
  updateChips('thinking', 'neutral');
  setSpeech("Je réfléchis : j'analyse ton code, je consulte ma documentation Python et je prépare les tests…");
  try {
    const resp = await fetch('/api/analyze', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code }) });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || `Erreur HTTP ${resp.status}`);
    renderResult(data);
  } catch (err) {
    setStatus('Erreur : ' + err.message);
    updateChips('warning', 'concerned');
    if (avatar) avatar.setState('warning', 'concerned');
    setSpeech("Oups, une erreur est survenue pendant l'analyse : " + err.message);
    toast('Erreur : ' + err.message);
  } finally {
    busy = false; $('btn-analyze').disabled = false; $('btn-ask').disabled = false;
  }
}

async function askMentor(ev) {
  if (ev) ev.preventDefault();
  if (busy) return;
  const q = $('ask-input').value.trim();
  if (!q) { toast('Saisissez une question.'); return; }
  busy = true; $('btn-ask').disabled = true;
  if (avatar) avatar.setState('thinking', 'neutral');
  updateChips('thinking', 'neutral');
  setSpeech('Bonne question ! Je cherche la réponse dans ma documentation Python…');
  try {
    const resp = await fetch('/api/ask', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code: $('code-editor').value, question: q, classification: currentResult?.classification, tests: currentResult?.tests })
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || `Erreur HTTP ${resp.status}`);
    qaEntries.push({ question: q, answer: data.answer, sources: data.sources || [] });
    $('ask-input').value = '';
    $('docs-empty').hidden = true; $('docs-content').hidden = false;
    if (!currentResult) $('docs-content').innerHTML = '';
    renderQa();
    if (!currentResult) {
      $('docs-content').innerHTML = `<div class="rag-query"><strong>Recherche documentaire :</strong> ${esc(q)}</div>` +
        (data.sources || []).map((d, i) => `<div class="doc-card"><div class="doc-head"><span class="doc-title">[Doc ${i + 1}] ${esc(d.title)}</span><span class="doc-section">${esc(d.section)}</span><span class="doc-score">score ${Number(d.score || 0).toFixed(3)}</span></div><p class="doc-text">${esc(d.text)}</p></div>`).join('');
    }
    switchTab('docs');
    speakPlan(data.behavior, data.answer);
    setStatus('Réponse du mentor reçue');
  } catch (err) {
    toast('Erreur : ' + err.message);
    setSpeech("Je n'ai pas pu répondre : " + err.message);
    if (avatar) avatar.setState('warning', 'concerned');
  } finally {
    busy = false; $('btn-ask').disabled = false;
  }
}

function replaySpeech() {
  if (!lastSpeech.text) { toast('Aucune phrase à réécouter.'); return; }
  setSpeech(lastSpeech.text, true);
  if (avatar) {
    avatar.speak(lastSpeech.audioUrl, lastSpeech.duration || 4);
  } else if (lastSpeech.audioUrl) {
    try { new Audio(lastSpeech.audioUrl).play().catch(() => {}); } catch (e) {}
  }
}

function setupMic() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { toast("Reconnaissance vocale non supportée par ce navigateur — utilisez la saisie texte."); return; }
  const rec = new SR();
  rec.lang = 'fr-FR'; rec.interimResults = false; rec.maxAlternatives = 1;
  rec.onresult = (ev) => {
    const text = ev.results[0][0].transcript;
    $('ask-input').value = text;
    toast('Dictée reconnue : ' + text);
  };
  rec.onerror = (ev) => toast('Erreur de reconnaissance vocale : ' + (ev.error || 'inconnue'));
  try { rec.start(); $('btn-mic').textContent = '🔴'; rec.onend = () => { $('btn-mic').textContent = '🎤'; }; }
  catch (e) { toast('Micro indisponible.'); }
}

/* ------------------------------------------------------------------ */
/* Santé & initialisation                                             */
/* ------------------------------------------------------------------ */
async function refreshHealth() {
  // Les badges de santé ont été retirés de la barre de navigation.
  if (!$('badge-llm')) return;
}

async function init() {
  // Avatar 3D
  try {
    avatar = new MentorAvatar($('avatar-canvas'));
    updateChips('idle', 'neutral');
  } catch (err) {
    console.error('WebGL init error', err);
    $('avatar-fallback').hidden = false;
    avatar = null;
  }
  // Exemples de code
  try {
    const data = await (await fetch('/api/samples')).json();
    samples = data.samples || [];
    $('sample-select').innerHTML = samples.map((s, i) => `<option value="${i}">${esc(s.title)}</option>`).join('');
    if (samples.length) loadSample(0);
  } catch (e) { toast('Impossible de charger les exemples de code.'); }

  refreshHealth();
  setInterval(refreshHealth, 30000);

  // Événements
  $('btn-analyze').addEventListener('click', analyze);
  $('btn-reset').addEventListener('click', () => loadSample(currentSample));
  $('sample-select').addEventListener('change', (e) => loadSample(e.target.value));
  $('ask-form').addEventListener('submit', askMentor);
  $('btn-replay').addEventListener('click', replaySpeech);
  $('btn-mic').addEventListener('click', setupMic);
  $('code-editor').addEventListener('input', () => { highlightInfo = { lines: [], primary: null, type: 'error' }; renderLineNumbers(); });
  $('code-editor').addEventListener('scroll', () => { $('line-numbers').scrollTop = $('code-editor').scrollTop; });
  $('code-editor').addEventListener('keydown', (e) => {
    if (e.key === 'Tab') {
      e.preventDefault();
      const el = $('code-editor'), s = el.selectionStart, en = el.selectionEnd;
      el.value = el.value.substring(0, s) + '    ' + el.value.substring(en);
      el.selectionStart = el.selectionEnd = s + 4;
      renderLineNumbers();
    }
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); analyze(); }
  });
  document.querySelectorAll('.tab-btn').forEach(btn => btn.addEventListener('click', () => switchTab(btn.dataset.tab)));
}

init();
