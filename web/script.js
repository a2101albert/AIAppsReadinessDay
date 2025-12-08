
const $ = (id) => document.getElementById(id);
const baseUrlInput = $('base-url');
function getBaseUrl() {
  const val = (baseUrlInput.value || '').trim();
  if (!val) throw new Error('Base URL is empty');
  const url = val.replace(/\/$/, '');
  // Warn if pointing to the same origin as the static server (likely http.server)
  const origin = new URL(url).origin;
  if (origin === window.location.origin) {
    console.warn('Base URL matches page origin; if this is the static server, POST will fail.');
  }
  return url;
}
async function post(path, body) {
  const url = getBaseUrl() + path;
  const res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return await res.json();
}
async function doAsk() {
  const q = $('ask-input').value.trim(); if (!q) return;
  const btn = $('ask-btn'); btn.disabled = true; $('ask-output').textContent = 'Thinking…';
  try {
    const data = await post('/ask', { question: q });
    const el = $('ask-output'); el.innerHTML='';
    const answer = document.createElement('div'); answer.textContent = data.answer;
    const cites = document.createElement('div'); cites.className = 'citations';
    if (data.citations?.length) {
      cites.innerHTML = '<strong>Citations:</strong> ' + data.citations.map(c => c.source_url ? `<a target="_blank" href="${c.source_url}">${c.title || c.source_url}</a>` : (c.title||'')).join(' • ');
    } else { cites.innerHTML = '<em>No citations returned</em>'; }
    el.appendChild(answer); el.appendChild(cites);
  } catch (e) { $('ask-output').textContent = 'Error: ' + e.message + ' (check Base URL)'; }
  finally { btn.disabled = false; }
}
async function doTimeline() {
  const topic = $('tl-input').value.trim(); if (!topic) return;
  const btn = $('tl-btn'); btn.disabled = true; $('tl-output').innerHTML = '<li>Building…</li>';
  try { const data = await post('/timeline', { topic }); const ul = $('tl-output'); ul.innerHTML='';
        (data.timeline || []).forEach(item => { const li=document.createElement('li'); li.innerHTML = `<strong>${item.date || '—'}</strong> – ${item.title} ${item.source_url ? `(<a target="_blank" href="${item.source_url}">source</a>)` : ''}`; ul.appendChild(li); }); }
  catch (e) { $('tl-output').innerHTML = `<li>Error: ${e.message} (check Base URL)</li>`; }
  finally { btn.disabled = false; }
}
async function doEval() {
  const input = $('eval-input').value.trim(); const mode = $('eval-mode').value; if (!input) return;
  const btn = $('eval-btn'); btn.disabled = true; $('eval-output').textContent = 'Calling /eval-hook…';
  try { const data = await post('/eval-hook', { input, mode }); $('eval-output').textContent = JSON.stringify(data, null, 2); }
  catch (e) { $('eval-output').textContent = 'Error: ' + e.message + ' (check Base URL)'; }
  finally { btn.disabled = false; }
}
$('ask-btn').addEventListener('click', doAsk);
$('tl-btn').addEventListener('click', doTimeline);
$('eval-btn').addEventListener('click', doEval);
['ask-input','tl-input','eval-input'].forEach(id => { $(id).addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { if (id==='ask-input') doAsk(); if (id==='tl-input') doTimeline(); if (id==='eval-input') doEval(); } }); });
