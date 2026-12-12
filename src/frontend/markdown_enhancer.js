/* ==========================================================================
   AKAI OS ASSISTANT — SHARED RICH MARKDOWN & OFFLINE KATEX ENHANCER
   Spec 030: Delegación de copiado Win32, checklists efímeros y KaTeX seguro
   ========================================================================== */
(function() {
  'use strict';

  const IGNORED_TAGS = new Set([
    'SCRIPT', 'NOSCRIPT', 'STYLE', 'TEXTAREA', 'PRE', 'CODE', 'OPTION'
  ]);
  const IGNORED_CLASSES = [
    'code-block', 'code-header', 'code-content', 'inline-code', 'katex', 'akai-no-math'
  ];
  const CURRENCY_PROSE_RE = /^\d+(?:[.,]\d+)?(?:\s+[a-zA-ZáéíóúñÁÉÍÓÚÑ]{2,}.*|\s*\|.*)$/;
  const ASCII_ALNUM_RE = /^[0-9A-Za-z]$/;

  function isValidInlineMath(inner, beforeChar, afterChar) {
    if (!inner || inner.indexOf('\n') !== -1) {
      return false;
    }
    const first = inner.charAt(0);
    const last = inner.charAt(inner.length - 1);
    if (first === ' ' || first === '\t' || first === '$') {
      return false;
    }
    if (last === ' ' || last === '\t' || last === '\\') {
      return false;
    }
    if (beforeChar && (beforeChar === '\\' || ASCII_ALNUM_RE.test(beforeChar))) {
      return false;
    }
    if (afterChar && ASCII_ALNUM_RE.test(afterChar)) {
      return false;
    }
    if (/^\d/.test(inner) && CURRENCY_PROSE_RE.test(inner)) {
      return false;
    }
    return true;
  }

  async function copyTextWithFallback(text) {
    const payload = typeof text === 'string' ? text : String(text || '');
    if (
      window.pywebview &&
      window.pywebview.api &&
      typeof window.pywebview.api.copy_text_to_clipboard === 'function'
    ) {
      try {
        const ok = await window.pywebview.api.copy_text_to_clipboard(payload);
        if (ok) {
          return true;
        }
      } catch (_) {}
    }
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      try {
        await navigator.clipboard.writeText(payload);
        return true;
      } catch (_) {}
    }
    return false;
  }

  const SVG_NS = 'http://www.w3.org/2000/svg';

  function createCopyIconSvg(isCopied) {
    const svg = document.createElementNS(SVG_NS, 'svg');
    svg.setAttribute('class', 'code-copy-icon');
    svg.setAttribute('width', '13');
    svg.setAttribute('height', '13');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', isCopied ? '2.2' : '2');
    svg.setAttribute('stroke-linecap', 'round');
    svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('aria-hidden', 'true');

    if (isCopied) {
      const poly = document.createElementNS(SVG_NS, 'polyline');
      poly.setAttribute('points', '20 6 9 17 4 12');
      svg.appendChild(poly);
    } else {
      const rect = document.createElementNS(SVG_NS, 'rect');
      rect.setAttribute('x', '9');
      rect.setAttribute('y', '9');
      rect.setAttribute('width', '13');
      rect.setAttribute('height', '13');
      rect.setAttribute('rx', '2');
      rect.setAttribute('ry', '2');
      const path = document.createElementNS(SVG_NS, 'path');
      path.setAttribute('d', 'M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1');
      svg.appendChild(rect);
      svg.appendChild(path);
    }
    return svg;
  }

  function showCopyFeedback(copyBtn) {
    if (!copyBtn) {
      return;
    }
    if (copyBtn._akaiCopyTimer) {
      clearTimeout(copyBtn._akaiCopyTimer);
      copyBtn._akaiCopyTimer = null;
    }
    copyBtn.classList.add('is-copied');
    const label = copyBtn.querySelector('.code-copy-label');
    const icon = copyBtn.querySelector('.code-copy-icon');
    if (label) {
      label.textContent = 'Copiado';
    }
    if (icon && icon.parentNode) {
      icon.parentNode.replaceChild(createCopyIconSvg(true), icon);
    }
    copyBtn._akaiCopyTimer = setTimeout(function() {
      copyBtn._akaiCopyTimer = null;
      copyBtn.classList.remove('is-copied');
      if (label) {
        label.textContent = 'Copiar';
      }
      const currentIcon = copyBtn.querySelector('.code-copy-icon');
      if (currentIcon && currentIcon.parentNode) {
        currentIcon.parentNode.replaceChild(createCopyIconSvg(false), currentIcon);
      }
    }, 1600);
  }

  function toggleChecklistItem(item) {
    if (!item) {
      return;
    }
    const nextChecked = item.getAttribute('data-checked') !== 'true';
    item.setAttribute('data-checked', nextChecked ? 'true' : 'false');
    item.classList.toggle('is-checked', nextChecked);
    const btn = item.querySelector(':scope > .akai-check-btn') || item.querySelector('.akai-check-btn');
    if (btn) {
      btn.setAttribute('aria-checked', nextChecked ? 'true' : 'false');
    }
  }

  function getInnerWidth(el) {
    if (!el) {
      return 0;
    }
    const cw = el.clientWidth || 0;
    if (cw <= 0) {
      return 0;
    }
    try {
      const cs = window.getComputedStyle(el);
      const padL = parseFloat(cs.paddingLeft) || 0;
      const padR = parseFloat(cs.paddingRight) || 0;
      return Math.max(0, cw - padL - padR);
    } catch (_) {
      return cw;
    }
  }

  function updateScrollableInlineMath(containerEl) {
    if (!containerEl) {
      return;
    }
    const inlineSpans = containerEl.querySelectorAll('.akai-inline-math');
    if (!inlineSpans.length) {
      return;
    }
    for (let i = 0; i < inlineSpans.length; i++) {
      const span = inlineSpans[i];
      span.classList.remove('is-scrollable');
    }
    for (let i = 0; i < inlineSpans.length; i++) {
      const span = inlineSpans[i];
      if (span.closest('.akai-table')) {
        continue;
      }
      const blockEl =
        span.closest('p, li, blockquote, .callout-body, .card-content') || containerEl;
      const availWidth = getInnerWidth(blockEl);
      if (availWidth <= 0) {
        continue;
      }
      const katexEl = span.querySelector('.katex') || span;
      const mathWidth = Math.ceil(katexEl.getBoundingClientRect().width);
      if (mathWidth > Math.floor(availWidth)) {
        span.classList.add('is-scrollable');
      }
    }
  }

  function scheduleInlineMathOverflowCheck(containerEl) {
    if (!containerEl) {
      return;
    }
    if (containerEl._akaiMathRaf) {
      cancelAnimationFrame(containerEl._akaiMathRaf);
    }
    containerEl._akaiMathRaf = requestAnimationFrame(function() {
      containerEl._akaiMathRaf = null;
      updateScrollableInlineMath(containerEl);
    });
  }

  function bindDelegatedEvents(containerEl) {
    if (!containerEl || containerEl.dataset.akaiEnhancerBound === '1') {
      return;
    }
    containerEl.dataset.akaiEnhancerBound = '1';

    if (typeof window.ResizeObserver === 'function') {
      try {
        const ro = new window.ResizeObserver(function() {
          scheduleInlineMathOverflowCheck(containerEl);
        });
        ro.observe(containerEl);
        containerEl._akaiResizeObserver = ro;
      } catch (_) {}
    }

    containerEl.addEventListener('click', function(event) {
      const target = event.target;
      if (!target || typeof target.closest !== 'function') {
        return;
      }

      const copyBtn = target.closest('.code-copy-btn');
      if (copyBtn && containerEl.contains(copyBtn)) {
        event.preventDefault();
        event.stopPropagation();
        const block = copyBtn.closest('.code-block');
        const codeEl = block ? block.querySelector('.code-content code') : null;
        if (!codeEl) {
          return;
        }
        const plainCode = codeEl.textContent || '';
        copyTextWithFallback(plainCode).then(function(copied) {
          if (copied) {
            showCopyFeedback(copyBtn);
          }
        });
        return;
      }

      const checkBtn = target.closest('.akai-check-btn');
      if (checkBtn && containerEl.contains(checkBtn)) {
        event.preventDefault();
        event.stopPropagation();
        toggleChecklistItem(checkBtn.closest('.akai-check-item'));
        return;
      }

      const checkItem = target.closest('.akai-check-item');
      if (checkItem && containerEl.contains(checkItem)) {
        if (target.closest('a') || target.closest('code') || target.closest('.code-block')) {
          return;
        }
        const sel = window.getSelection ? window.getSelection() : null;
        if (sel && String(sel).length > 0) {
          return;
        }
        event.preventDefault();
        event.stopPropagation();
        toggleChecklistItem(checkItem);
      }
    });
  }

  function isIgnoredAncestor(node, rootEl) {
    let cur = node.parentElement;
    while (cur && cur !== rootEl) {
      if (IGNORED_TAGS.has(cur.tagName)) {
        return true;
      }
      if (cur.classList) {
        for (let i = 0; i < IGNORED_CLASSES.length; i++) {
          if (cur.classList.contains(IGNORED_CLASSES[i])) {
            return true;
          }
        }
      }
      cur = cur.parentElement;
    }
    return false;
  }

  function renderInlineDollarNode(textNode) {
    const text = textNode.nodeValue || '';
    if (text.indexOf('$') === -1) {
      return;
    }

    const fragment = document.createDocumentFragment();
    let pos = 0;
    let lastAppended = 0;
    let renderedAny = false;
    const len = text.length;

    while (pos < len) {
      const dollarIdx = text.indexOf('$', pos);
      if (dollarIdx === -1) {
        break;
      }
      const beforeChar = dollarIdx > 0 ? text.charAt(dollarIdx - 1) : '';
      if (beforeChar === '\\') {
        pos = dollarIdx + 1;
        continue;
      }
      if (dollarIdx + 1 < len && text.charAt(dollarIdx + 1) === '$') {
        pos = dollarIdx + 2;
        continue;
      }

      const nlIdx = text.indexOf('\n', dollarIdx + 1);
      const limit = nlIdx === -1 ? len : nlIdx;
      const closeIdx = text.indexOf('$', dollarIdx + 1);
      if (closeIdx === -1 || closeIdx >= limit) {
        pos = dollarIdx + 1;
        continue;
      }

      const inner = text.slice(dollarIdx + 1, closeIdx);
      const afterChar = closeIdx + 1 < len ? text.charAt(closeIdx + 1) : '';
      if (!isValidInlineMath(inner, beforeChar, afterChar)) {
        pos = dollarIdx + 1;
        continue;
      }

      if (dollarIdx > lastAppended) {
        fragment.appendChild(document.createTextNode(text.slice(lastAppended, dollarIdx)));
      }

      const span = document.createElement('span');
      span.className = 'akai-inline-math';
      try {
        window.katex.render(inner, span, {
          displayMode: false,
          throwOnError: false,
          strict: 'ignore',
          errorColor: '#E5E4E2'
        });
        fragment.appendChild(span);
        renderedAny = true;
      } catch (_) {
        fragment.appendChild(document.createTextNode(text.slice(dollarIdx, closeIdx + 1)));
      }

      lastAppended = closeIdx + 1;
      pos = closeIdx + 1;
    }

    if (!renderedAny || !textNode.parentNode) {
      return;
    }
    if (lastAppended < len) {
      fragment.appendChild(document.createTextNode(text.slice(lastAppended)));
    }
    textNode.parentNode.replaceChild(fragment, textNode);
  }

  function renderMathSafe(containerEl) {
    if (!containerEl) {
      return;
    }
    if (typeof window.renderMathInElement === 'function') {
      try {
        window.renderMathInElement(containerEl, {
          delimiters: [
            { left: '$$', right: '$$', display: true },
            { left: '\\[', right: '\\]', display: true },
            { left: '\\(', right: '\\)', display: false }
          ],
          ignoredTags: ['script', 'noscript', 'style', 'textarea', 'pre', 'code', 'option'],
          ignoredClasses: IGNORED_CLASSES,
          throwOnError: false,
          strict: 'ignore',
          errorColor: '#E5E4E2'
        });
      } catch (_) {}
    }

    if (typeof window.katex === 'undefined' || typeof window.katex.render !== 'function') {
      return;
    }

    try {
      const walker = document.createTreeWalker(
        containerEl,
        NodeFilter.SHOW_TEXT,
        {
          acceptNode: function(node) {
            if (!node.nodeValue || node.nodeValue.indexOf('$') === -1) {
              return NodeFilter.FILTER_SKIP;
            }
            if (isIgnoredAncestor(node, containerEl)) {
              return NodeFilter.FILTER_REJECT;
            }
            return NodeFilter.FILTER_ACCEPT;
          }
        }
      );

      const textNodes = [];
      let current = walker.nextNode();
      while (current) {
        textNodes.push(current);
        current = walker.nextNode();
      }
      for (let i = 0; i < textNodes.length; i++) {
        renderInlineDollarNode(textNodes[i]);
      }
    } catch (_) {}
  }

  function enhance(containerEl) {
    if (!containerEl) {
      return;
    }
    bindDelegatedEvents(containerEl);
    renderMathSafe(containerEl);
    updateScrollableInlineMath(containerEl);
    scheduleInlineMathOverflowCheck(containerEl);
  }

  window.AkaiMarkdownEnhancer = {
    enhance: enhance,
    renderMathSafe: renderMathSafe,
    updateScrollableInlineMath: updateScrollableInlineMath,
    isValidInlineMath: isValidInlineMath,
    copyTextWithFallback: copyTextWithFallback
  };
})();
