/* One hoverable, dismissible tooltip shared by all exact-value buttons. */
(() => {
  const tooltip = document.createElement('span');
  tooltip.id = 'exact-value-tooltip';
  tooltip.className = 'exact-value-tooltip';
  tooltip.setAttribute('role', 'tooltip');
  tooltip.hidden = true;
  document.body.append(tooltip);
  let active = null;
  let pinned = false;
  let closeTimer;

  const hide = () => {
    clearTimeout(closeTimer);
    active?.removeAttribute('aria-describedby');
    active = null;
    pinned = false;
    tooltip.hidden = true;
  };
  const position = () => {
    if (!active) return;
    const rect = active.getBoundingClientRect();
    if (document.activeElement !== active &&
        (rect.bottom < 0 || rect.top > innerHeight || rect.right < 0 || rect.left > innerWidth)) {
      hide();
      return;
    }
    const width = tooltip.offsetWidth;
    const height = tooltip.offsetHeight;
    tooltip.style.left = `${Math.max(8, Math.min(rect.left, innerWidth - width - 8))}px`;
    // Touching the button edge keeps the tooltip reachable with a pointer.
    const top = rect.bottom + height <= innerHeight - 8 ? rect.bottom : rect.top - height;
    tooltip.style.top = `${Math.max(8, Math.min(top, innerHeight - height - 8))}px`;
  };
  const show = button => {
    clearTimeout(closeTimer);
    if (active !== button) hide();
    active = button;
    tooltip.classList.toggle('money-value', Boolean(button.closest('.money-value, .financial-summary-card, .film-financial-facts, .rank-money')));
    tooltip.textContent = button.dataset.tip || `Exact value: ${button.dataset.exact}`;
    tooltip.hidden = false;
    button.setAttribute('aria-describedby', tooltip.id);
    position();
  };
  const leave = event => {
    if (active && !pinned && document.activeElement !== active &&
        !active.contains(event.relatedTarget) && !tooltip.contains(event.relatedTarget)) {
      // Allow crossing the small gap caused by a card's hover animation.
      closeTimer = setTimeout(hide, 150);
    }
  };

  document.querySelectorAll('.exact-value, .info-tip').forEach(button => {
    // Avoid duplicate native/custom tooltips; title remains a no-JS fallback.
    button.querySelector('[title]')?.removeAttribute('title');
    if (button.dataset.tip) button.removeAttribute('title');
    button.addEventListener('pointerenter', event => {
      if (event.pointerType !== 'touch') show(button);
    });
    button.addEventListener('pointerleave', leave);
    button.addEventListener('focus', () => show(button));
    button.addEventListener('blur', () => { if (active === button) hide(); });
    button.addEventListener('click', () => {
      if (active === button && pinned) hide();
      else { show(button); pinned = true; }
    });
  });
  tooltip.addEventListener('pointerenter', () => clearTimeout(closeTimer));
  tooltip.addEventListener('pointerleave', leave);
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && active) hide();
  });
  document.addEventListener('pointerdown', event => {
    if (active && !active.contains(event.target) && !tooltip.contains(event.target)) hide();
  });
  window.addEventListener('resize', hide);
  document.addEventListener('scroll', position, true);
})();
