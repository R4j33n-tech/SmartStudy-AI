document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, escapeHtml, initShell, renderMarkdown, showToast } = window.SmartStudy;
  const user = await initShell('notes');
  if (!user) return;

  const friendData = await apiFetch('/api/friends').catch(() => ({ friends: [] }));
  const friendSelect = document.getElementById('share-note-friend');
  friendSelect.innerHTML = (friendData.friends || []).map(friend =>
    `<option value="${friend.id}">${escapeHtml(friend.full_name)} (@${escapeHtml(friend.username)})</option>`
  ).join('');

  const params = new URLSearchParams(window.location.search);
  const preselectedMat = params.get('material_id');
  document.getElementById('note-language').value = user.preferred_language || 'English';

  const mats = await apiFetch('/api/materials');
  const matSelect = document.getElementById('note-material');
  mats.materials.forEach(m => {
    const opt = document.createElement('option');
    opt.value = m.id;
    opt.textContent = `${m.title} (${m.subject})`;
    if (String(m.id) === String(preselectedMat)) opt.selected = true;
    matSelect.appendChild(opt);
  });

  document.getElementById('notes-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('gen-notes-btn');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Generating AI Notes...';
    try {
      const matId = matSelect.value ? Number(matSelect.value) : null;
      await apiFetch('/api/notes/generate', {
        method: 'POST',
        body: JSON.stringify({
          material_id: matId,
          note_type: document.getElementById('note-type').value,
          language: document.getElementById('note-language').value,
          subject: document.getElementById('note-subject').value.trim(),
          topic: document.getElementById('note-topic').value.trim(),
          custom_text: document.getElementById('note-custom-text').value.trim(),
          youtube_url: document.getElementById('note-youtube-url').value.trim(),
        }),
      });
      showToast('Smart notes generated & saved!');
      document.getElementById('note-youtube-url').value = '';
      await loadNotes(document.getElementById('notes-search').value);
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Generate Smart Notes';
    }
  });

  async function loadNotes(q = '') {
    const data = await apiFetch(`/api/notes${q ? '?q=' + encodeURIComponent(q) : ''}`);
    const list = document.getElementById('notes-list');
    if (!data.notes.length) {
      list.innerHTML = '<div class="empty-state">No saved notes yet. Generate your first set on the left!</div>';
      return;
    }
    list.innerHTML = data.notes.map(n => `
      <div class="card" style="background:rgba(255,255,255,0.03);padding:16px;">
        <div style="display:flex;justify-content:space-between;align-items:start;gap:8px;margin-bottom:8px;">
          <div>
            <strong>${escapeHtml(n.title)}</strong>
            <div style="font-size:0.78rem;color:var(--text-secondary);">
              ${escapeHtml(n.subject)} • ${escapeHtml(n.note_type.replace(/_/g, ' '))} • ${escapeHtml(n.language)}
            </div>
          </div>
          <span class="badge badge-purple">${escapeHtml(n.note_type.replace(/_/g, ' '))}</span>
        </div>
        <div style="max-height:190px;overflow-y:auto;padding:10px;border-radius:10px;background:rgba(214,209,180,0.22);margin-bottom:10px;">
          ${renderMarkdown(n.content)}
        </div>
        <div style="display:flex;flex-wrap:wrap;gap:6px;">
          <button class="btn btn-secondary btn-sm copy-note-btn" data-id="${n.id}">Copy</button>
          <button class="btn btn-secondary btn-sm dl-note-btn" data-id="${n.id}">Download .md</button>
          <button class="btn btn-secondary btn-sm share-note-btn" data-id="${n.id}">Share</button>
          <button class="btn btn-secondary btn-sm edit-note-btn" data-id="${n.id}">Edit</button>
          <button class="btn btn-danger btn-sm del-note-btn" data-id="${n.id}">Delete</button>
        </div>
      </div>
    `).join('');

    const byId = Object.fromEntries(data.notes.map(n => [String(n.id), n]));
    list.querySelectorAll('.copy-note-btn').forEach(b => b.addEventListener('click', async () => {
      await navigator.clipboard.writeText(byId[b.dataset.id].content);
      showToast('Copied note to clipboard!');
    }));
    list.querySelectorAll('.dl-note-btn').forEach(b => b.addEventListener('click', () => {
      const note = byId[b.dataset.id];
      const blob = new Blob([`# ${note.title}\n\n${note.content}`], { type: 'text/markdown' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `${note.title.replace(/[^a-z0-9_-]+/gi, '_')}.md`;
      a.click();
    }));
    list.querySelectorAll('.share-note-btn').forEach(b => b.addEventListener('click', () => {
      if (!friendSelect.options.length) {
        showToast('Add and accept a friend before sharing notes.', 'error');
        return;
      }
      document.getElementById('share-note-id').value = b.dataset.id;
      document.getElementById('share-note-modal').classList.add('open');
    }));
    list.querySelectorAll('.edit-note-btn').forEach(b => b.addEventListener('click', () => {
      const note = byId[b.dataset.id];
      document.getElementById('edit-note-id').value = note.id;
      document.getElementById('edit-note-title').value = note.title;
      document.getElementById('edit-note-content').value = note.content;
      document.getElementById('edit-note-modal').classList.add('open');
    }));
    list.querySelectorAll('.del-note-btn').forEach(b => b.addEventListener('click', async () => {
      await apiFetch(`/api/notes/${b.dataset.id}`, { method: 'DELETE' });
      showToast('Note deleted.');
      loadNotes(document.getElementById('notes-search').value);
    }));
  }

  document.getElementById('close-edit-note').addEventListener('click', () => {
    document.getElementById('edit-note-modal').classList.remove('open');
  });
  document.getElementById('close-share-note').addEventListener('click', () => {
    document.getElementById('share-note-modal').classList.remove('open');
  });
  document.getElementById('share-note-form').addEventListener('submit', async event => {
    event.preventDefault();
    try {
      const result = await apiFetch('/api/shares', {
        method: 'POST',
        body: JSON.stringify({
          recipient_id: Number(friendSelect.value),
          item_type: 'note',
          item_id: Number(document.getElementById('share-note-id').value),
        }),
      });
      document.getElementById('share-note-modal').classList.remove('open');
      showToast(result.message);
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
  document.getElementById('edit-note-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = document.getElementById('edit-note-id').value;
    await apiFetch(`/api/notes/${id}`, {
      method: 'PUT',
      body: JSON.stringify({
        title: document.getElementById('edit-note-title').value.trim(),
        content: document.getElementById('edit-note-content').value,
      }),
    });
    document.getElementById('edit-note-modal').classList.remove('open');
    showToast('Note updated!');
    loadNotes(document.getElementById('notes-search').value);
  });

  document.getElementById('notes-search').addEventListener('input', (e) => loadNotes(e.target.value));
  await loadNotes();
});
