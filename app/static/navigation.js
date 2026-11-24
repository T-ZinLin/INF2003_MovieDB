/* Without JavaScript every navigation link remains visible. */
(() => {
  const nav = document.querySelector('.main-nav');
  const button = nav.querySelector('.menu-toggle');
  const links = document.getElementById('primary-links');
  const mobile = window.matchMedia('(max-width: 991px)');
  const close = () => button.setAttribute('aria-expanded', 'false');
  button.hidden = false;
  nav.classList.add('nav-ready');
  button.addEventListener('click', () => {
    button.setAttribute('aria-expanded', String(button.getAttribute('aria-expanded') !== 'true'));
  });
  nav.addEventListener('keydown', event => {
    if (event.key === 'Escape' && mobile.matches && button.getAttribute('aria-expanded') === 'true') {
      close();
      button.focus();
    }
  });
  mobile.addEventListener('change', () => {
    if (mobile.matches && links.contains(document.activeElement)) button.focus();
    if (!mobile.matches && document.activeElement === button) links.querySelector('a').focus();
    close();
  });
})();
