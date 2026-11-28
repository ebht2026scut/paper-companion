'use strict';
(() => {
  const byId = id => document.getElementById(id);
  const pages = JSON.parse(byId('original-pages').textContent);
  const dialog = byId('source-dialog');
  let current = 0, size = 17;
  const showPage = index => {
    current = Math.max(0, Math.min(pages.length - 1, index));
    const page = pages[current];
    byId('source-title').textContent = `原文 · 第${page.page}页`;
    byId('source-image').src = page.image;
    byId('source-image').alt = `原始PDF第${page.page}页`;
    byId('source-text').textContent = page.text;
    byId('source-prev').disabled = current === 0;
    byId('source-next').disabled = current === pages.length - 1;
  };
  document.querySelectorAll('.page-link').forEach(button => button.addEventListener('click', () => {
    showPage(pages.findIndex(page => page.page === Number(button.dataset.page)));
    dialog.showModal();
    dialog.scrollTop = 0;
  }));
  byId('source-prev').addEventListener('click', () => showPage(current - 1));
  byId('source-next').addEventListener('click', () => showPage(current + 1));
  byId('source-close').addEventListener('click', () => dialog.close());
  byId('toggle-notes').addEventListener('click', event => {
    const hidden = document.body.classList.toggle('notes-hidden');
    event.currentTarget.textContent = hidden ? '显示讲解' : '隐藏讲解';
    event.currentTarget.setAttribute('aria-pressed', String(hidden));
  });
  byId('toggle-basics').addEventListener('click', event => {
    const open = event.currentTarget.getAttribute('aria-pressed') !== 'true';
    document.querySelectorAll('.basic').forEach(detail => { detail.open = open; });
    event.currentTarget.textContent = open ? '收起基础' : '展开基础';
    event.currentTarget.setAttribute('aria-pressed', String(open));
  });
  const resize = delta => {
    size = Math.max(14, Math.min(25, size + delta));
    document.documentElement.style.setProperty('--reading-size', `${size}px`);
  };
  byId('font-up').addEventListener('click', () => resize(1));
  byId('font-down').addEventListener('click', () => resize(-1));
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (entry.isIntersecting) {
        document.querySelectorAll('.toc a').forEach(link => link.classList.toggle('active', link.hash === `#${entry.target.id}`));
      }
    }
  }, {rootMargin: '-10% 0px -70% 0px'});
  document.querySelectorAll('main section').forEach(section => observer.observe(section));
})();
