/* Loading feedback for search, filter and analytics forms (presentation only).
   On submit: the button is disabled and shows a spinner with "Running…", a
   polite status announces it, and the results area shows a skeleton until the
   next page loads. Without JavaScript the forms submit exactly as before. */
(() => {
  const FORMS = 'form.catalogue-controls, form.report-controls';
  const RESULTS = '.search-results, .report-results, .report-state';

  const skeleton = () => {
    const block = document.createElement('div');
    block.className = 'results-skeleton';
    block.setAttribute('aria-hidden', 'true');
    block.innerHTML = '<span></span>'.repeat(4);
    return block;
  };

  document.querySelectorAll(FORMS).forEach(form => {
    const status = document.createElement('p');
    status.className = 'visually-hidden';
    status.setAttribute('role', 'status');
    form.append(status);

    form.addEventListener('submit', event => {
      if (form.dataset.running) { event.preventDefault(); return; }  // no double submits
      const button = event.submitter || form.querySelector('[type="submit"]');
      form.dataset.running = 'true';
      if (button) {
        button.dataset.label = button.innerHTML;
        button.innerHTML = '<span class="spinner" aria-hidden="true"></span>Running…';
        // Disable after the submission has been captured.
        setTimeout(() => { button.disabled = true; });
      }
      status.textContent = 'Running…';
      const results = document.querySelector(RESULTS);
      const block = skeleton();
      if (results) {
        results.classList.add('is-loading');
        results.setAttribute('aria-busy', 'true');
        results.append(block);
      } else {
        form.after(block);
      }
    });
  });

  // Back/forward cache: return the form to its normal state.
  window.addEventListener('pageshow', event => {
    if (!event.persisted) return;
    document.querySelectorAll(FORMS).forEach(form => {
      delete form.dataset.running;
      form.querySelectorAll('[data-label]').forEach(button => {
        button.innerHTML = button.dataset.label;
        button.disabled = false;
      });
      form.querySelector('[role="status"]').textContent = '';
    });
    document.querySelectorAll('.results-skeleton').forEach(block => block.remove());
    document.querySelectorAll('.is-loading').forEach(area => { area.classList.remove('is-loading'); area.removeAttribute('aria-busy'); });
  });
})();
