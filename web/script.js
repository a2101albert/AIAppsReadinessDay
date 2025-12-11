
// Simple same-origin API calls - no CORS needed since UI is served from FastAPI

const $ = (id) => document.getElementById(id);

async function post(path, body) {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text || res.statusText}`);
  }
  return res.json();
}

async function doAsk() {
  const q = $('ask-input').value.trim();
  if (!q) return;
  
  const btn = $('ask-btn');
  const output = $('ask-output');
  btn.disabled = true;
  output.className = 'card loading';
  output.textContent = 'Thinking…';
  
  try {
    const data = await post('/ask', { question: q });
    output.className = 'card';
    output.innerHTML = '';
    
    const answer = document.createElement('div');
    answer.className = 'markdown-content';
    // Use marked to render markdown, fallback to innerHTML with basic processing
    const markedLib = window.marked || (typeof marked !== 'undefined' ? marked : null);

    if (markedLib && (typeof markedLib.parse === 'function' || typeof markedLib === 'function')) {
      // Configure marked for safe rendering
      if (typeof markedLib.setOptions === 'function') {
        markedLib.setOptions({
          breaks: true,  // Convert \n to <br>
          gfm: true      // GitHub Flavored Markdown
        });
      }
      const parser = typeof markedLib.parse === 'function' ? markedLib.parse : markedLib;
      answer.innerHTML = parser(data.answer);
    } else {
      // Basic fallback: convert newlines to <br> and escape HTML
      answer.innerHTML = data.answer
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/\n/g, '<br>');
    }
    output.appendChild(answer);
    
    if (data.citations?.length) {
      const cites = document.createElement('div');
      cites.className = 'citations';
      cites.innerHTML = '<strong>📎 Citations:</strong> ' + 
        data.citations.map(c => 
          c.source_url 
            ? `<a target="_blank" href="${c.source_url}">${c.title || c.source_url}</a>` 
            : (c.title || '')
        ).join(' • ');
      output.appendChild(cites);
    }
  } catch (e) {
    output.className = 'card error';
    output.textContent = '❌ ' + e.message;
  } finally {
    btn.disabled = false;
  }
}

async function doTimeline() {
  const topic = $('tl-input').value.trim();
  if (!topic) return;
  
  const btn = $('tl-btn');
  const output = $('tl-output');
  btn.disabled = true;
  output.innerHTML = '<li class="loading">Building timeline…</li>';
  
  try {
    const data = await post('/timeline', { topic });
    output.innerHTML = '';
    
    if (!data.timeline?.length) {
      output.innerHTML = '<li class="muted">No timeline events found</li>';
      return;
    }
    
    data.timeline.forEach(item => {
      const li = document.createElement('li');
      li.innerHTML = `
        <span class="date">${item.date || '—'}</span>
        <span class="event">${item.title}${item.source_url ? ` <a target="_blank" href="${item.source_url}">↗</a>` : ''}</span>
      `;
      output.appendChild(li);
    });
  } catch (e) {
    output.innerHTML = `<li class="error">❌ ${e.message}</li>`;
  } finally {
    btn.disabled = false;
  }
}

async function doEval() {
  const input = $('eval-input').value.trim();
  const mode = $('eval-mode').value;
  if (!input) return;
  
  const btn = $('eval-btn');
  const output = $('eval-output');
  btn.disabled = true;
  output.className = 'card loading';
  output.textContent = 'Calling /eval-hook…';
  
  try {
    const data = await post('/eval-hook', { input, mode });
    output.className = 'card';
    output.textContent = JSON.stringify(data, null, 2);
  } catch (e) {
    output.className = 'card error';
    output.textContent = '❌ ' + e.message;
  } finally {
    btn.disabled = false;
  }
}

// Event listeners
$('ask-btn').addEventListener('click', doAsk);
$('tl-btn').addEventListener('click', doTimeline);
$('eval-btn').addEventListener('click', doEval);

// Enter key support
$('ask-input').addEventListener('keydown', e => e.key === 'Enter' && doAsk());
$('tl-input').addEventListener('keydown', e => e.key === 'Enter' && doTimeline());
$('eval-input').addEventListener('keydown', e => e.key === 'Enter' && doEval());
