/* Theme preference applies before paint; all core navigation works without it. */
(() => {
  const root = document.documentElement;
  try { root.dataset.theme = localStorage.getItem('roadwise-theme') === 'light' ? 'light' : 'dark'; } catch (_) { root.dataset.theme = 'dark'; }
  document.addEventListener('DOMContentLoaded', () => {
    const button = document.getElementById('rw-theme');
    if (!button) return;
    const update = () => { const dark = root.dataset.theme !== 'light'; button.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme'); button.setAttribute('title', button.getAttribute('aria-label')); };
    update();
    button.addEventListener('click', () => { root.dataset.theme = root.dataset.theme === 'light' ? 'dark' : 'light'; try { localStorage.setItem('roadwise-theme', root.dataset.theme); } catch (_) {} update(); });
  });
})();
