document.addEventListener('DOMContentLoaded', async () => {
  const { apiFetch, initShell, showToast } = window.SmartStudy;
  const user = await initShell('profile');
  if (!user) return;

  document.getElementById('p-fullname').value = user.full_name || '';
  document.getElementById('p-level').value = user.education_level || '';
  document.getElementById('p-lang').value = user.preferred_language || 'English';
  document.getElementById('p-goal').value = user.daily_learning_goal_mins || 30;
  document.getElementById('p-bio').value = user.bio || '';

  document.getElementById('profile-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await apiFetch('/api/auth/profile', {
        method: 'PUT',
        body: JSON.stringify({
          full_name: document.getElementById('p-fullname').value.trim(),
          education_level: document.getElementById('p-level').value.trim(),
          preferred_language: document.getElementById('p-lang').value,
          daily_learning_goal_mins: Number(document.getElementById('p-goal').value || 30),
          bio: document.getElementById('p-bio').value.trim(),
        }),
      });
      showToast('Profile saved!');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  document.getElementById('avatar-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData();
    fd.append('avatar', document.getElementById('avatar-input').files[0]);
    try {
      await apiFetch('/api/auth/avatar', { method: 'POST', body: fd });
      showToast('Avatar updated! Refreshing...');
      setTimeout(() => window.location.reload(), 600);
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  document.getElementById('pw-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      await apiFetch('/api/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({
          current_password: document.getElementById('cp-current').value,
          new_password: document.getElementById('cp-new').value,
        }),
      });
      document.getElementById('pw-form').reset();
      showToast('Password updated successfully!');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
});
