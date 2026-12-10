document.addEventListener('DOMContentLoaded', () => {
  const { apiFetch, setCsrfToken, showToast } = window.SmartStudy;

  const loginForm = document.getElementById('login-form');
  if (loginForm) {
    loginForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = document.getElementById('login-submit');
      btn.disabled = true;
      btn.textContent = 'Signing in...';
      try {
        const res = await apiFetch('/api/auth/login', {
          method: 'POST',
          skipAuthRedirect: true,
          body: JSON.stringify({
            identifier: document.getElementById('identifier').value.trim(),
            password: document.getElementById('password').value,
          }),
        });
        if (res.csrf_token) setCsrfToken(res.csrf_token);
        showToast('Welcome back!');
        window.location.href = '/dashboard.html';
      } catch (err) {
        showToast(err.message, 'error');
        btn.disabled = false;
        btn.textContent = 'Login';
      }
    });
  }

  const registerForm = document.getElementById('register-form');
  if (registerForm) {
    registerForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = document.getElementById('register-submit');
      btn.disabled = true;
      btn.textContent = 'Creating account...';
      try {
        const res = await apiFetch('/api/auth/register', {
          method: 'POST',
          skipAuthRedirect: true,
          body: JSON.stringify({
            full_name: document.getElementById('reg-fullname').value.trim(),
            username: document.getElementById('reg-username').value.trim(),
            email: document.getElementById('reg-email').value.trim(),
            education_level: document.getElementById('reg-level').value,
            preferred_language: document.getElementById('reg-lang').value,
            role: document.getElementById('reg-role').value,
            password: document.getElementById('reg-password').value,
          }),
        });
        if (res.csrf_token) setCsrfToken(res.csrf_token);
        showToast('Account created successfully!');
        window.location.href = '/dashboard.html';
      } catch (err) {
        showToast(err.message, 'error');
        btn.disabled = false;
        btn.textContent = 'Create SmartStudy Account';
      }
    });
  }

  // Forgot & Reset Password Modal
  const forgotModal = document.getElementById('forgot-modal');
  document.getElementById('open-forgot-btn')?.addEventListener('click', () => forgotModal.classList.add('open'));
  document.getElementById('close-forgot-btn')?.addEventListener('click', () => forgotModal.classList.remove('open'));

  document.getElementById('forgot-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const email = document.getElementById('fp-email').value.trim();
    const box = document.getElementById('dev-token-box');
    box.style.display = 'none';
    box.textContent = '';
    document.getElementById('rp-token').value = '';
    try {
      const res = await apiFetch('/api/auth/forgot-password', {
        method: 'POST',
        skipAuthRedirect: true,
        body: JSON.stringify({ email }),
      });
      showToast(res.message);
      if (res.dev_reset_token) {
        box.style.display = 'block';
        box.innerHTML = `<strong>Dev Reset Token:</strong> <code>${window.SmartStudy.escapeHtml(res.dev_reset_token)}</code>`;
        document.getElementById('rp-token').value = res.dev_reset_token;
      } else {
        box.style.display = 'block';
        box.textContent = 'If an account exists for that email, check its inbox for the reset code. The code expires in 30 minutes.';
      }
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  document.getElementById('reset-form')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const email = document.getElementById('fp-email').value.trim();
    const token = document.getElementById('rp-token').value.trim();
    const newPassword = document.getElementById('rp-password').value;
    try {
      const res = await apiFetch('/api/auth/reset-password', {
        method: 'POST',
        skipAuthRedirect: true,
        body: JSON.stringify({ email, token, new_password: newPassword }),
      });
      showToast(res.message);
      forgotModal.classList.remove('open');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
});
