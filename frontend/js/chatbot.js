document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, escapeHtml, initShell, renderMarkdown, showToast } = window.SmartStudy;
  const user = await initShell('chatbot');
  if (!user) return;

  const params = new URLSearchParams(window.location.search);
  const preMat = params.get('material_id');
  const preTopic = params.get('topic');

  document.getElementById('chat-language').value = user.preferred_language || 'English';
  if (preTopic) document.getElementById('exp-concept').value = preTopic;

  const mats = await apiFetch('/api/materials');
  const matSel = document.getElementById('chat-material');
  mats.materials.forEach(m => {
    const o = document.createElement('option');
    o.value = m.id;
    o.textContent = `📄 ${m.title} (${m.subject})`;
    if (String(m.id) === String(preMat)) o.selected = true;
    matSel.appendChild(o);
  });

  const msgBox = document.getElementById('chat-messages');

  function appendBubble(m) {
    const div = document.createElement('div');
    div.className = `chat-bubble ${m.role}`;
    if (m.role === 'assistant') {
      const badge = m.grounded_in_material
        ? '<span class="badge badge-success" style="margin-bottom:6px;">✓ Grounded in Uploaded Material</span>'
        : '<span class="badge badge-purple" style="margin-bottom:6px;">General Study Guidance</span>';
      div.innerHTML = `${badge}${renderMarkdown(m.message)}`;
    } else {
      div.textContent = m.message;
    }
    msgBox.appendChild(div);
    msgBox.scrollTop = msgBox.scrollHeight;
  }

  async function loadHistory() {
    const data = await apiFetch('/api/chat/history');
    msgBox.innerHTML = '';
    if (!data.messages.length) {
      msgBox.innerHTML = '<div class="empty-state">Select a PDF above and ask any question! I prioritize your uploaded study material first.</div>';
      return;
    }
    data.messages.forEach(appendBubble);
  }

  async function sendQuestion(text) {
    const btn = document.getElementById('chat-send-btn');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span>';
    if (msgBox.querySelector('.empty-state')) msgBox.innerHTML = '';
    appendBubble({ role: 'user', message: text });

    try {
      const res = await apiFetch('/api/chat/ask', {
        method: 'POST',
        body: JSON.stringify({
          message: text,
          material_id: matSel.value ? Number(matSel.value) : null,
          language: document.getElementById('chat-language').value,
        }),
      });
      appendBubble(res.assistant_message);
      const fuWrap = document.getElementById('follow-ups');
      fuWrap.innerHTML = (res.follow_up_questions || []).map(q =>
        `<button type="button" class="btn btn-secondary btn-sm fu-btn">${escapeHtml(q)}</button>`
      ).join('');
      fuWrap.querySelectorAll('.fu-btn').forEach(b => {
        b.addEventListener('click', () => sendQuestion(b.textContent));
      });
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Send';
    }
  }

  document.getElementById('chat-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const input = document.getElementById('chat-input');
    const text = input.value.trim();
    if (!text) return;
    input.value = '';
    await sendQuestion(text);
  });

  document.getElementById('clear-chat-btn').addEventListener('click', async () => {
    await apiFetch('/api/chat/history', { method: 'DELETE' });
    document.getElementById('follow-ups').innerHTML = '';
    await loadHistory();
  });

  document.getElementById('explain-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('exp-btn');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Explaining...';
    try {
      const res = await apiFetch('/api/explain', {
        method: 'POST',
        body: JSON.stringify({
          concept: document.getElementById('exp-concept').value.trim(),
          language: document.getElementById('exp-language').value,
          material_id: matSel.value ? Number(matSel.value) : null,
        }),
      });
      document.getElementById('explain-output').innerHTML = `
        <div style="padding:14px;border-radius:12px;background:rgba(255,255,255,0.03);border:1px solid var(--border-glow);">
          ${renderMarkdown(res.explanation)}
        </div>
      `;
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Explain Clearly';
    }
  });

  await loadHistory();
});
