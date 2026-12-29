(function (global) {
  'use strict';

  var ESC_MAP = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  };

  /**
   * Canonical HTML escaper for interpolated UI strings.
   * @param {unknown} value
   * @returns {string}
   */
  function litEsc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return ESC_MAP[ch];
    });
  }

  var FOCUSABLE_SELECTOR = [
    'a[href]',
    'button:not([disabled])',
    'input:not([disabled]):not([type="hidden"])',
    'select:not([disabled])',
    'textarea:not([disabled])',
    'summary',
    '[tabindex]:not([tabindex="-1"])',
  ].join(', ');

  function isVisibleFocusable(el) {
    if (!el || el.hasAttribute('disabled') || el.getAttribute('aria-hidden') === 'true') {
      return false;
    }
    if (typeof el.closest === 'function' && el.closest('[hidden]')) {
      return false;
    }
    if (typeof global.getComputedStyle === 'function') {
      var style = global.getComputedStyle(el);
      if (style && (style.display === 'none' || style.visibility === 'hidden')) {
        return false;
      }
    }
    if (typeof el.getClientRects === 'function' && el.getClientRects().length === 0) {
      return false;
    }
    return true;
  }

  /**
   * Trap Tab / Shift+Tab keyboard focus inside a modal or dialog container.
   * @param {HTMLElement | null} container
   * @param {KeyboardEvent} event
   */
  function litTrapFocus(container, event) {
    if (!container || !event || event.key !== 'Tab') return;
    var nodes = Array.prototype.slice.call(container.querySelectorAll(FOCUSABLE_SELECTOR));
    var focusables = nodes.filter(isVisibleFocusable);
    if (!focusables.length) {
      event.preventDefault();
      return;
    }
    var first = focusables[0];
    var last = focusables[focusables.length - 1];
    var active = document.activeElement;
    if (event.shiftKey) {
      if (active === first || !container.contains(active)) {
        event.preventDefault();
        last.focus();
      }
    } else if (active === last || !container.contains(active)) {
      event.preventDefault();
      first.focus();
    }
  }

  global.litEsc = litEsc;
  global.litTrapFocus = litTrapFocus;
})(window);
