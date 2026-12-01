// ==========================================================================
// AKAI OS ASSISTANT — CONTROLADOR DE LA VENTANA GRANDE (expanded.js)
// Spec 008 + Spec 022: Arrastre Win32, Resize, Colapso, Markdown y Consola
// ==========================================================================

(function() {
  const MAX_DOM_ENTRIES = 400;
  const AUTO_SCROLL_THRESHOLD_PX = 24;
  const COPY_FEEDBACK_MS = 1500;
  const RESTART_CONFIRM_MS = 3000;

  const expandedWindow = document.getElementById('expanded-window');
  const expandedScrollArea = document.getElementById('expanded-scroll-area');
  const expandedContent = document.getElementById('expanded-content');
  const btnCollapse = document.getElementById('btn-collapse');
  const dragHandle = document.getElementById('drag-handle');
  const resizeHandles = document.querySelectorAll('.resize-handle');

  const btnModeConsole = document.getElementById('btn-mode-console');
  const btnModeContent = document.getElementById('btn-mode-content');
  const modeContentDot = document.getElementById('mode-content-dot');

  const btnFilterAll = document.getElementById('btn-filter-all');
  const btnFilterWarn = document.getElementById('btn-filter-warn');
  const btnConsoleCopy = document.getElementById('btn-console-copy');
  const btnConsoleCopyLabel = document.getElementById('btn-console-copy-label');
  const btnConsoleRestart = document.getElementById('btn-console-restart');
  const btnConsoleRestartLabel = document.getElementById('btn-console-restart-label');

  const consoleScrollArea = document.getElementById('console-scroll-area');
  const consoleLogList = document.getElementById('console-log-list');
  const consoleEmptyState = document.getElementById('console-empty-state');
  const btnConsoleJumpBottom = document.getElementById('btn-console-jump-bottom');

  let currentViewMode = 'content'; // 'content' | 'console'
  let hasContentAvailable = false;
  let hasUnreadContent = false;
  let currentFilter = 'all'; // 'all' | 'warn'
  let isAutoScrollEnabled = true;
  let consoleEntries = []; // Array de { data: { id, ts, level, text }, el: HTMLElement | null }

  let copyFeedbackTimer = null;
  let restartConfirmTimer = null;
  let isRestartConfirming = false;

  // Desvanecimiento inteligente de scroll (Smart Scroll Masking)
  function updateScrollMask() {
    if (!expandedScrollArea) return;
    const scrollTop = expandedScrollArea.scrollTop;
    const scrollHeight = expandedScrollArea.scrollHeight;
    const clientHeight = expandedScrollArea.clientHeight;

    if (scrollHeight <= clientHeight + 4) {
      expandedScrollArea.className = 'custom-scroll mask-none';
      return;
    }

    const isAtTop = scrollTop <= 4;
    const isAtBottom = (scrollTop + clientHeight) >= (scrollHeight - 6);

    if (isAtTop) {
      expandedScrollArea.className = 'custom-scroll mask-bottom';
    } else if (isAtBottom) {
      expandedScrollArea.className = 'custom-scroll mask-top';
    } else {
      expandedScrollArea.className = 'custom-scroll mask-both';
    }
  }

  function normalizeLevel(rawLevel) {
    const upper = String(rawLevel || 'INFO').toUpperCase();
    if (upper === 'ERROR' || upper === 'CRITICAL') return 'ERROR';
    if (upper === 'WARNING' || upper === 'WARN') return 'WARNING';
    return 'INFO';
  }

  function formatLevelBadge(level) {
    return level === 'WARNING' ? 'WARN' : level;
  }

  function matchesFilter(entryData) {
    if (currentFilter === 'all') return true;
    const level = normalizeLevel(entryData && entryData.level);
    return level === 'WARNING' || level === 'ERROR';
  }

  function createEntryElement(entryData) {
    const level = normalizeLevel(entryData && entryData.level);
    const row = document.createElement('div');
    row.className = 'console-entry level-' + level.toLowerCase();

    const tsSpan = document.createElement('span');
    tsSpan.className = 'console-ts';
    tsSpan.textContent = entryData && entryData.ts ? String(entryData.ts) : '--:--:--';

    const badgeSpan = document.createElement('span');
    badgeSpan.className = 'console-badge';
    badgeSpan.textContent = formatLevelBadge(level);

    const msgSpan = document.createElement('span');
    msgSpan.className = 'console-msg';
    msgSpan.textContent = (entryData && entryData.text !== undefined && entryData.text !== null)
      ? String(entryData.text)
      : '';

    row.appendChild(tsSpan);
    row.appendChild(badgeSpan);
    row.appendChild(msgSpan);
    return row;
  }

  function updateEmptyState() {
    if (!consoleEmptyState || !consoleLogList) return;
    const isEmpty = consoleLogList.childElementCount === 0;
    consoleEmptyState.hidden = !isEmpty;
    if (isEmpty) {
      consoleEmptyState.textContent = currentFilter === 'warn'
        ? 'Sin avisos ni errores registrados en esta sesión.'
        : 'Sin registros en esta sesión todavía.';
    }
  }

  function updateJumpToBottomButton() {
    if (!btnConsoleJumpBottom || !consoleScrollArea) return;
    const hasOverflow = consoleScrollArea.scrollHeight > (consoleScrollArea.clientHeight + AUTO_SCROLL_THRESHOLD_PX);
    const shouldShow = currentViewMode === 'console' && hasOverflow && !isAutoScrollEnabled;
    btnConsoleJumpBottom.hidden = !shouldShow;
  }

  function scrollToConsoleBottom() {
    if (!consoleScrollArea) return;
    consoleScrollArea.scrollTop = consoleScrollArea.scrollHeight;
    isAutoScrollEnabled = true;
    updateJumpToBottomButton();
  }

  function renderConsoleList() {
    if (!consoleLogList) return;
    consoleLogList.textContent = '';
    const fragment = document.createDocumentFragment();
    for (let i = 0; i < consoleEntries.length; i++) {
      const item = consoleEntries[i];
      if (matchesFilter(item.data)) {
        const el = createEntryElement(item.data);
        item.el = el;
        fragment.appendChild(el);
      } else {
        item.el = null;
      }
    }
    consoleLogList.appendChild(fragment);
    updateEmptyState();
    if (isAutoScrollEnabled) {
      scrollToConsoleBottom();
    } else {
      updateJumpToBottomButton();
    }
  }

  function syncModeSwitcherUI() {
    if (!expandedWindow) return;
    expandedWindow.classList.toggle('mode-console', currentViewMode === 'console');
    expandedWindow.classList.toggle('mode-content', currentViewMode !== 'console');
    expandedWindow.classList.toggle('has-content', hasContentAvailable);

    const isConsole = currentViewMode === 'console';
    if (btnModeConsole) {
      btnModeConsole.classList.toggle('is-active', isConsole);
      btnModeConsole.setAttribute('aria-pressed', isConsole ? 'true' : 'false');
    }
    if (btnModeContent) {
      const canShowContent = !isConsole || hasContentAvailable;
      btnModeContent.hidden = !canShowContent;
      btnModeContent.disabled = !canShowContent;
      btnModeContent.classList.toggle('is-active', !isConsole);
      btnModeContent.setAttribute('aria-pressed', !isConsole ? 'true' : 'false');
    }
    if (modeContentDot) {
      modeContentDot.hidden = !(isConsole && hasContentAvailable && hasUnreadContent);
    }
  }

  function syncFilterButtonsUI() {
    const isAll = currentFilter === 'all';
    if (btnFilterAll) {
      btnFilterAll.classList.toggle('is-active', isAll);
      btnFilterAll.setAttribute('aria-pressed', isAll ? 'true' : 'false');
    }
    if (btnFilterWarn) {
      btnFilterWarn.classList.toggle('is-active', !isAll);
      btnFilterWarn.setAttribute('aria-pressed', !isAll ? 'true' : 'false');
    }
  }

  function resetCopyFeedback() {
    if (copyFeedbackTimer) {
      clearTimeout(copyFeedbackTimer);
      copyFeedbackTimer = null;
    }
    if (btnConsoleCopy) {
      btnConsoleCopy.classList.remove('is-copied');
    }
    if (btnConsoleCopyLabel) {
      btnConsoleCopyLabel.textContent = 'Copiar';
    }
  }

  function showCopiedFeedback() {
    resetCopyFeedback();
    if (btnConsoleCopy) {
      btnConsoleCopy.classList.add('is-copied');
    }
    if (btnConsoleCopyLabel) {
      btnConsoleCopyLabel.textContent = 'Copiado';
    }
    copyFeedbackTimer = setTimeout(resetCopyFeedback, COPY_FEEDBACK_MS);
  }

  function resetRestartConfirmation() {
    if (restartConfirmTimer) {
      clearTimeout(restartConfirmTimer);
      restartConfirmTimer = null;
    }
    isRestartConfirming = false;
    if (btnConsoleRestart) {
      btnConsoleRestart.classList.remove('is-confirming');
    }
    if (btnConsoleRestartLabel) {
      btnConsoleRestartLabel.textContent = 'Reiniciar';
    }
  }

  // Modo Consola en vivo (Spec 022)
  window.enterConsoleMode = function(entries, hasContent) {
    currentViewMode = 'console';
    hasContentAvailable = Boolean(hasContent);
    hasUnreadContent = false;
    resetRestartConfirmation();
    resetCopyFeedback();

    const safeEntries = Array.isArray(entries) ? entries.slice(-MAX_DOM_ENTRIES) : [];
    consoleEntries = safeEntries.map(function(entryData) {
      return { data: entryData, el: null };
    });

    isAutoScrollEnabled = true;
    syncModeSwitcherUI();
    syncFilterButtonsUI();
    renderConsoleList();
    requestAnimationFrame(function() {
      if (currentViewMode === 'console' && isAutoScrollEnabled) {
        scrollToConsoleBottom();
      }
    });
  };

  // Modo Contenido Estructurado (Spec 008 + Spec 022)
  window.enterContentMode = function(htmlContent, hasContent) {
    currentViewMode = 'content';
    const hasHtml = Boolean(htmlContent && String(htmlContent).trim());
    hasContentAvailable = Boolean(hasContent) || hasHtml;
    hasUnreadContent = false;
    resetRestartConfirmation();
    resetCopyFeedback();

    if (expandedContent) {
      if (hasHtml) {
        expandedContent.innerHTML = htmlContent;
      } else {
        expandedContent.innerHTML = '<div class="empty-placeholder">Esperando contenido estructurado...</div>';
      }
    }
    if (expandedScrollArea) {
      expandedScrollArea.scrollTop = 0;
    }
    syncModeSwitcherUI();
    updateJumpToBottomButton();
    requestAnimationFrame(updateScrollMask);
  };

  window.appendConsoleEntries = function(entries) {
    if (currentViewMode !== 'console' || !Array.isArray(entries) || entries.length === 0) {
      return;
    }
    const shouldAutoScroll = isAutoScrollEnabled;
    const fragment = document.createDocumentFragment();

    for (let i = 0; i < entries.length; i++) {
      const entryData = entries[i];
      const item = { data: entryData, el: null };
      consoleEntries.push(item);

      while (consoleEntries.length > MAX_DOM_ENTRIES) {
        const evicted = consoleEntries.shift();
        if (evicted && evicted.el && evicted.el.parentNode === consoleLogList) {
          consoleLogList.removeChild(evicted.el);
        }
        if (evicted) {
          evicted.el = null;
        }
      }

      if (matchesFilter(entryData)) {
        const el = createEntryElement(entryData);
        item.el = el;
        fragment.appendChild(el);
      }
    }

    if (consoleLogList) {
      if (fragment.childNodes.length > 0) {
        consoleLogList.appendChild(fragment);
      }
      while (consoleLogList.childElementCount > MAX_DOM_ENTRIES) {
        consoleLogList.removeChild(consoleLogList.firstElementChild);
      }
    }

    updateEmptyState();
    if (shouldAutoScroll) {
      scrollToConsoleBottom();
    } else {
      updateJumpToBottomButton();
    }
  };

  window.setHasContentAvailable = function(hasContent) {
    const nextAvailable = Boolean(hasContent);
    if (nextAvailable && currentViewMode === 'console') {
      hasUnreadContent = true;
    } else if (!nextAvailable) {
      hasUnreadContent = false;
    }
    hasContentAvailable = nextAvailable;
    syncModeSwitcherUI();
  };

  // Actualizar contenido en caliente (RF-19)
  window.updateExpandedContent = function(htmlContent) {
    if (currentViewMode !== 'content') {
      window.enterContentMode(htmlContent, true);
      return;
    }
    hasContentAvailable = Boolean(htmlContent && String(htmlContent).trim()) || hasContentAvailable;
    hasUnreadContent = false;
    syncModeSwitcherUI();
    if (!expandedContent) return;
    if (htmlContent && htmlContent.trim()) {
      expandedContent.innerHTML = htmlContent;
    }
    if (expandedScrollArea) {
      expandedScrollArea.scrollTop = 0;
    }
    requestAnimationFrame(updateScrollMask);
  };

  // Animaciones de ciclo de vida (RF-30)
  window.collapseToTaskbar = function() {
    resetRestartConfirmation();
    if (expandedWindow) {
      expandedWindow.classList.remove('window-collapsing');
      void expandedWindow.offsetWidth;
      expandedWindow.classList.add('window-collapsing');
    }
  };

  window.emergeFromTaskbar = function() {
    if (expandedWindow) {
      expandedWindow.classList.remove('window-collapsing');
      void expandedWindow.offsetWidth;
    }
  };

  // Sincronización del Modo Deep Focus en Ventana Grande (Spec 014)
  window.setDeepFocus = function(enabled) {
    if (expandedWindow) {
      if (enabled) {
        expandedWindow.classList.add('dock-deep-focus');
      } else {
        expandedWindow.classList.remove('dock-deep-focus');
      }
    }
  };

  // 1. Arrastre nativo Win32 exclusivo desde el tirador de tres puntos (RF-15)
  if (dragHandle) {
    dragHandle.addEventListener('mousedown', function(e) {
      if (e.button !== 0) return;
      e.preventDefault();
      if (window.pywebview && window.pywebview.api && window.pywebview.api.start_drag_expanded) {
        window.pywebview.api.start_drag_expanded();
      }
    });
  }

  // 2. Redimensionamiento nativo Win32 por los 8 bordes y esquinas perimetrales (RF-16)
  resizeHandles.forEach(function(handle) {
    handle.addEventListener('mousedown', function(e) {
      if (e.button !== 0) return;
      e.preventDefault();
      const dir = handle.getAttribute('data-dir');
      if (dir && window.pywebview && window.pywebview.api && window.pywebview.api.start_resize_expanded) {
        window.pywebview.api.start_resize_expanded(dir);
      }
    });
  });

  // 2b. Delegación de clics en enlaces y archivos en Ventana Grande
  if (expandedContent) {
    expandedContent.addEventListener('click', function(e) {
      const link = e.target.closest('a');
      if (link) {
        e.preventDefault();
        const href = link.getAttribute('href');
        if (href && window.pywebview && window.pywebview.api && window.pywebview.api.open_file_or_url) {
          window.pywebview.api.open_file_or_url(href);
        }
      }
    });
  }

  // 3. Conmutador Dual Consola / Contenido (RF-9)
  if (btnModeConsole) {
    btnModeConsole.addEventListener('click', function(e) {
      e.preventDefault();
      if (currentViewMode === 'console') return;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.switch_expanded_mode) {
        window.pywebview.api.switch_expanded_mode('console');
      }
    });
  }

  if (btnModeContent) {
    btnModeContent.addEventListener('click', function(e) {
      e.preventDefault();
      if (currentViewMode === 'content' || !hasContentAvailable) return;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.switch_expanded_mode) {
        window.pywebview.api.switch_expanded_mode('content');
      }
    });
  }

  // 4. Controles de la Consola en vivo (Filtro, Copiar, Reiniciar 2 clics, Ir al final)
  if (btnFilterAll) {
    btnFilterAll.addEventListener('click', function(e) {
      e.preventDefault();
      if (currentFilter === 'all') return;
      currentFilter = 'all';
      isAutoScrollEnabled = true;
      syncFilterButtonsUI();
      renderConsoleList();
    });
  }

  if (btnFilterWarn) {
    btnFilterWarn.addEventListener('click', function(e) {
      e.preventDefault();
      if (currentFilter === 'warn') return;
      currentFilter = 'warn';
      isAutoScrollEnabled = true;
      syncFilterButtonsUI();
      renderConsoleList();
    });
  }

  if (btnConsoleCopy) {
    btnConsoleCopy.addEventListener('click', async function(e) {
      e.preventDefault();
      const visibleLines = [];
      for (let i = 0; i < consoleEntries.length; i++) {
        const d = consoleEntries[i].data;
        if (!matchesFilter(d)) continue;
        const ts = d && d.ts ? String(d.ts) : '--:--:--';
        const lvl = formatLevelBadge(normalizeLevel(d && d.level));
        const txt = (d && d.text !== undefined && d.text !== null) ? String(d.text) : '';
        visibleLines.push('[' + ts + '] [' + lvl + '] ' + txt);
      }
      if (visibleLines.length === 0) {
        return;
      }

      const plainText = visibleLines.join('\n');
      let copied = false;

      if (window.pywebview && window.pywebview.api && window.pywebview.api.copy_text_to_clipboard) {
        try {
          copied = Boolean(await window.pywebview.api.copy_text_to_clipboard(plainText));
        } catch (_) {
          copied = false;
        }
      }

      if (!copied && navigator.clipboard && navigator.clipboard.writeText) {
        try {
          await navigator.clipboard.writeText(plainText);
          copied = true;
        } catch (_) {
          copied = false;
        }
      }

      if (copied) {
        showCopiedFeedback();
      }
    });
  }

  if (btnConsoleRestart) {
    btnConsoleRestart.addEventListener('click', function(e) {
      e.preventDefault();
      if (!isRestartConfirming) {
        isRestartConfirming = true;
        btnConsoleRestart.classList.add('is-confirming');
        if (btnConsoleRestartLabel) {
          btnConsoleRestartLabel.textContent = '¿Confirmar?';
        }
        if (restartConfirmTimer) {
          clearTimeout(restartConfirmTimer);
        }
        restartConfirmTimer = setTimeout(resetRestartConfirmation, RESTART_CONFIRM_MS);
        return;
      }

      resetRestartConfirmation();
      if (window.pywebview && window.pywebview.api && window.pywebview.api.restart_akai_from_ui) {
        window.pywebview.api.restart_akai_from_ui();
      }
    });
  }

  if (btnConsoleJumpBottom) {
    btnConsoleJumpBottom.addEventListener('click', function(e) {
      e.preventDefault();
      scrollToConsoleBottom();
    });
  }

  if (consoleScrollArea) {
    consoleScrollArea.addEventListener('scroll', function() {
      const distanceFromBottom =
        consoleScrollArea.scrollHeight - consoleScrollArea.scrollTop - consoleScrollArea.clientHeight;
      isAutoScrollEnabled = distanceFromBottom <= AUTO_SCROLL_THRESHOLD_PX;
      updateJumpToBottomButton();
    }, { passive: true });
  }

  // 5. Botón de colapso a Dock Compacto (RF-17, RF-10)
  if (btnCollapse) {
    btnCollapse.addEventListener('click', function(e) {
      e.preventDefault();
      resetRestartConfirmation();
      if (window.pywebview && window.pywebview.api && window.pywebview.api.collapse_to_dock) {
        window.pywebview.api.collapse_to_dock();
      }
    });
  }

  // 6. Prioridad de Escape: cerrar solo Consola si está en modo consola; cierre global en modo contenido (RF-10)
  window.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
      if (currentViewMode === 'console') {
        e.preventDefault();
        e.stopPropagation();
        resetRestartConfirmation();
        if (window.pywebview && window.pywebview.api && window.pywebview.api.collapse_to_dock) {
          window.pywebview.api.collapse_to_dock();
        }
        return;
      }
      if (window.pywebview && window.pywebview.api && window.pywebview.api.close_all) {
        window.pywebview.api.close_all();
      }
    }
  });

  // 7. Escuchar eventos de scroll y resize
  if (expandedScrollArea) {
    expandedScrollArea.addEventListener('scroll', updateScrollMask, { passive: true });
  }
  window.addEventListener('resize', function() {
    updateScrollMask();
    if (currentViewMode === 'console') {
      if (isAutoScrollEnabled) {
        scrollToConsoleBottom();
      } else if (consoleScrollArea) {
        const dist = consoleScrollArea.scrollHeight - consoleScrollArea.scrollTop - consoleScrollArea.clientHeight;
        isAutoScrollEnabled = dist <= AUTO_SCROLL_THRESHOLD_PX;
        updateJumpToBottomButton();
      }
    }
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function() {
      syncModeSwitcherUI();
      updateScrollMask();
    });
  } else {
    syncModeSwitcherUI();
    updateScrollMask();
  }

  console.log("[Akai expanded.js] Controlador dual de ventana grande inicializado.");
})();
