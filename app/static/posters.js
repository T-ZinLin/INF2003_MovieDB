/* Remote TMDB images fall back to local assets when they fail (e.g. offline).
   data-fallback="<url>"  swap to the local placeholder poster
   data-fallback="remove" drop a decorative backdrop and show the plain header */
(() => {
  const fail = img => {
    const fallback = img.dataset.fallback;
    if (!fallback || img.dataset.failed) return;
    img.dataset.failed = 'true';
    if (fallback === 'remove') {
      img.closest('.has-backdrop')?.classList.remove('has-backdrop');
      img.remove();
      return;
    }
    img.alt = '';
    img.removeAttribute('srcset');
    img.src = fallback;
    img.closest('.poster')?.classList.add('is-fallback');
  };
  // Capture phase: image errors do not bubble.
  document.addEventListener('error', event => {
    if (event.target instanceof HTMLImageElement) fail(event.target);
  }, true);
  // Images that already failed before this deferred script ran.
  document.querySelectorAll('img[data-fallback]').forEach(img => {
    if (img.complete && img.naturalWidth === 0 && img.getAttribute('src')) fail(img);
  });
})();
