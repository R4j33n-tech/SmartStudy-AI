document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, escapeHtml, initShell, showToast } = window.SmartStudy;
  const user = await initShell('creator');
  if (!user) return;

  async function initCreatorView() {
    if (user.role === 'student' && !user.has_creator_profile) {
      document.getElementById('activate-creator-banner').style.display = 'block';
      document.getElementById('creator-workspace').style.display = 'none';
      return;
    }
    document.getElementById('activate-creator-banner').style.display = 'none';
    document.getElementById('creator-workspace').style.display = 'block';

    const cats = await apiFetch('/api/reels/categories');
    const catSel = document.getElementById('r-cat');
    catSel.innerHTML = cats.categories.map(c => `<option value="${c.id}">${escapeHtml(c.name)}</option>`).join('');
    await loadCreatorReels();
  }

  document.getElementById('activate-creator-btn').addEventListener('click', async () => {
    await apiFetch('/api/auth/profile', {
      method: 'PUT',
      body: JSON.stringify({ become_creator: true }),
    });
    user.has_creator_profile = true;
    user.role = 'creator';
    showToast('Creator Studio activated!');
    initCreatorView();
  });

  async function loadCreatorReels() {
    const data = await apiFetch('/api/creator/dashboard');
    document.getElementById('creator-stats-badge').textContent = `${data.creator.total_views} total views`;
    const list = document.getElementById('creator-reels-list');
    if (!data.reels.length) {
      list.innerHTML = '<div class="empty-state">You have not uploaded any educational reels yet.</div>';
      return;
    }
    list.innerHTML = data.reels.map(r => `
      <div style="padding:14px;border-radius:12px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
        <div style="display:flex;justify-content:space-between;align-items:start;gap:8px;">
          <div>
            <strong>${escapeHtml(r.title)}</strong>
            <div style="font-size:0.78rem;color:var(--text-secondary);">
              ${escapeHtml(r.category?.name || '')} • ${r.views_count} views • ${r.likes_count} likes • ${r.saves_count} saves
            </div>
          </div>
          <span class="badge ${r.is_published ? 'badge-success' : 'badge-warning'}">${r.is_published ? 'Published' : 'Unpublished'}</span>
        </div>
        <div style="display:flex;gap:8px;margin-top:10px;">
          <button class="btn btn-secondary btn-sm toggle-pub-btn" data-id="${r.id}" data-pub="${r.is_published}">
            ${r.is_published ? 'Unpublish' : 'Publish'}
          </button>
          <button class="btn btn-danger btn-sm del-reel-btn" data-id="${r.id}">Delete</button>
        </div>
      </div>
    `).join('');

    list.querySelectorAll('.toggle-pub-btn').forEach(b => b.addEventListener('click', async () => {
      await apiFetch(`/api/reels/${b.dataset.id}/publish`, {
        method: 'PATCH',
        body: JSON.stringify({ is_published: b.dataset.pub !== 'true' }),
      });
      loadCreatorReels();
    }));

    list.querySelectorAll('.del-reel-btn').forEach(b => b.addEventListener('click', async () => {
      if (!confirm('Delete this reel?')) return;
      await apiFetch(`/api/reels/${b.dataset.id}`, { method: 'DELETE' });
      showToast('Reel deleted.');
      loadCreatorReels();
    }));
  }

  document.getElementById('reel-upload-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('r-submit-btn');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Uploading Reel...';
    try {
      const fd = new FormData();
      fd.append('title', document.getElementById('r-title').value.trim());
      fd.append('category_id', document.getElementById('r-cat').value);
      fd.append('difficulty', document.getElementById('r-diff').value);
      fd.append('description', document.getElementById('r-desc').value.trim());
      fd.append('hashtags', document.getElementById('r-tags').value.trim());
      fd.append('language', document.getElementById('r-lang').value);
      fd.append('captions_text', document.getElementById('r-captions').value.trim());
      fd.append('video', document.getElementById('r-video').files[0]);
      const thumb = document.getElementById('r-thumb').files[0];
      if (thumb) fd.append('thumbnail', thumb);

      const qq = document.getElementById('rq-q').value.trim();
      if (qq) {
        fd.append('quiz_questions_json', JSON.stringify([{
          question_text: qq,
          option_a: document.getElementById('rq-a').value.trim() || 'Option A',
          option_b: document.getElementById('rq-b').value.trim() || 'Option B',
          option_c: document.getElementById('rq-c').value.trim() || 'Option C',
          option_d: document.getElementById('rq-d').value.trim() || 'Option D',
          correct_option: document.getElementById('rq-ans').value,
          explanation: document.getElementById('rq-exp').value.trim(),
        }]));
      }

      await apiFetch('/api/reels/upload', { method: 'POST', body: fd });
      showToast('Educational reel published!');
      document.getElementById('reel-upload-form').reset();
      await loadCreatorReels();
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Publish Educational Reel';
    }
  });

  await initCreatorView();
});
