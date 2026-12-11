/* Small progressive enhancements. All core actions remain ordinary Django forms. */
(() => {
  'use strict';
  const toggle = document.querySelector('.nav-toggle');
  const nav = document.getElementById('nav-links');
  if (toggle && nav) {
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && nav.classList.contains('open')) {
        nav.classList.remove('open'); toggle.setAttribute('aria-expanded','false'); toggle.focus();
      }
    });
  }
  // Keep uploaded photos visibly previewable before submitting a registration or edit.
  document.querySelectorAll('input[type=file][name=photo]').forEach(input => {
    const field = input.closest('.field'); if (!field) return;
    const preview = document.createElement('div'); preview.className = 'upload-preview'; preview.hidden = true;
    const img = document.createElement('img'); img.alt = 'Selected vehicle photo preview';
    const note = document.createElement('p'); note.className = 'help'; preview.append(img,note); field.append(preview);
    let url = null;
    input.addEventListener('change', () => {
      if (url) URL.revokeObjectURL(url); url = null; preview.hidden = true; img.removeAttribute('src');
      const file = input.files && input.files[0]; if (!file) return;
      if (!file.type.startsWith('image/')) return;
      url = URL.createObjectURL(file); img.src = url; note.textContent = `${file.name} · Preview only; saved after form submission.`; preview.hidden = false;
    });
    img.addEventListener('error', () => { img.removeAttribute('src'); note.textContent = 'Preview unavailable. The server will validate the file when submitted.'; });
  });
})();
