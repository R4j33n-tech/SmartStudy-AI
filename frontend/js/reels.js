document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, escapeHtml, initShell, renderMarkdown, showToast } = window.SmartStudy;
  const user = await initShell('reels');
  if (!user) return;

  const friendsData = await apiFetch('/api/friends').catch(() => ({ friends: [] }));
  const friendDirectory = friendsData.friends || [];
  document.getElementById('friend-share-recipient').innerHTML = friendDirectory.map(friend =>
    `<option value="${friend.id}">${escapeHtml(friend.full_name)} (@${escapeHtml(friend.username)})</option>`
  ).join('');

  let currentFeed = 'for_you';
  let currentCategory = '';
  let currentQuery = '';
  let isMuted = true;
  let playbackRate = 1;
  let activeReelId = null;
  let categoriesCache = [];
  let reelsMap = {};

  const prog = await apiFetch('/api/progress').catch(() => null);
  if (prog?.summary) {
    document.getElementById('learning-goal-pill').textContent =
      `Today: ${prog.summary.today_study_minutes} / ${prog.summary.daily_goal_mins}m goal`;
  }

  const catRes = await apiFetch('/api/reels/categories');
  categoriesCache = catRes.categories || [];
  const catFilter = document.getElementById('reel-cat-filter');
  categoriesCache.forEach(c => {
    const o = document.createElement('option');
    o.value = c.slug;
    o.textContent = c.name;
    catFilter.appendChild(o);
  });

  async function loadFeed() {
    const qs = new URLSearchParams({ feed_type: currentFeed });
    if (currentCategory) qs.set('category', currentCategory);
    if (currentQuery) qs.set('q', currentQuery);

    const data = await apiFetch(`/api/reels/feed?${qs.toString()}`);
    renderRecommendedTopics(data.recommended_topics || []);
    renderReels(data.reels || []);
  }

  function renderRecommendedTopics(topics) {
    const box = document.getElementById('rec-topics-pills');
    box.innerHTML = topics.map(t =>
      `<button class="badge rec-pill" style="cursor:pointer;" data-topic="${escapeHtml(t)}">${escapeHtml(t)}</button>`
    ).join('');
    box.querySelectorAll('.rec-pill').forEach(b => {
      b.addEventListener('click', () => {
        currentQuery = b.dataset.topic;
        document.getElementById('reel-search-input').value = currentQuery;
        loadFeed();
      });
    });
  }

  function renderReels(reels) {
    const vp = document.getElementById('reels-viewport');
    reelsMap = Object.fromEntries(reels.map(r => [String(r.id), r]));
    if (!reels.length) {
      vp.innerHTML = `
        <div class="card empty-state" style="margin-top:40px;">
          <h3>No Educational Reels Found</h3>
          <p style="margin:8px 0 16px;">Upload a lesson in Creator Studio, clear filters, or ask the app owner to configure YouTube Data API for automatic subject videos.</p>
          <a href="/creator.html" class="btn btn-primary btn-sm">Open Creator Studio</a>
        </div>
      `;
      return;
    }

    vp.innerHTML = reels.map(r => {
      const youtubeId = r.video_url.match(/^https:\/\/www\.youtube\.com\/embed\/([A-Za-z0-9_-]{11})$/)?.[1];
      const sourceChannel = (r.description.match(/Source: ([^\n]+)/) || [])[1];
      return `
      <article class="reel-card" data-reel-id="${r.id}">
          ${youtubeId
            ? `<iframe class="reel-youtube-player" data-src="${escapeHtml(r.video_url)}?autoplay=1&mute=1&playsinline=1&enablejsapi=1&origin=${encodeURIComponent(window.location.origin)}" title="${escapeHtml(r.title)}" loading="lazy" allow="autoplay; encrypted-media; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>`
            : `<video class="reel-video" src="${escapeHtml(r.video_url)}" poster="${escapeHtml(r.thumbnail_url)}" playsinline loop ${isMuted ? 'muted' : ''}></video>`}
        <div class="reel-overlay-gradient"></div>

        <div class="reel-top-controls">
          <span class="badge">${escapeHtml(r.category?.name || 'Education')} • ${escapeHtml(r.difficulty)}</span>
          <div style="display:flex;gap:6px;">
            <button class="btn btn-secondary btn-sm speed-btn" data-id="${r.id}">${playbackRate}x</button>
            <button class="btn btn-secondary btn-sm mute-btn">${isMuted ? 'Muted' : 'Sound'}</button>
            <button class="btn btn-secondary btn-sm cc-btn" data-id="${r.id}">CC</button>
          </div>
        </div>

        <div id="cc-${r.id}" class="reel-captions-box" style="display:${r.captions_text ? 'block' : 'none'};">
          ${escapeHtml(r.captions_text || '')}
        </div>

        <div class="reel-bottom-info">
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;">
            <strong>${youtubeId ? `YouTube • ${escapeHtml(sourceChannel || 'Education')}` : `@${escapeHtml(r.creator?.username || 'educator')}`}</strong>
            <button class="btn btn-secondary btn-sm follow-btn" data-creator-id="${r.creator_id}" style="padding:3px 9px;font-size:0.74rem;">
              ${r.following_creator ? 'Following' : 'Follow'}
            </button>
          </div>
          <h3 style="font-size:1.05rem;margin-bottom:4px;">${escapeHtml(r.title)}</h3>
          <p style="font-size:0.82rem;color:#cbd5e1;margin-bottom:6px;">${escapeHtml(r.description)}</p>
          <div style="font-size:0.78rem;color:var(--cyan);margin-bottom:10px;">${escapeHtml(r.hashtags)}</div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button class="btn btn-primary btn-sm learn-more-btn" data-id="${r.id}">✨ Learn More</button>
            ${r.has_quiz ? `<button class="btn btn-secondary btn-sm mini-quiz-btn" data-id="${r.id}">📝 Mini Quiz</button>` : ''}
            <button class="btn btn-secondary btn-sm share-friend-btn" data-id="${r.id}">Share with Friend</button>
            <button class="btn btn-secondary btn-sm not-int-btn" data-id="${r.id}">Not Interested</button>
          </div>
        </div>

        <div class="reel-side-actions">
          <button class="reel-action-btn like-btn ${r.liked ? 'active' : ''}" data-id="${r.id}">
            <span>♥</span><span>${r.likes_count}</span>
          </button>
          <button class="reel-action-btn save-btn ${r.saved ? 'active' : ''}" data-id="${r.id}">
            <span>★</span><span>${r.saves_count}</span>
          </button>
          <button class="reel-action-btn comment-btn" data-id="${r.id}">
            <span>💬</span><span>${r.comments_count}</span>
          </button>
          <button class="reel-action-btn share-btn" data-id="${r.id}">
            <span>↗</span><span>Share</span>
          </button>
          <button class="reel-action-btn report-btn" data-id="${r.id}">
            <span>⚑</span><span>Report</span>
          </button>
        </div>
      </article>
    `;
    }).join('');

    bindReelCardEvents(vp);
    setupAutoPlayObserver(vp);
  }

  function bindReelCardEvents(vp) {
    vp.querySelectorAll('.reel-video').forEach(vid => {
      vid.playbackRate = playbackRate;
      vid.addEventListener('click', () => { vid.paused ? vid.play().catch(() => {}) : vid.pause(); });
    });

    vp.querySelectorAll('.mute-btn').forEach(btn => btn.addEventListener('click', () => {
      isMuted = !isMuted;
      vp.querySelectorAll('.reel-video').forEach(v => { v.muted = isMuted; });
      vp.querySelectorAll('.reel-youtube-player').forEach(frame => {
        frame.contentWindow?.postMessage(JSON.stringify({ event: 'command', func: isMuted ? 'mute' : 'unMute', args: [] }), 'https://www.youtube.com');
      });
      vp.querySelectorAll('.mute-btn').forEach(b => { b.textContent = isMuted ? 'Muted' : 'Sound'; });
    }));

    vp.querySelectorAll('.speed-btn').forEach(btn => btn.addEventListener('click', () => {
      playbackRate = playbackRate === 1 ? 1.25 : (playbackRate === 1.25 ? 1.5 : 1);
      vp.querySelectorAll('.reel-video').forEach(v => { v.playbackRate = playbackRate; });
      vp.querySelectorAll('.reel-youtube-player').forEach(frame => {
        frame.contentWindow?.postMessage(JSON.stringify({ event: 'command', func: 'setPlaybackRate', args: [playbackRate] }), 'https://www.youtube.com');
      });
      vp.querySelectorAll('.speed-btn').forEach(b => { b.textContent = `${playbackRate}x`; });
    }));

    vp.querySelectorAll('.cc-btn').forEach(btn => btn.addEventListener('click', () => {
      const box = document.getElementById(`cc-${btn.dataset.id}`);
      if (box) box.style.display = box.style.display === 'none' ? 'block' : 'none';
    }));

    vp.querySelectorAll('.like-btn').forEach(btn => btn.addEventListener('click', async () => {
      const res = await apiFetch(`/api/reels/${btn.dataset.id}/like`, { method: 'POST' });
      btn.classList.toggle('active', res.liked);
      btn.querySelectorAll('span')[1].textContent = res.likes_count;
    }));

    vp.querySelectorAll('.save-btn').forEach(btn => btn.addEventListener('click', async () => {
      const res = await apiFetch(`/api/reels/${btn.dataset.id}/save`, { method: 'POST' });
      btn.classList.toggle('active', res.saved);
      btn.querySelectorAll('span')[1].textContent = res.saves_count;
      showToast(res.saved ? 'Saved to your study reels!' : 'Removed from saved.');
    }));

    vp.querySelectorAll('.follow-btn').forEach(btn => btn.addEventListener('click', async () => {
      const res = await apiFetch(`/api/creators/${btn.dataset.creatorId}/follow`, { method: 'POST' });
      btn.textContent = res.following ? 'Following' : 'Follow';
    }));

    vp.querySelectorAll('.share-btn').forEach(btn => btn.addEventListener('click', async () => {
      const url = `${window.location.origin}/reels.html?reel=${btn.dataset.id}`;
      await navigator.clipboard.writeText(url);
      showToast('Reel link copied!');
    }));

    vp.querySelectorAll('.share-friend-btn').forEach(btn => btn.addEventListener('click', () => {
      if (!friendDirectory.length) {
        showToast('Add and accept a friend before sharing reels.', 'error');
        return;
      }
      document.getElementById('friend-share-reel-id').value = btn.dataset.id;
      document.getElementById('friend-share-modal').classList.add('open');
    }));

    vp.querySelectorAll('.report-btn').forEach(btn => btn.addEventListener('click', async () => {
      const res = await apiFetch(`/api/reels/${btn.dataset.id}/report`, { method: 'POST' });
      showToast(res.message);
    }));

    vp.querySelectorAll('.not-int-btn').forEach(btn => btn.addEventListener('click', async () => {
      await apiFetch(`/api/reels/${btn.dataset.id}/view`, {
        method: 'POST',
        body: JSON.stringify({ not_interested: true }),
      });
      showToast('Got it — we will show fewer reels like this.');
      loadFeed();
    }));

    vp.querySelectorAll('.comment-btn').forEach(btn => btn.addEventListener('click', () => openComments(btn.dataset.id)));
    vp.querySelectorAll('.mini-quiz-btn').forEach(btn => btn.addEventListener('click', () => openMiniQuiz(btn.dataset.id)));
    vp.querySelectorAll('.learn-more-btn').forEach(btn => btn.addEventListener('click', () => openLearnMore(btn.dataset.id)));
  }

  document.getElementById('close-friend-share').addEventListener('click', () => {
    document.getElementById('friend-share-modal').classList.remove('open');
  });
  document.getElementById('friend-share-form').addEventListener('submit', async event => {
    event.preventDefault();
    try {
      const result = await apiFetch('/api/shares', {
        method: 'POST',
        body: JSON.stringify({
          recipient_id: Number(document.getElementById('friend-share-recipient').value),
          item_type: 'reel',
          item_id: Number(document.getElementById('friend-share-reel-id').value),
        }),
      });
      document.getElementById('friend-share-modal').classList.remove('open');
      showToast(result.message);
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  function setupAutoPlayObserver(vp) {
    const timers = new Map();
    const obs = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        const video = entry.target.querySelector('.reel-video');
        const player = entry.target.querySelector('.reel-youtube-player');
        const id = entry.target.dataset.reelId;
        if (entry.isIntersecting) {
          video?.play().catch(() => {});
          if (player && !player.src) player.src = player.dataset.src;
          if (!timers.has(id)) {
            timers.set(id, Date.now());
          }
        } else {
          video?.pause();
          player?.contentWindow?.postMessage(JSON.stringify({ event: 'command', func: 'pauseVideo', args: [] }), 'https://www.youtube.com');
          if (timers.has(id)) {
            const watched = Math.round((Date.now() - timers.get(id)) / 1000);
            timers.delete(id);
            if (watched >= 2) {
              apiFetch(`/api/reels/${id}/view`, {
                method: 'POST',
                body: JSON.stringify({ watch_duration_seconds: watched, completed: watched >= 12 }),
              }).then(res => {
                if (res.today_study_minutes !== undefined && prog?.summary) {
                  document.getElementById('learning-goal-pill').textContent =
                    `Today: ${res.today_study_minutes} / ${prog.summary.daily_goal_mins}m goal`;
                }
              }).catch(() => {});
            }
          }
        }
      });
    }, { root: vp, threshold: 0.72 });

    vp.querySelectorAll('.reel-card').forEach(card => obs.observe(card));
  }

  async function openComments(reelId) {
    activeReelId = reelId;
    document.getElementById('comments-modal').classList.add('open');
    const data = await apiFetch(`/api/reels/${reelId}/comments`);
    const list = document.getElementById('comments-list');
    list.innerHTML = data.comments.length
      ? data.comments.map(c => `
        <div style="padding:10px;border-radius:10px;background:rgba(255,255,255,0.04);">
          <strong style="font-size:0.84rem;color:var(--cyan);">@${escapeHtml(c.username)}</strong>
          <p style="font-size:0.88rem;margin-top:2px;">${escapeHtml(c.comment_text)}</p>
        </div>
      `).join('')
      : '<div class="empty-state">No comments yet. Start the discussion!</div>';
  }

  document.getElementById('close-comments-modal').addEventListener('click', () => {
    document.getElementById('comments-modal').classList.remove('open');
  });
  document.getElementById('comment-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const inp = document.getElementById('comment-input');
    const text = inp.value.trim();
    if (!text) return;
    await apiFetch(`/api/reels/${activeReelId}/comments`, {
      method: 'POST',
      body: JSON.stringify({ comment_text: text }),
    });
    inp.value = '';
    openComments(activeReelId);
  });

  function openMiniQuiz(reelId) {
    const r = reelsMap[String(reelId)];
    const modal = document.getElementById('reel-quiz-modal');
    const body = document.getElementById('reel-quiz-body');
    modal.classList.add('open');

    body.innerHTML = `
      <form id="rq-form" style="display:grid;gap:12px;">
        ${r.quiz_questions.map((q, i) => `
          <div style="padding:12px;border-radius:10px;background:rgba(255,255,255,0.03);">
            <p style="font-weight:700;margin-bottom:8px;">Q${i + 1}. ${escapeHtml(q.question_text)}</p>
            ${['A', 'B', 'C', 'D'].map(o => `
              <label style="display:flex;gap:8px;padding:4px 0;cursor:pointer;">
                <input type="radio" name="rq_${q.id}" value="${o}">
                <span><strong>${o}.</strong> ${escapeHtml(q.options[o])}</span>
              </label>
            `).join('')}
          </div>
        `).join('')}
        <button type="submit" class="btn btn-primary">Submit Mini Quiz</button>
      </form>
    `;
    document.getElementById('rq-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const answers = {};
      r.quiz_questions.forEach(q => {
        const c = document.querySelector(`input[name="rq_${q.id}"]:checked`);
        if (c) answers[String(q.id)] = c.value;
      });
      const res = await apiFetch(`/api/reels/${reelId}/quiz`, {
        method: 'POST',
        body: JSON.stringify({ answers }),
      });
      body.innerHTML = `
        <div class="badge badge-success" style="margin-bottom:12px;">Score: ${res.score} / ${res.total_questions}</div>
        ${res.details.map((d, i) => `
          <div style="padding:10px;border-radius:10px;background:rgba(255,255,255,0.03);margin-bottom:8px;">
            <strong>Q${i + 1}: ${d.is_correct ? '✓ Correct' : `✗ Correct is ${d.correct_option}`}</strong>
            <p style="font-size:0.84rem;color:var(--text-secondary);">${escapeHtml(d.explanation)}</p>
          </div>
        `).join('')}
      `;
    });
  }
  document.getElementById('close-reel-quiz').addEventListener('click', () => {
    document.getElementById('reel-quiz-modal').classList.remove('open');
  });

  function openLearnMore(reelId) {
    activeReelId = reelId;
    const r = reelsMap[String(reelId)];
    document.getElementById('lm-title').textContent = `Learn More: ${r.title}`;
    document.getElementById('lm-output').innerHTML = '<div class="empty-state">Choose an AI learning action above!</div>';
    document.getElementById('learn-more-modal').classList.add('open');
  }
  document.getElementById('close-learn-more').addEventListener('click', () => {
    document.getElementById('learn-more-modal').classList.remove('open');
  });
  document.querySelectorAll('.lm-action-btn').forEach(btn => {
    btn.addEventListener('click', async () => {
      const out = document.getElementById('lm-output');
      out.innerHTML = '<div class="empty-state"><span class="spinner"></span> Running SmartStudy AI...</div>';
      try {
        const res = await apiFetch(`/api/reels/${activeReelId}/learn-more`, {
          method: 'POST',
          body: JSON.stringify({ action: btn.dataset.action }),
        });
        if (res.action === 'explain') out.innerHTML = renderMarkdown(res.explanation);
        else if (res.action === 'notes') out.innerHTML = `<p class="badge badge-success" style="margin-bottom:10px;">Saved to AI Notes!</p>${renderMarkdown(res.note.content)}`;
        else if (res.action === 'flashcards') out.innerHTML = `<p class="badge badge-success">Created ${res.flashcards.length} Flashcards! <a href="/flashcards.html" style="text-decoration:underline;">Open Flashcards</a></p>`;
        else if (res.action === 'quiz') out.innerHTML = `<p class="badge badge-success">Created AI Quiz! <a href="/quiz.html" style="text-decoration:underline;">Attempt in Quiz Arena</a></p>`;
        else if (res.action === 'add_revision') out.innerHTML = `<p class="badge badge-success">${escapeHtml(res.message)}</p>`;
      } catch (err) {
        out.innerHTML = `<div class="toast error">${escapeHtml(err.message)}</div>`;
      }
    });
  });

  // Interests Management
  document.getElementById('manage-interests-btn').addEventListener('click', async () => {
    const existing = await apiFetch('/api/interests');
    const selectedCatIds = new Set((existing.interests || []).map(i => i.category_id).filter(Boolean));
    const box = document.getElementById('interests-checkboxes');
    box.innerHTML = categoriesCache.map(c => `
      <label class="badge" style="cursor:pointer;">
        <input type="checkbox" class="int-cat-cb" value="${c.id}" ${selectedCatIds.has(c.id) ? 'checked' : ''}>
        <span>${escapeHtml(c.name)}</span>
      </label>
    `).join('');
    document.getElementById('interests-modal').classList.add('open');
  });
  document.getElementById('close-interests-modal').addEventListener('click', () => {
    document.getElementById('interests-modal').classList.remove('open');
  });
  document.getElementById('save-interests-btn').addEventListener('click', async () => {
    const ids = [...document.querySelectorAll('.int-cat-cb:checked')].map(cb => Number(cb.value));
    await apiFetch('/api/interests', { method: 'POST', body: JSON.stringify({ category_ids: ids }) });
    document.getElementById('interests-modal').classList.remove('open');
    showToast('Interests saved!');
    loadFeed();
  });

  const resetFn = async () => {
    await apiFetch('/api/interests/reset', { method: 'POST' });
    showToast('Recommendation history reset!');
    document.getElementById('interests-modal').classList.remove('open');
    loadFeed();
  };
  document.getElementById('reset-rec-btn').addEventListener('click', resetFn);
  document.getElementById('modal-reset-rec-btn').addEventListener('click', resetFn);

  document.querySelectorAll('.feed-tab').forEach(tab => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.feed-tab').forEach(t => { t.className = 'btn btn-secondary btn-sm feed-tab'; });
      tab.className = 'btn btn-primary btn-sm feed-tab';
      currentFeed = tab.dataset.feed;
      loadFeed();
    });
  });
  catFilter.addEventListener('change', (e) => { currentCategory = e.target.value; loadFeed(); });
  document.getElementById('reel-search-form').addEventListener('submit', (e) => {
    e.preventDefault();
    currentQuery = document.getElementById('reel-search-input').value.trim();
    loadFeed();
  });

  await loadFeed();
});
