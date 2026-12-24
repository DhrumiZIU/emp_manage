/* Adds a show/hide (eye) button to every password input on the page. */
(function () {
  var EYE = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>';
  var EYE_OFF = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0112 20c-7 0-11-8-11-8a18.45 18.45 0 015.06-5.94M9.9 4.24A9.12 9.12 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.16 3.19m-6.72-1.07a3 3 0 11-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';

  var css = document.createElement('style');
  css.textContent =
    '.pw-toggle-wrap{position:relative;display:block;width:100%}' +
    '.pw-toggle-wrap input{padding-right:44px !important}' +
    '.pw-toggle-btn{position:absolute;top:50%;right:8px;transform:translateY(-50%);width:30px;height:30px;' +
    'display:flex;align-items:center;justify-content:center;border:none;background:none;cursor:pointer;' +
    'color:#94a3b8;border-radius:6px;padding:0;transition:color .15s,background .15s}' +
    '.pw-toggle-btn:hover{color:#2563eb;background:#eff6ff}' +
    '.pw-toggle-btn:focus-visible{outline:2px solid #2563eb;outline-offset:1px}' +
    '.pw-toggle-btn.on{color:#2563eb}';
  document.head.appendChild(css);

  function attach(input) {
    if (input.dataset.pwToggle) return;
    input.dataset.pwToggle = '1';
    var wrap = document.createElement('div');
    wrap.className = 'pw-toggle-wrap';
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'pw-toggle-btn';
    btn.setAttribute('aria-label', 'Show password');
    btn.title = 'Show password';
    btn.innerHTML = EYE_OFF; // password hidden -> crossed-out eye
    btn.addEventListener('click', function () {
      var show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      btn.innerHTML = show ? EYE : EYE_OFF; // visible -> open eye, hidden -> crossed-out eye
      btn.classList.toggle('on', show);
      var label = show ? 'Hide password' : 'Show password';
      btn.setAttribute('aria-label', label);
      btn.title = label;
      input.focus();
    });
    wrap.appendChild(btn);
  }

  function init() {
    document.querySelectorAll('input[type="password"]').forEach(attach);
    // Always go back to hidden when a form is submitted/dialog closed isn't needed: page reloads on submit.
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
