document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, escapeHtml, initShell, renderMarkdown, showToast } = window.SmartStudy;
  const user = await initShell('friends');
  if (!user) return;

  async function loadFriends() {
    const data = await apiFetch('/api/friends');
    document.getElementById('friend-count').textContent = data.friends.length;
    const incoming = document.getElementById('incoming-requests');
    incoming.innerHTML = data.incoming_requests.length
      ? data.incoming_requests.map(r => `
        <div class="card" style="padding:12px;display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div><strong>${escapeHtml(r.user.full_name)}</strong><div style="color:var(--text-secondary);font-size:0.82rem;">@${escapeHtml(r.user.username)}</div></div>
          <div style="display:flex;gap:6px;">
            <button class="btn btn-primary btn-sm request-action" data-id="${r.id}" data-action="accept">Accept</button>
            <button class="btn btn-secondary btn-sm request-action" data-id="${r.id}" data-action="decline">Decline</button>
          </div>
        </div>`).join('')
      : '<div class="empty-state">No incoming requests.</div>';

    const outgoing = document.getElementById('outgoing-requests');
    outgoing.innerHTML = data.outgoing_requests.length
      ? `<small style="color:var(--text-secondary);">Sent requests</small>${data.outgoing_requests.map(r => `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <span>@${escapeHtml(r.user.username)}</span>
          <button class="btn btn-secondary btn-sm request-action" data-id="${r.id}" data-action="cancel">Cancel</button>
        </div>`).join('')}`
      : '';

    const list = document.getElementById('friends-list');
    list.innerHTML = data.friends.length
      ? data.friends.map(friend => `
        <div class="card" style="padding:12px;display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <div><strong>${escapeHtml(friend.full_name)}</strong><div style="color:var(--text-secondary);font-size:0.82rem;">@${escapeHtml(friend.username)}</div></div>
          <button class="btn btn-secondary btn-sm remove-friend" data-id="${friend.id}">Remove</button>
        </div>`).join('')
      : '<div class="empty-state">No friends yet. Send a request using a student username.</div>';

    incoming.querySelectorAll('.request-action').forEach(button => button.addEventListener('click', async () => {
      await apiFetch(`/api/friends/requests/${button.dataset.id}`, {
        method: 'PATCH', body: JSON.stringify({ action: button.dataset.action }),
      });
      showToast(button.dataset.action === 'accept' ? 'Friend request accepted.' : 'Friend request updated.');
      await loadAll();
    }));
    outgoing.querySelectorAll('.request-action').forEach(button => button.addEventListener('click', async () => {
      await apiFetch(`/api/friends/requests/${button.dataset.id}`, {
        method: 'PATCH', body: JSON.stringify({ action: 'cancel' }),
      });
      await loadFriends();
    }));
    list.querySelectorAll('.remove-friend').forEach(button => button.addEventListener('click', async () => {
      await apiFetch(`/api/friends/${button.dataset.id}`, { method: 'DELETE' });
      showToast('Friend removed.');
      await loadAll();
    }));
  }

  async function loadShares() {
    const data = await apiFetch('/api/shares');
    const box = document.getElementById('shared-items');
    if (!data.shares.length) {
      box.innerHTML = '<div class="empty-state">No notes or reels have been shared with you yet.</div>';
      return;
    }
    box.innerHTML = data.shares.map(share => {
      const item = share.item;
      const body = share.item_type === 'note'
        ? `<div style="max-height:320px;overflow-y:auto;">${renderMarkdown(item.content)}</div>`
        : (item.video_url.match(/^https:\/\/www\.youtube\.com\/embed\/[A-Za-z0-9_-]{11}$/)
          ? `<iframe title="${escapeHtml(item.title)}" src="${escapeHtml(item.video_url)}" style="width:100%;aspect-ratio:9/16;border:0;border-radius:12px;" allow="encrypted-media; picture-in-picture" allowfullscreen loading="lazy"></iframe>`
          : `<video src="${escapeHtml(item.video_url)}" poster="${escapeHtml(item.thumbnail_url)}" controls playsinline style="width:100%;max-height:420px;border-radius:12px;background:#02040a;"></video>`);
      return `
        <article class="card" style="padding:14px;">
          <div style="font-size:0.8rem;color:var(--text-secondary);margin-bottom:6px;">From @${escapeHtml(share.sender.username)} · ${share.item_type === 'note' ? 'Shared note' : 'Shared reel'}</div>
          <h3 style="margin-bottom:8px;">${escapeHtml(item.title)}</h3>
          ${share.item_type === 'note' ? `<small style="color:var(--cyan);">${escapeHtml(item.subject)} · ${escapeHtml(item.language)}</small>` : ''}
          ${body}
        </article>`;
    }).join('');
  }

  async function loadAll() {
    try {
      await Promise.all([loadFriends(), loadShares()]);
    } catch (err) {
      showToast(err.message, 'error');
    }
  }

  document.getElementById('friend-request-form').addEventListener('submit', async event => {
    event.preventDefault();
    const input = document.getElementById('friend-username');
    try {
      const result = await apiFetch('/api/friends/requests', {
        method: 'POST', body: JSON.stringify({ username: input.value.trim() }),
      });
      showToast(result.message);
      input.value = '';
      await loadFriends();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  await loadAll();
});
