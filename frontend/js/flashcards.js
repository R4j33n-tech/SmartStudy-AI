document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, escapeHtml, initShell, showToast } = window.SmartStudy;
  const user = await initShell('flashcards');
  if (!user) return;

  let cards = [];
  let idx = 0;
  let flipped = false;

  const mats = await apiFetch('/api/materials');
  const matSel = document.getElementById('fc-material');
  mats.materials.forEach(m => {
    const o = document.createElement('option');
    o.value = m.id;
    o.textContent = `${m.title} (${m.subject})`;
    matSel.appendChild(o);
  });

  function renderDeck() {
    const wrap = document.getElementById('fc-stage-wrap');
    if (!cards.length) {
      wrap.innerHTML = '<div class="empty-state">No flashcards yet. Generate a deck from your study material!</div>';
      return;
    }
    if (idx >= cards.length) idx = 0;
    if (idx < 0) idx = cards.length - 1;
    const c = cards[idx];
    const badgeClass = c.status === 'understood' ? 'badge-success' : (c.status === 'revision' ? 'badge-warning' : '');

    wrap.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <span class="badge badge-purple">${escapeHtml(c.topic)}</span>
        <span class="badge ${badgeClass}">Card ${idx + 1} / ${cards.length} • ${escapeHtml(c.status)}</span>
      </div>
      <div class="flashcard-stage">
        <div id="fc-3d" class="flashcard-3d ${flipped ? 'flipped' : ''}">
          <div class="flashcard-face">
            <span class="badge" style="margin-bottom:14px;">QUESTION (Click to Flip)</span>
            <h3 style="font-size:1.18rem;line-height:1.45;">${escapeHtml(c.question)}</h3>
          </div>
          <div class="flashcard-face flashcard-back">
            <span class="badge badge-purple" style="margin-bottom:14px;">ANSWER</span>
            <p style="font-size:1.04rem;line-height:1.55;">${escapeHtml(c.answer)}</p>
          </div>
        </div>
      </div>
      <div style="display:flex;flex-wrap:wrap;justify-content:center;gap:10px;margin-top:16px;">
        <button id="fc-prev" class="btn btn-secondary btn-sm">← Previous</button>
        <button id="fc-flip" class="btn btn-secondary btn-sm">Flip Card</button>
        <button id="fc-next" class="btn btn-secondary btn-sm">Next →</button>
      </div>
      <div style="display:flex;flex-wrap:wrap;justify-content:center;gap:10px;margin-top:12px;">
        <button id="fc-understood" class="btn btn-primary btn-sm">✓ Mark Understood</button>
        <button id="fc-revision" class="btn btn-secondary btn-sm">↻ Mark for Revision</button>
        <button id="fc-delete" class="btn btn-danger btn-sm">Delete</button>
      </div>
    `;

    document.getElementById('fc-3d').addEventListener('click', () => { flipped = !flipped; renderDeck(); });
    document.getElementById('fc-flip').addEventListener('click', () => { flipped = !flipped; renderDeck(); });
    document.getElementById('fc-prev').addEventListener('click', () => { idx--; flipped = false; renderDeck(); });
    document.getElementById('fc-next').addEventListener('click', () => { idx++; flipped = false; renderDeck(); });
    document.getElementById('fc-understood').addEventListener('click', () => updateStatus(c.id, 'understood'));
    document.getElementById('fc-revision').addEventListener('click', () => updateStatus(c.id, 'revision'));
    document.getElementById('fc-delete').addEventListener('click', async () => {
      await apiFetch(`/api/flashcards/${c.id}`, { method: 'DELETE' });
      showToast('Flashcard removed.');
      await loadFlashcards(document.getElementById('fc-topic-filter').value);
    });
  }

  async function updateStatus(cardId, status) {
    const res = await apiFetch(`/api/flashcards/${cardId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    });
    cards[idx] = res.flashcard;
    showToast(status === 'understood' ? 'Marked as understood!' : 'Added to Smart Revision!');
    idx = (idx + 1) % cards.length;
    flipped = false;
    renderDeck();
  }

  async function loadFlashcards(topic = '') {
    const data = await apiFetch(`/api/flashcards${topic ? '?topic=' + encodeURIComponent(topic) : ''}`);
    cards = data.flashcards;
    const filter = document.getElementById('fc-topic-filter');
    const prevVal = filter.value;
    filter.innerHTML = '<option value="">All Topics</option>' +
      (data.topics || []).map(t => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`).join('');
    filter.value = prevVal;
    idx = 0;
    flipped = false;
    renderDeck();
  }

  document.getElementById('fc-topic-filter').addEventListener('change', (e) => loadFlashcards(e.target.value));
  document.getElementById('fc-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('fc-gen-btn');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Generating Flashcards...';
    try {
      await apiFetch('/api/flashcards/generate', {
        method: 'POST',
        body: JSON.stringify({
          material_id: matSel.value ? Number(matSel.value) : null,
          subject: document.getElementById('fc-subject').value.trim(),
          topic: document.getElementById('fc-topic').value.trim(),
          count: Number(document.getElementById('fc-count').value || 6),
          custom_text: document.getElementById('fc-text').value.trim(),
        }),
      });
      showToast('Flashcards generated!');
      await loadFlashcards();
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Generate Flashcards';
    }
  });

  await loadFlashcards();
});
