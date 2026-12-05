document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, escapeHtml, initShell, showToast } = window.SmartStudy;
  const user = await initShell('dashboard');
  if (!user) return;

  document.getElementById('welcome-heading').textContent = `Welcome back, ${user.full_name}!`;
  document.getElementById('profile-meta').textContent =
    `${user.education_level || 'Student'} • Preferred Language: ${user.preferred_language || 'English'}`;

  try {
    const data = await apiFetch('/api/progress');
    const s = data.summary;

    document.getElementById('stat-materials').textContent = s.total_materials;
    document.getElementById('stat-notes').textContent = s.notes_generated;
    document.getElementById('stat-quizzes').textContent = s.quizzes_completed;
    document.getElementById('stat-avg-score').textContent = `Avg score: ${s.average_quiz_score}%`;
    document.getElementById('stat-streak').textContent = `${s.study_streak} days`;
    document.getElementById('stat-goal-hint').textContent = `Daily goal: ${s.daily_goal_mins}m`;

    const pct = Math.min(100, Math.round((s.today_study_minutes / Math.max(1, s.daily_goal_mins)) * 100));
    document.getElementById('daily-goal-text').textContent = `${s.today_study_minutes} / ${s.daily_goal_mins} mins (${pct}%)`;
    document.getElementById('daily-goal-bar').style.width = `${pct}%`;

    // Recommended topics
    const recWrap = document.getElementById('recommended-topics');
    recWrap.innerHTML = (data.recommended_topics || []).map(t =>
      `<a href="/chatbot.html?topic=${encodeURIComponent(t)}" class="badge">${escapeHtml(t)}</a>`
    ).join('');

    // Upcoming tasks
    const tasksWrap = document.getElementById('upcoming-tasks-list');
    if (!data.upcoming_tasks.length) {
      tasksWrap.innerHTML = '<div class="empty-state">No pending tasks. Create a personalized plan in the Study Planner!</div>';
    } else {
      tasksWrap.innerHTML = data.upcoming_tasks.map(t => `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 12px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
          <div>
            <strong style="font-size:0.9rem;">${escapeHtml(t.topic)}</strong>
            <div style="font-size:0.78rem;color:var(--text-secondary);">${escapeHtml(t.subject)} • ${escapeHtml(t.task_date)} • ${t.duration_minutes} mins</div>
          </div>
          <span class="badge badge-purple">${escapeHtml(t.task_type)}</span>
        </div>
      `).join('');
    }

    // Recent activities
    const actWrap = document.getElementById('recent-activities-list');
    if (!data.recent_activities.length) {
      actWrap.innerHTML = '<div class="empty-state">Upload a PDF or generate your first smart note to see activity here.</div>';
    } else {
      actWrap.innerHTML = data.recent_activities.map(a => `
        <div style="padding:10px 12px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
          <strong style="font-size:0.9rem;">${escapeHtml(a.title)}</strong>
          <div style="font-size:0.78rem;color:var(--text-secondary);">${escapeHtml(a.subtitle)}</div>
        </div>
      `).join('');
    }

    // Weekly Chart
    const ctx = document.getElementById('dashWeeklyChart');
    if (ctx && window.Chart) {
      new Chart(ctx, {
        type: 'bar',
        data: {
          labels: data.weekly_chart.map(d => d.label),
          datasets: [{
            label: 'Study Minutes',
            data: data.weekly_chart.map(d => d.study_minutes),
            backgroundColor: 'rgba(34, 211, 238, 0.55)',
            borderColor: '#22d3ee',
            borderWidth: 1.5,
            borderRadius: 6,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: '#cbd5e1' } } },
          scales: {
            x: { ticks: { color: '#94a3b8' }, grid: { display: false } },
            y: { beginAtZero: true, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(148,163,184,0.1)' } },
          },
        },
      });
    }
  } catch (err) {
    showToast(err.message, 'error');
  }
});
