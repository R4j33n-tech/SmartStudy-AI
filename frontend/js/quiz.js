document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, escapeHtml, initShell, showToast } = window.SmartStudy;
  const user = await initShell('quiz');
  if (!user) return;

  const params = new URLSearchParams(window.location.search);
  const preMat = params.get('material_id');
  const mats = await apiFetch('/api/materials');
  const matSel = document.getElementById('qz-material');
  mats.materials.forEach(m => {
    const o = document.createElement('option');
    o.value = m.id;
    o.textContent = `${m.title} (${m.subject})`;
    if (String(m.id) === String(preMat)) o.selected = true;
    matSel.appendChild(o);
  });

  let timerInterval = null;
  let elapsedSeconds = 0;

  function stopTimer() {
    if (timerInterval) clearInterval(timerInterval);
    timerInterval = null;
  }

  function startTimer(limitSeconds) {
    stopTimer();
    elapsedSeconds = 0;
    const badge = document.getElementById('quiz-timer');
    const tick = () => {
      const rem = Math.max(0, limitSeconds - elapsedSeconds);
      const mins = String(Math.floor(rem / 60)).padStart(2, '0');
      const secs = String(rem % 60).padStart(2, '0');
      badge.textContent = `Time Left: ${mins}:${secs}`;
      if (rem === 0) {
        stopTimer();
        document.getElementById('submit-quiz-btn')?.click();
      }
      elapsedSeconds++;
    };
    tick();
    timerInterval = setInterval(tick, 1000);
  }

  function renderQuiz(quiz) {
    const arena = document.getElementById('quiz-arena');
    if (!quiz || !quiz.questions || !quiz.questions.length) {
      arena.innerHTML = '<div class="empty-state">No questions in this quiz.</div>';
      return;
    }
    startTimer(quiz.time_limit_seconds || 300);

    arena.innerHTML = `
      <div style="margin-bottom:14px;">
        <strong>${escapeHtml(quiz.title)}</strong>
        <span class="badge badge-purple" style="margin-left:8px;">${escapeHtml(quiz.difficulty)}</span>
      </div>
      <form id="quiz-attempt-form" style="display:grid;gap:14px;max-height:460px;overflow-y:auto;padding-right:4px;">
        ${quiz.questions.map((q, i) => `
          <div style="padding:14px;border-radius:12px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
            <p style="font-weight:700;margin-bottom:10px;">Q${i + 1}. ${escapeHtml(q.question_text)}</p>
            <div style="display:grid;gap:6px;">
              ${['A', 'B', 'C', 'D'].map(opt => `
                <label style="display:flex;align-items:center;gap:8px;cursor:pointer;font-size:0.9rem;padding:6px 8px;border-radius:8px;background:rgba(214,209,180,0.24);">
                  <input type="radio" name="q_${q.id}" value="${opt}">
                  <span><strong>${opt}.</strong> ${escapeHtml(q.options[opt])}</span>
                </label>
              `).join('')}
            </div>
          </div>
        `).join('')}
        <button type="submit" id="submit-quiz-btn" class="btn btn-primary">Submit Quiz</button>
      </form>
    `;

    document.getElementById('quiz-attempt-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      stopTimer();
      const answers = {};
      quiz.questions.forEach(q => {
        const checked = document.querySelector(`input[name="q_${q.id}"]:checked`);
        if (checked) answers[String(q.id)] = checked.value;
      });
      try {
        const result = await apiFetch(`/api/quizzes/${quiz.id}/submit`, {
          method: 'POST',
          body: JSON.stringify({ answers, time_taken_seconds: elapsedSeconds }),
        });
        renderQuizResult(quiz, result);
        await Promise.all([loadHistory(), loadWeakTopics()]);
      } catch (err) {
        showToast(err.message, 'error');
      }
    });
  }

  function renderQuizResult(quiz, result) {
    const att = result.attempt;
    const arena = document.getElementById('quiz-arena');
    arena.innerHTML = `
      <div style="padding:16px;border-radius:14px;background:var(--grad-soft);border:1px solid var(--border-glow);margin-bottom:14px;">
        <h3 style="font-size:1.3rem;">Score: ${att.score} / ${att.total_questions} (${att.percentage}%)</h3>
        <p style="font-size:0.86rem;color:var(--text-secondary);">Completed in ${att.time_taken_seconds}s</p>
        <button id="retake-quiz-btn" class="btn btn-secondary btn-sm" style="margin-top:10px;">Retake Quiz</button>
      </div>
      <div style="display:grid;gap:10px;max-height:360px;overflow-y:auto;">
        ${result.graded_answers.map((g, i) => `
          <div style="padding:12px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid ${g.is_correct ? 'rgba(16,185,129,0.4)' : 'rgba(244,63,94,0.4)'};">
            <div style="display:flex;justify-content:space-between;gap:8px;">
              <strong style="font-size:0.88rem;">Q${i + 1}. ${escapeHtml(g.question_text)}</strong>
              <span class="badge ${g.is_correct ? 'badge-success' : 'badge-danger'}">${g.is_correct ? 'Correct' : 'Review'}</span>
            </div>
            <div style="font-size:0.82rem;color:var(--text-secondary);margin-top:6px;">
              Your answer: <strong>${escapeHtml(g.selected_option || 'Skipped')}</strong> • Correct: <strong style="color:#6ee7b7;">${escapeHtml(g.correct_option)}</strong>
            </div>
            <p style="font-size:0.82rem;color:var(--text-secondary);margin-top:4px;">${escapeHtml(g.explanation)}</p>
          </div>
        `).join('')}
      </div>
    `;
    document.getElementById('retake-quiz-btn').addEventListener('click', () => renderQuiz(quiz));
  }

  async function loadWeakTopics() {
    const wt = await apiFetch('/api/weak-topics');
    const panel = document.getElementById('weak-topics-panel');
    if (!wt.has_data) {
      panel.innerHTML = `<div class="empty-state">${escapeHtml(wt.suggestions[0])}</div>`;
      return;
    }
    panel.innerHTML = `
      <div style="display:grid;gap:12px;">
        <div>
          <strong style="color:#6ee7b7;">Strong Topics</strong>
          <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:6px;">
            ${wt.strong_topics.length ? wt.strong_topics.map(t => `<span class="badge badge-success">${escapeHtml(t.topic)} (${t.accuracy}%)</span>`).join('') : '<span style="font-size:0.84rem;color:var(--text-muted);">Keep practicing to build strong topics!</span>'}
          </div>
        </div>
        <div>
          <strong style="color:#fcd34d;">Focus & Revision Opportunities</strong>
          <div style="display:grid;gap:8px;margin-top:6px;">
            ${[...wt.focus_topics, ...wt.needs_revision].map(t => `
              <div style="padding:10px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
                <div style="display:flex;justify-content:space-between;">
                  <strong>${escapeHtml(t.topic)}</strong>
                  <span class="badge badge-warning">${t.accuracy}%</span>
                </div>
                <p style="font-size:0.8rem;color:var(--text-secondary);margin-top:4px;">${escapeHtml(t.encouragement)}</p>
              </div>
            `).join('') || '<span style="font-size:0.84rem;color:var(--text-muted);">No weak topics detected right now!</span>'}
          </div>
        </div>
        <div>
          <strong>Encouraging Next Steps</strong>
          <ul style="margin:6px 0 0 18px;font-size:0.85rem;color:var(--text-secondary);">
            ${wt.suggestions.map(s => `<li>${escapeHtml(s)}</li>`).join('')}
          </ul>
        </div>
      </div>
    `;
  }

  async function loadHistory() {
    const data = await apiFetch('/api/quizzes');
    const panel = document.getElementById('quiz-history-panel');
    if (!data.quizzes.length && !data.attempts.length) {
      panel.innerHTML = '<div class="empty-state">No quizzes generated yet.</div>';
      return;
    }
    panel.innerHTML = data.quizzes.map(q => {
      const latest = data.attempts.find(a => a.quiz_id === q.id);
      return `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 12px;border-radius:10px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
          <div>
            <strong>${escapeHtml(q.title)}</strong>
            <div style="font-size:0.78rem;color:var(--text-secondary);">
              ${escapeHtml(q.subject)} • ${q.question_count} Qs • ${latest ? `Last Score: ${latest.percentage}%` : 'Not attempted yet'}
            </div>
          </div>
          <button class="btn btn-secondary btn-sm start-quiz-btn" data-id="${q.id}">${latest ? 'Retake' : 'Start'}</button>
        </div>
      `;
    }).join('');

    panel.querySelectorAll('.start-quiz-btn').forEach(b => {
      b.addEventListener('click', async () => {
        const res = await apiFetch(`/api/quizzes/${b.dataset.id}`);
        renderQuiz(res.quiz);
      });
    });
  }

  document.getElementById('quiz-gen-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = document.getElementById('qz-gen-btn');
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Generating Quiz...';
    try {
      const res = await apiFetch('/api/quizzes/generate', {
        method: 'POST',
        body: JSON.stringify({
          material_id: matSel.value ? Number(matSel.value) : null,
          subject: document.getElementById('qz-subject').value.trim(),
          difficulty: document.getElementById('qz-difficulty').value,
          count: Number(document.getElementById('qz-count').value || 5),
          custom_text: document.getElementById('qz-text').value.trim(),
        }),
      });
      showToast('Quiz generated!');
      renderQuiz(res.quiz);
      await loadHistory();
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Generate AI Quiz';
    }
  });

  await Promise.all([loadHistory(), loadWeakTopics()]);
});
