/* Visual preferences only: independent of colour mode, accounts and cart state. */
(() => {
  const root = document.documentElement;
  const key = 'lusar-style';
  const styles = ['classic', 'signature', 'palace', 'future'];
  const valid = value => styles.includes(value) ? value : 'classic';
  try { root.dataset.style = valid(localStorage.getItem(key)); }
  catch { root.dataset.style = 'classic'; }

  document.addEventListener('DOMContentLoaded', () => {
    const theme = document.querySelector('#theme-toggle');
    if (!theme) return;
    const labels = {
      ru: ['Оформление', 'Классический', 'Фирменный', 'Дворец', 'Будущее', 'Закрыть'],
      hy: ['Ձևավորում', 'Դասական', 'Ֆիրմային', 'Պալատ', 'Ապագա', 'Փակել'],
      en: ['Appearance', 'Classic', 'Signature', 'Palace', 'Future', 'Close']
    };
    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.id = 'style-toggle';
    trigger.className = theme.className;
    trigger.innerHTML = '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><path d="m17.5 13 4.5 4.5-4.5 4.5-4.5-4.5Z"/></svg>';
    trigger.setAttribute('aria-controls', 'style-panel');
    trigger.setAttribute('aria-expanded', 'false');
    trigger.setAttribute('aria-haspopup', 'dialog');
    theme.after(trigger);
    const panel = document.createElement('section');
    panel.id = 'style-panel';
    panel.className = 'style-panel';
    panel.hidden = true;
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-labelledby', 'style-heading');
    panel.innerHTML = '<div class="style-panel-heading"><h2 id="style-heading"></h2><button type="button" class="style-close">×</button></div><div class="style-options" role="radiogroup" aria-labelledby="style-heading"></div>';
    document.body.append(panel);
    const options = styles.map(style => {
      const button = document.createElement('button');
      button.type = 'button';
      button.dataset.styleChoice = style;
      button.setAttribute('role', 'radio');
      button.innerHTML = '<span class="style-swatch" aria-hidden="true"><i></i><i></i><i></i></span><span class="style-name"></span><span class="style-check" aria-hidden="true">✓</span>';
      panel.querySelector('.style-options').append(button);
      return button;
    });
    function sync() {
      const text = labels[root.lang] || labels.ru;
      trigger.title = text[0];
      trigger.setAttribute('aria-label', text[0] + ': ' + text[styles.indexOf(root.dataset.style) + 1]);
      panel.querySelector('h2').textContent = text[0];
      panel.querySelector('.style-close').setAttribute('aria-label', text[5]);
      options.forEach((button, index) => {
        const active = button.dataset.styleChoice === root.dataset.style;
        button.setAttribute('aria-checked', String(active));
        button.tabIndex = active ? 0 : -1;
        button.querySelector('.style-name').textContent = text[index + 1];
      });
    }
    function select(style) {
      root.dataset.style = valid(style);
      try { localStorage.setItem(key, root.dataset.style); } catch {}
      sync();
    }
    function close(restore = false) {
      panel.hidden = true;
      trigger.setAttribute('aria-expanded', 'false');
      if (restore) trigger.focus();
    }
    trigger.addEventListener('click', () => {
      if (!panel.hidden) return close(true);
      panel.hidden = false;
      trigger.setAttribute('aria-expanded', 'true');
      options[styles.indexOf(root.dataset.style)].focus();
    });
    options.forEach((button, index) => {
      button.addEventListener('click', () => select(styles[index]));
      button.addEventListener('keydown', event => {
        let next;
        if (['ArrowRight', 'ArrowDown'].includes(event.key)) next = (index + 1) % styles.length;
        if (['ArrowLeft', 'ArrowUp'].includes(event.key)) next = (index + styles.length - 1) % styles.length;
        if (event.key === 'Home') next = 0;
        if (event.key === 'End') next = styles.length - 1;
        if (next === undefined) return;
        event.preventDefault(); select(styles[next]); options[next].focus();
      });
    });
    panel.querySelector('.style-close').addEventListener('click', () => close(true));
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !panel.hidden) { event.preventDefault(); close(true); }
    });
    document.addEventListener('pointerdown', event => {
      if (!panel.contains(event.target) && !trigger.contains(event.target)) close();
    });
    panel.addEventListener('focusout', event => {
      if (event.relatedTarget && !panel.contains(event.relatedTarget) && event.relatedTarget !== trigger) close();
    });
    document.addEventListener('lusar-language-change', sync);
    window.addEventListener('storage', event => {
      if (event.key === key || event.key === null) { root.dataset.style = valid(event.newValue); sync(); }
    });
    sync();
  });
})();
