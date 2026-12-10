/* SmartStudy AI - Core Frontend Shell, Auth Guard, CSRF, Markdown & Toasts */

window.SmartStudy = (() => {
  let csrfToken = null;
  let currentUser = null;

  function ensureToastContainer() {
    let el = document.getElementById('toast-container');
    if (!el) {
      el = document.createElement('div');
      el.id = 'toast-container';
      el.className = 'toast-container';
      document.body.appendChild(el);
    }
    return el;
  }

  function showToast(message, type = 'info') {
    const container = ensureToastContainer();
    const toast = document.createElement('div');
    toast.className = `toast ${type === 'error' ? 'error' : ''}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      setTimeout(() => toast.remove(), 220);
    }, 3400);
  }

  async function ensureCsrfToken() {
    if (csrfToken) return csrfToken;
    const res = await fetch('/api/auth/csrf-token', { credentials: 'same-origin' });
    if (res.ok) {
      const data = await res.json();
      csrfToken = data.csrf_token;
    }
    return csrfToken;
  }

  async function apiFetch(url, options = {}) {
    const method = (options.method || 'GET').toUpperCase();
    const headers = new Headers(options.headers || {});
    const isFormData = options.body instanceof FormData;

    if (!isFormData && options.body && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }

    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
      const token = await ensureCsrfToken();
      if (token) headers.set('X-CSRF-Token', token);
    }

    const res = await fetch(url, {
      ...options,
      method,
      headers,
      credentials: 'same-origin',
    });

    let data = {};
    const contentType = res.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      data = await res.json();
    }

    if (res.status === 401 && !options.skipAuthRedirect) {
      window.location.href = '/login.html';
      throw new Error('Authentication required');
    }

    if (!res.ok) {
      throw new Error(data.error || `Request failed (${res.status})`);
    }
    return data;
  }

  async function requireAuth() {
    try {
      const res = await fetch('/api/auth/me', { credentials: 'same-origin' });
      const data = await res.json();
      if (data.csrf_token) csrfToken = data.csrf_token;
      if (!data.authenticated || !data.user) {
        window.location.href = '/login.html';
        return null;
      }
      currentUser = data.user;
      return currentUser;
    } catch {
      window.location.href = '/login.html';
      return null;
    }
  }

  function setCsrfToken(token) {
    csrfToken = token;
  }

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function renderMarkdown(mdText) {
    const escaped = escapeHtml(mdText || '');
    const lines = escaped.split('\n');
    let html = '';
    let inList = false;

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (line.startsWith('### ')) {
        if (inList) { html += '</ul>'; inList = false; }
        html += `<h3>${formatInline(line.slice(4))}</h3>`;
      } else if (line.startsWith('## ')) {
        if (inList) { html += '</ul>'; inList = false; }
        html += `<h2>${formatInline(line.slice(3))}</h2>`;
      } else if (line.startsWith('# ')) {
        if (inList) { html += '</ul>'; inList = false; }
        html += `<h1>${formatInline(line.slice(2))}</h1>`;
      } else if (line.startsWith('- ') || line.startsWith('* ')) {
        if (!inList) { html += '<ul>'; inList = true; }
        html += `<li>${formatInline(line.slice(2))}</li>`;
      } else if (/^\d+\.\s/.test(line)) {
        if (!inList) { html += '<ul>'; inList = true; }
        html += `<li>${formatInline(line.replace(/^\d+\.\s/, ''))}</li>`;
      } else if (line === '') {
        if (inList) { html += '</ul>'; inList = false; }
      } else {
        if (inList) { html += '</ul>'; inList = false; }
        html += `<p>${formatInline(line)}</p>`;
      }
    }
    if (inList) html += '</ul>';
    return `<div class="md-content">${html}</div>`;
  }

  function formatInline(text) {
    return text
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.+?)\*/g, '<em>$1</em>')
      .replace(/`([^`]+)`/g, '<code>$1</code>');
  }

  const NAV_ITEMS = [
    { group: 'Overview', id: 'dashboard', label: 'Dashboard', href: '/dashboard.html', icon: 'home' },
    { group: 'Overview', id: 'upload', label: 'Study Materials', href: '/upload.html', icon: 'upload' },
    { group: 'AI Studio', id: 'notes', label: 'AI Smart Notes', href: '/notes.html', icon: 'file-text' },
    { group: 'AI Studio', id: 'flashcards', label: 'AI Flashcards', href: '/flashcards.html', icon: 'layers' },
    { group: 'AI Studio', id: 'quiz', label: 'AI Quiz & Weak Topics', href: '/quiz.html', icon: 'check-circle' },
    { group: 'AI Studio', id: 'chatbot', label: 'AI Tutor & Languages', href: '/chatbot.html', icon: 'message-circle' },
    { group: 'Plan & Track', id: 'planner', label: 'Study Planner & Revision', href: '/planner.html', icon: 'calendar' },
    { group: 'Plan & Track', id: 'progress', label: 'Progress Analytics', href: '/progress.html', icon: 'bar-chart-2' },
    { group: 'SmartReels', id: 'reels', label: 'SmartReels Feed', href: '/reels.html', icon: 'play-circle' },
    { group: 'SmartReels', id: 'creator', label: 'Creator Studio', href: '/creator.html', icon: 'video' },
    { group: 'Social', id: 'friends', label: 'Friends & Shares', href: '/friends.html', icon: 'users' },
    { group: 'Account', id: 'profile', label: 'My Profile', href: '/profile.html', icon: 'user' },
  ];

  const ICONS = {
    home: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>',
    upload: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>',
    'file-text': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>',
    layers: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>',
    'check-circle': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    'message-circle': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>',
    calendar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>',
    'bar-chart-2': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>',
    'play-circle': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polygon points="10 8 16 12 10 16 10 8"/></svg>',
    video: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2"/></svg>',
    user: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>',
    users: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="10" cy="7" r="4"/><path d="M20 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="18" x2="21" y2="18"/></svg>',
  };

  async function initShell(activeId) {
    const user = await requireAuth();
    if (!user) return null;

    const initials = (user.full_name || 'S').split(' ').map(s => s[0]).join('').slice(0, 2).toUpperCase();
    const avatarHtml = user.avatar_url
      ? `<img src="${escapeHtml(user.avatar_url)}" alt="Avatar">`
      : escapeHtml(initials);

    let navHtml = '';
    let lastGroup = '';
    for (const item of NAV_ITEMS) {
      if (item.group !== lastGroup) {
        navHtml += `<div class="nav-group-label">${item.group}</div>`;
        lastGroup = item.group;
      }
      navHtml += `
        <a href="${item.href}" class="nav-link ${item.id === activeId ? 'active' : ''}">
          ${ICONS[item.icon] || ''}
          <span>${item.label}</span>
        </a>`;
    }

    const sidebar = document.createElement('aside');
    sidebar.className = 'sidebar';
    sidebar.innerHTML = `
      <a href="/dashboard.html" class="brand">
        <div class="brand-icon">S</div>
        <div class="brand-text">
          <h2>SmartStudy AI</h2>
          <span>Learn Smarter, Not Harder</span>
        </div>
      </a>
      <nav>${navHtml}</nav>
      <div class="sidebar-footer">
        <div class="user-mini-card">
          <div class="avatar-circle">${avatarHtml}</div>
          <div style="min-width:0;">
            <div style="font-size:0.86rem;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${escapeHtml(user.full_name)}</div>
            <div style="font-size:0.75rem;color:var(--cyan);">🔥 ${user.study_streak || 0} day streak</div>
          </div>
        </div>
        <button id="logout-btn" class="btn btn-secondary btn-sm" style="width:100%;">Logout</button>
      </div>
    `;

    const mobileTop = document.createElement('header');
    mobileTop.className = 'mobile-topbar';
    mobileTop.innerHTML = `
      <a href="/dashboard.html" style="display:flex;align-items:center;gap:10px;">
        <div class="brand-icon" style="width:32px;height:32px;font-size:0.95rem;">S</div>
        <strong>SmartStudy AI</strong>
      </a>
      <button id="mobile-menu-btn" class="btn btn-secondary btn-sm">${ICONS.menu} Menu</button>
    `;

    const mobileBottom = document.createElement('nav');
    mobileBottom.className = 'mobile-bottom-nav';
    const bottomTabs = [
      { id: 'dashboard', label: 'Home', href: '/dashboard.html', icon: 'home' },
      { id: 'upload', label: 'Materials', href: '/upload.html', icon: 'upload' },
      { id: 'chatbot', label: 'AI Tutor', href: '/chatbot.html', icon: 'message-circle' },
      { id: 'reels', label: 'Reels', href: '/reels.html', icon: 'play-circle' },
      { id: 'profile', label: 'Profile', href: '/profile.html', icon: 'user' },
    ];
    mobileBottom.innerHTML = bottomTabs.map(t => `
      <a href="${t.href}" class="mobile-nav-item ${t.id === activeId ? 'active' : ''}">
        <span style="width:20px;height:20px;display:inline-flex;">${ICONS[t.icon]}</span>
        <span>${t.label}</span>
      </a>
    `).join('');

    const drawer = document.createElement('div');
    drawer.className = 'mobile-drawer';
    drawer.id = 'mobile-drawer';
    drawer.innerHTML = `
      <div class="mobile-drawer-panel">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
          <strong>All SmartStudy Tools</strong>
          <button id="close-drawer-btn" class="btn btn-secondary btn-sm">Close</button>
        </div>
        ${navHtml}
        <button id="mobile-logout-btn" class="btn btn-danger btn-sm" style="width:100%;margin-top:12px;">Logout</button>
      </div>
    `;

    const shell = document.querySelector('.app-shell');
    if (shell) {
      shell.prepend(sidebar);
      document.body.prepend(mobileTop);
      document.body.appendChild(mobileBottom);
      document.body.appendChild(drawer);
    }

    const doLogout = async () => {
      try {
        await apiFetch('/api/auth/logout', { method: 'POST', skipAuthRedirect: true });
      } finally {
        window.location.href = '/login.html';
      }
    };

    document.getElementById('logout-btn')?.addEventListener('click', doLogout);
    document.getElementById('mobile-logout-btn')?.addEventListener('click', doLogout);
    document.getElementById('mobile-menu-btn')?.addEventListener('click', () => drawer.classList.add('open'));
    document.getElementById('close-drawer-btn')?.addEventListener('click', () => drawer.classList.remove('open'));
    drawer.addEventListener('click', (e) => { if (e.target === drawer) drawer.classList.remove('open'); });

    return user;
  }

  return {
    apiFetch,
    ensureCsrfToken,
    escapeHtml,
    initShell,
    renderMarkdown,
    requireAuth,
    setCsrfToken,
    showToast,
  };
})();
