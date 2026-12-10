document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, escapeHtml, initShell, showToast } = window.SmartStudy;
  const user = await initShell('planner');
  if (!user) return;

  // Default exam date 14 days from today
  const defDate = new Date(Date.now() + 14 * 86400000).toISOString().split('T')[0];
  document.getElementById('pl-exam-date').value = defDate;

  async function loadPlans() {
    const data = await apiFetch('/api/planner');
    const filter = document.getElementById('task-filter').value;
    const container = document.getElementById('plans-container');
    if (!data.plans.length) {
      container.innerHTML = '<div class="empty-state">No study plans yet. Generate your personalized timetable above!</div>';
      return;
    }

    container.innerHTML = data.plans.map(plan => {
      const tasks = (plan.tasks || []).filter(t => {
        if (filter === 'pending') return !t.is_completed;
        if (filter === 'completed') return t.is_completed;
        return true;
      });
      return `
        <div style="padding:16px;border-radius:14px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:12px;">
            <div>
              <strong style="font-size:1.05rem;">${escapeHtml(plan.title)}</strong>
              <div style="font-size:0.8rem;color:var(--text-secondary);">Exam: ${escapeHtml(plan.exam_date)} • ${plan.daily_hours}h/day • ${escapeHtml(plan.availability_notes)}</div>
            </div>
            <button class="btn btn-danger btn-sm del-plan-btn" data-id="${plan.id}">Delete Plan</button>
          </div>
          <div style="display:grid;gap:8px;max-height:360px;overflow-y:auto;">
            ${tasks.map(t => `
              <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 12px;border-radius:10px;background:rgba(214,209,180,0.22);border:1px solid var(--border);">
                <label style="display:flex;align-items:center;gap:10px;cursor:pointer;flex:1;">
                  <input type="checkbox" class="toggle-task-cb" data-id="${t.id}" ${t.is_completed ? 'checked' : ''}>
                  <div style="${t.is_completed ? 'text-decoration:line-through;opacity:0.6;' : ''}">
                    <strong style="font-size:0.9rem;">${escapeHtml(t.topic)}</strong>
                    <div style="font-size:0.78rem;color:var(--text-secondary);">${escapeHtml(t.subject)} • ${escapeHtml(t.task_date)} • ${escapeHtml(t.time_slot)} (${t.duration_minutes}m)</div>
                  </div>
                </label>
                <div style="display:flex;align-items:center;gap:6px;">
                  <span class="badge badge-purple">${escapeHtml(t.task_type)}</span>
                  <button class="btn btn-secondary btn-sm edit-task-btn"
                    data-id="${t.id}" data-topic="${escapeHtml(t.topic)}" data-date="${escapeHtml(t.task_date)}"
                    data-mins="${t.duration_minutes}" data-slot="${escapeHtml(t.time_slot)}">Edit</button>
                </div>
              </div>
            `).join('') || '<div class="empty-state">No tasks match this filter.</div>'}
          </div>
        </div>
      `;
    }).join('');

    container.querySelectorAll('.toggle-task-cb').forEach(cb => {
      cb.addEventListener('change', async () => {
        await apiFetch(`/api/planner/tasks/${cb.dataset.id}/toggle`, {
          method: 'PATCH',
          body: JSON.stringify({ is_completed: cb.checked }),
        });
        showToast(cb.checked ? 'Task completed! Progress recorded.' : 'Task marked pending.');
        loadPlans();
      });
    });

    container.querySelectorAll('.edit-task-btn').forEach(b => {
      b.addEventListener('click', () => {
        document.getElementById('et-id').value = b.dataset.id;
        document.getElementById('et-topic').value = b.dataset.topic;
        document.getElementById('et-date').value = b.dataset.date;
        document.getElementById('et-mins').value = b.dataset.mins;
        document.getElementById('et-slot').value = b.dataset.slot;
        document.getElementById('edit-task-modal').classList.add('open');
      });
    });

    container.querySelectorAll('.del-plan-btn').forEach(b => {
      b.addEventListener('click', async () => {
        if (!confirm('Delete this study plan?')) return;
        await apiFetch(`/api/planner/${b.dataset.id}`, { method: 'DELETE' });
        showToast('Plan deleted.');
        loadPlans();
      });
    });
  }

  async function loadRevisions() {
    const data = await apiFetch('/api/revisions');
    const list = document.getElementById('revisions-list');
    if (!data.revisions.length) {
      list.innerHTML = '<div class="empty-state">No topics queued for revision yet.</div>';
      return;
    }
    list.innerHTML = data.revisions.map(r => `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:10px 12px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
        <div>
          <strong style="font-size:0.9rem;">${escapeHtml(r.topic)}</strong>
          <div style="font-size:0.78rem;color:var(--text-secondary);">
            ${escapeHtml(r.subject)} • Priority: ${escapeHtml(r.priority)} • Mastery: ${r.mastery_score}%
          </div>
        </div>
        <div style="display:flex;gap:6px;align-items:center;">
          <select class="form-control rev-status-sel" data-id="${r.id}" style="padding:5px 8px;font-size:0.78rem;">
            <option value="pending" ${r.status === 'pending' ? 'selected' : ''}>Pending</option>
            <option value="in_progress" ${r.status === 'in_progress' ? 'selected' : ''}>Revising</option>
            <option value="completed" ${r.status === 'completed' ? 'selected' : ''}>Completed</option>
          </select>
          <button class="btn btn-danger btn-sm del-rev-btn" data-id="${r.id}">×</button>
        </div>
      </div>
    `).join('');

    list.querySelectorAll('.rev-status-sel').forEach(sel => {
      sel.addEventListener('change', async () => {
        await apiFetch(`/api/revisions/${sel.dataset.id}`, {
          method: 'PATCH',
          body: JSON.stringify({ status: sel.value }),
        });
        showToast('Revision status updated.');
        loadRevisions();
      });
    });

    list.querySelectorAll('.del-rev-btn').forEach(b => {
      b.addEventListener('click', async () => {
        await apiFetch(`/api/revisions/${b.dataset.id}`, { method: 'DELETE' });
        loadRevisions();
      });
    });
  }

  document.getElementById('plan-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await apiFetch('/api/planner/generate', {
        method: 'POST',
        body: JSON.stringify({
          title: document.getElementById('pl-title').value.trim(),
          exam_date: document.getElementById('pl-exam-date').value,
          daily_hours: Number(document.getElementById('pl-hours').value),
          subjects: document.getElementById('pl-subjects').value,
          topics: document.getElementById('pl-topics').value,
          availability_notes: document.getElementById('pl-avail').value.trim(),
        }),
      });
      showToast('Personalized study plan generated!');
      await loadPlans();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  document.getElementById('rev-add-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await apiFetch('/api/revisions', {
        method: 'POST',
        body: JSON.stringify({
          subject: document.getElementById('rev-subject').value.trim(),
          topic: document.getElementById('rev-topic').value.trim(),
          priority: document.getElementById('rev-priority').value,
        }),
      });
      document.getElementById('rev-add-form').reset();
      showToast('Saved for revision!');
      await loadRevisions();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  document.getElementById('close-task-modal').addEventListener('click', () => {
    document.getElementById('edit-task-modal').classList.remove('open');
  });
  document.getElementById('edit-task-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    await apiFetch(`/api/planner/tasks/${document.getElementById('et-id').value}`, {
      method: 'PUT',
      body: JSON.stringify({
        topic: document.getElementById('et-topic').value.trim(),
        task_date: document.getElementById('et-date').value,
        duration_minutes: Number(document.getElementById('et-mins').value),
        time_slot: document.getElementById('et-slot').value.trim(),
      }),
    });
    document.getElementById('edit-task-modal').classList.remove('open');
    showToast('Task updated!');
    loadPlans();
  });

  document.getElementById('task-filter').addEventListener('change', loadPlans);
  await Promise.all([loadPlans(), loadRevisions()]);
});
