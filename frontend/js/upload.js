document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, ensureCsrfToken, escapeHtml, initShell, showToast } = window.SmartStudy;
  const user = await initShell('upload');
  if (!user) return;

  const dropZone = document.getElementById('drop-zone');
  const fileInput = document.getElementById('file-input');
  const previewBox = document.getElementById('file-preview');
  const allowedExts = ['pdf', 'ppt', 'pptx', 'doc', 'docx'];
  let selectedFile = null;

  function setSelectedFile(file) {
    if (!file) {
      selectedFile = null;
      previewBox.style.display = 'none';
      return;
    }
    const ext = (file.name.split('.').pop() || '').toLowerCase();
    if (!allowedExts.includes(ext)) {
      showToast('Unsupported file type. Choose PDF, PPT, PPTX, DOC, or DOCX.', 'error');
      return;
    }
    if (file.size > 20 * 1024 * 1024) {
      showToast('File size exceeds 20 MB limit.', 'error');
      return;
    }
    selectedFile = file;
    document.getElementById('preview-name').textContent = file.name;
    document.getElementById('preview-meta').textContent = `${ext.toUpperCase()} • ${(file.size / 1024).toFixed(1)} KB`;
    if (!document.getElementById('mat-title').value) {
      document.getElementById('mat-title').value = file.name.replace(/\.[^.]+$/, '');
    }
    previewBox.style.display = 'block';
  }

  dropZone.addEventListener('click', () => fileInput.click());
  fileInput.addEventListener('change', (e) => setSelectedFile(e.target.files[0]));
  dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('dragover'); });
  dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    setSelectedFile(e.dataTransfer.files[0]);
  });
  document.getElementById('clear-file-btn').addEventListener('click', () => {
    fileInput.value = '';
    setSelectedFile(null);
  });

  document.getElementById('upload-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      showToast('Please select a file to upload.', 'error');
      return;
    }
    const btn = document.getElementById('upload-submit');
    const progWrap = document.getElementById('upload-progress-wrap');
    const progBar = document.getElementById('upload-bar');
    const progPct = document.getElementById('upload-pct');

    btn.disabled = true;
    progWrap.style.display = 'block';
    progBar.style.width = '10%';

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('title', document.getElementById('mat-title').value.trim());
    formData.append('subject', document.getElementById('mat-subject').value.trim() || 'General');

    try {
      const token = await ensureCsrfToken();
      await new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open('POST', '/api/materials/upload');
        if (token) xhr.setRequestHeader('X-CSRF-Token', token);
        xhr.upload.onprogress = (evt) => {
          if (evt.lengthComputable) {
            const pct = Math.round((evt.loaded / evt.total) * 90);
            progBar.style.width = `${pct}%`;
            progPct.textContent = `${pct}%`;
          }
        };
        xhr.onload = () => {
          progBar.style.width = '100%';
          progPct.textContent = '100%';
          const res = JSON.parse(xhr.responseText || '{}');
          if (xhr.status >= 200 && xhr.status < 300) resolve(res);
          else reject(new Error(res.error || 'Upload failed'));
        };
        xhr.onerror = () => reject(new Error('Network error during upload.'));
        xhr.send(formData);
      });

      showToast('Material uploaded and text extracted!');
      document.getElementById('upload-form').reset();
      setSelectedFile(null);
      await loadMaterials();
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btn.disabled = false;
      setTimeout(() => { progWrap.style.display = 'none'; }, 900);
    }
  });

  async function loadMaterials(subject = '') {
    const data = await apiFetch(`/api/materials${subject ? '?subject=' + encodeURIComponent(subject) : ''}`);
    const list = document.getElementById('materials-list');
    if (!data.materials.length) {
      list.innerHTML = '<div class="empty-state" style="grid-column:1/-1;">No study materials uploaded yet.</div>';
      return;
    }
    list.innerHTML = data.materials.map(m => `
      <div class="card" style="background:rgba(255,255,255,0.03);display:flex;flex-direction:column;gap:10px;">
        <div style="display:flex;justify-content:space-between;align-items:start;gap:8px;">
          <strong style="font-size:0.98rem;">${escapeHtml(m.title)}</strong>
          <span class="badge">${escapeHtml(m.file_type)}</span>
        </div>
        <div style="font-size:0.8rem;color:var(--text-secondary);">
          ${escapeHtml(m.subject)} • ${m.word_count} words • ${m.page_count} pages • ${(m.file_size / 1024).toFixed(1)} KB
        </div>
        <p style="font-size:0.82rem;color:var(--text-muted);overflow:hidden;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;">
          ${escapeHtml(m.preview_text)}
        </p>
        <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:auto;">
          <button class="btn btn-secondary btn-sm view-mat-btn" data-id="${m.id}">Preview</button>
          <a href="/notes.html?material_id=${m.id}" class="btn btn-secondary btn-sm">Notes</a>
          <a href="/quiz.html?material_id=${m.id}" class="btn btn-secondary btn-sm">Quiz</a>
          <a href="/chatbot.html?material_id=${m.id}" class="btn btn-secondary btn-sm">Chat</a>
          <button class="btn btn-danger btn-sm del-mat-btn" data-id="${m.id}">Delete</button>
        </div>
      </div>
    `).join('');

    list.querySelectorAll('.view-mat-btn').forEach(b => {
      b.addEventListener('click', async () => {
        const res = await apiFetch(`/api/materials/${b.dataset.id}`);
        document.getElementById('modal-mat-title').textContent = res.material.title;
        document.getElementById('modal-mat-text').textContent = res.material.extracted_text;
        document.getElementById('preview-modal').classList.add('open');
      });
    });

    list.querySelectorAll('.del-mat-btn').forEach(b => {
      b.addEventListener('click', async () => {
        if (!confirm('Delete this study material?')) return;
        await apiFetch(`/api/materials/${b.dataset.id}`, { method: 'DELETE' });
        showToast('Material deleted.');
        loadMaterials(document.getElementById('filter-subject').value);
      });
    });
  }

  document.getElementById('close-preview-modal').addEventListener('click', () => {
    document.getElementById('preview-modal').classList.remove('open');
  });
  document.getElementById('filter-subject').addEventListener('input', (e) => loadMaterials(e.target.value));
  await loadMaterials();
});
