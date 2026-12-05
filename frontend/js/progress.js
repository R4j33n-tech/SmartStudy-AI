document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, escapeHtml, initShell, showToast } = window.SmartStudy;
  const user = await initShell('progress');
  if (!user) return;

  try {
    const data = await apiFetch('/api/progress');
    const s = data.summary;

    document.getElementById('p-topics').textContent = s.topics_completed;
    document.getElementById('p-tasks').textContent = `${s.completed_tasks} / ${s.total_tasks}`;
    document.getElementById('p-revisions').textContent = `${s.revision_completed} / ${s.revision_total}`;
    document.getElementById('p-streak').textContent = `${s.study_streak} days`;

    new Chart(document.getElementById('weeklyActivityChart'), {
      type: 'bar',
      data: {
        labels: data.weekly_chart.map(d => d.label),
        datasets: [
          {
            label: 'Study Minutes',
            data: data.weekly_chart.map(d => d.study_minutes),
            backgroundColor: 'rgba(124, 58, 237, 0.65)',
            borderRadius: 6,
          },
          {
            label: 'Tasks Completed',
            data: data.weekly_chart.map(d => d.tasks_completed * 15),
            backgroundColor: 'rgba(34, 211, 238, 0.55)',
            borderRadius: 6,
          },
        ],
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

    const qHist = data.quiz_score_history || [];
    new Chart(document.getElementById('quizTrendChart'), {
      type: 'line',
      data: {
        labels: qHist.length ? qHist.map(q => q.date) : ['No Quizzes Yet'],
        datasets: [{
          label: 'Quiz Score (%)',
          data: qHist.length ? qHist.map(q => q.percentage) : [0],
          borderColor: '#22d3ee',
          backgroundColor: 'rgba(34, 211, 238, 0.18)',
          fill: true,
          tension: 0.35,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: '#cbd5e1' } } },
        scales: {
          x: { ticks: { color: '#94a3b8' } },
          y: { min: 0, max: 100, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(148,163,184,0.1)' } },
        },
      },
    });

    const subjPerf = data.weak_analysis?.subject_performance || [];
    new Chart(document.getElementById('subjectChart'), {
      type: 'bar',
      data: {
        labels: subjPerf.length ? subjPerf.map(sp => sp.subject) : ['No Subject Data'],
        datasets: [{
          label: 'Accuracy (%)',
          data: subjPerf.length ? subjPerf.map(sp => sp.accuracy) : [0],
          backgroundColor: subjPerf.map(sp => sp.accuracy >= 80 ? '#10b981' : (sp.accuracy >= 60 ? '#f59e0b' : '#7c3aed')),
          borderRadius: 6,
        }],
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: '#cbd5e1' } } },
        scales: {
          x: { min: 0, max: 100, ticks: { color: '#94a3b8' }, grid: { color: 'rgba(148,163,184,0.1)' } },
          y: { ticks: { color: '#94a3b8' } },
        },
      },
    });

    const sumBox = document.getElementById('subjects-summary');
    if (!subjPerf.length) {
      sumBox.innerHTML = '<div class="empty-state">Complete a quiz to view subject mastery strengths and focus areas.</div>';
    } else {
      sumBox.innerHTML = subjPerf.map(sp => `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:12px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
          <div>
            <strong>${escapeHtml(sp.subject)}</strong>
            <div style="font-size:0.8rem;color:var(--text-secondary);">${sp.attempts} quiz attempt(s)</div>
          </div>
          <span class="badge ${sp.accuracy >= 80 ? 'badge-success' : (sp.accuracy >= 60 ? 'badge-warning' : 'badge-purple')}">
            ${escapeHtml(sp.status)} • ${sp.accuracy}%
          </span>
        </div>
      `).join('');
    }
  } catch (err) {
    showToast(err.message, 'error');
  }
});
