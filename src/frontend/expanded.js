// ==========================================================================
// AKAI OS ASSISTANT — CONTROLADOR DE LA VENTANA GRANDE (expanded.js)
// Spec 008 + Spec 022 + Spec 023: Consola en Vivo, Visor de Tokens y Contenido
// ==========================================================================

(function() {
  const MAX_DOM_ENTRIES = 400;
  const AUTO_SCROLL_THRESHOLD_PX = 24;
  const COPY_FEEDBACK_MS = 1500;
  const RESTART_CONFIRM_MS = 3000;
  const RING_RADIUS = 54;
  const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS;
  const SEVERITY_LABELS_ES = {
    optimal: 'Óptimo',
    warning: 'Precaución',
    critical: 'Crítico',
    unknown: 'Sin conexión'
  };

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
  const btnFilterTokens = document.getElementById('btn-filter-tokens');
  const btnFilterRoutines = document.getElementById('btn-filter-routines');
  const btnConsoleCopy = document.getElementById('btn-console-copy');
  const btnConsoleCopyLabel = document.getElementById('btn-console-copy-label');
  const btnConsoleRefresh = document.getElementById('btn-console-refresh');
  const btnConsoleRestart = document.getElementById('btn-console-restart');
  const btnConsoleRestartLabel = document.getElementById('btn-console-restart-label');

  const consoleScrollArea = document.getElementById('console-scroll-area');
  const consoleLogList = document.getElementById('console-log-list');
  const consoleEmptyState = document.getElementById('console-empty-state');
  const btnConsoleJumpBottom = document.getElementById('btn-console-jump-bottom');

  const consoleTokensView = document.getElementById('console-tokens-view');
  const tokensGroupTitle = document.getElementById('tokens-group-title');
  const tokensGroupSubtitle = document.getElementById('tokens-group-subtitle');
  const tokensCooldownBadge = document.getElementById('tokens-cooldown-badge');
  const tokensOverallBadge = document.getElementById('tokens-overall-badge');
  const tokensLoadingState = document.getElementById('tokens-loading-state');
  const tokensErrorBanner = document.getElementById('tokens-error-banner');
  const tokensErrorText = document.getElementById('tokens-error-text');
  const btnTokensRetry = document.getElementById('btn-tokens-retry');
  const tokensStage = document.getElementById('tokens-stage');
  const tokensLastUpdated = document.getElementById('tokens-last-updated');
  const tokensCostNote = document.getElementById('tokens-cost-note');

  const consoleRoutinesView = document.getElementById('console-routines-view');
  const routinesSubtitle = document.getElementById('routines-subtitle');
  const routinesModulePill = document.getElementById('routines-module-pill');
  const btnRoutinesEnableAll = document.getElementById('btn-routines-enable-all');
  const btnRoutinesDisableAll = document.getElementById('btn-routines-disable-all');
  const routinesPausedBanner = document.getElementById('routines-paused-banner');
  const btnRoutinesEnableModule = document.getElementById('btn-routines-enable-module');
  const routinesEmptyState = document.getElementById('routines-empty-state');
  const routinesList = document.getElementById('routines-list');
  const routinesFooterSummary = document.getElementById('routines-footer-summary');

  const STEP_TYPE_LABELS = {
    app: 'App',
    file: 'Archivo',
    url: 'URL',
    scene: 'Escena',
    wait: 'Pausa',
    display: 'Pantalla'
  };

  const tokenBayRefs = {
    'gemini-5h': {
      bay: document.getElementById('tokens-bay-5h'),
      arc: document.getElementById('tokens-arc-5h'),
      pct: document.getElementById('tokens-pct-5h'),
      used: document.getElementById('tokens-used-5h'),
      countdown: document.getElementById('tokens-countdown-5h'),
      reset: document.getElementById('tokens-reset-5h')
    },
    'gemini-weekly': {
      bay: document.getElementById('tokens-bay-weekly'),
      arc: document.getElementById('tokens-arc-weekly'),
      pct: document.getElementById('tokens-pct-weekly'),
      used: document.getElementById('tokens-used-weekly'),
      countdown: document.getElementById('tokens-countdown-weekly'),
      reset: document.getElementById('tokens-reset-weekly')
    }
  };

  let currentViewMode = 'content'; // 'content' | 'console'
  let hasContentAvailable = false;
  let hasUnreadContent = false;
  let currentConsoleTab = 'all'; // 'all' | 'warn' | 'tokens' | 'routines'
  let isAutoScrollEnabled = true;
  let consoleEntries = []; // Array de { data: { id, ts, level, text }, el: HTMLElement | null }

  let copyFeedbackTimer = null;
  let restartConfirmTimer = null;
  let isRestartConfirming = false;

  let tokensCountdownTimer = null;
  let lastTokensSnapshot = null;
  let isTokensRequestPending = false;
  let lastRoutinesCatalog = null;
  let isRoutinesRequestPending = false;
  let isRoutinesMutationPending = false;
  const activeBucketsState = {
    'gemini-5h': null,
    'gemini-weekly': null
  };

  let expandedTransitionEpoch = 0;
  let expandedCollapseTimer = null;

  function applyStaggerToCards(rootEl) {
    if (!rootEl) return;
    const cards = rootEl.querySelectorAll('.cards-container .card');
    cards.forEach(function(card, idx) {
      card.style.setProperty('--card-i', String(Math.min(idx, 7)));
    });
  }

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
    if (currentConsoleTab === 'warn') {
      const level = normalizeLevel(entryData && entryData.level);
      return level === 'WARNING' || level === 'ERROR';
    }
    return true;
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
      consoleEmptyState.textContent = currentConsoleTab === 'warn'
        ? 'Sin avisos ni errores registrados en esta sesión.'
        : 'Sin registros en esta sesión todavía.';
    }
  }

  function updateJumpToBottomButton() {
    if (!btnConsoleJumpBottom || !consoleScrollArea) return;
    if (currentConsoleTab === 'tokens' || currentConsoleTab === 'routines') {
      btnConsoleJumpBottom.hidden = true;
      return;
    }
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
    const isAll = currentConsoleTab === 'all';
    const isWarn = currentConsoleTab === 'warn';
    const isTokens = currentConsoleTab === 'tokens';
    const isRoutines = currentConsoleTab === 'routines';
    const isSpecialTab = isTokens || isRoutines;

    if (btnFilterAll) {
      btnFilterAll.classList.toggle('is-active', isAll);
      btnFilterAll.setAttribute('aria-pressed', isAll ? 'true' : 'false');
    }
    if (btnFilterWarn) {
      btnFilterWarn.classList.toggle('is-active', isWarn);
      btnFilterWarn.setAttribute('aria-pressed', isWarn ? 'true' : 'false');
    }
    if (btnFilterTokens) {
      btnFilterTokens.classList.toggle('is-active', isTokens);
      btnFilterTokens.setAttribute('aria-pressed', isTokens ? 'true' : 'false');
    }
    if (btnFilterRoutines) {
      btnFilterRoutines.classList.toggle('is-active', isRoutines);
      btnFilterRoutines.setAttribute('aria-pressed', isRoutines ? 'true' : 'false');
    }
    if (expandedWindow) {
      expandedWindow.classList.toggle('is-tokens-tab', isTokens);
      expandedWindow.classList.toggle('is-routines-tab', isRoutines);
    }
    if (btnConsoleCopy) {
      btnConsoleCopy.hidden = isSpecialTab;
    }
    if (btnConsoleRefresh) {
      btnConsoleRefresh.hidden = !isSpecialTab;
      btnConsoleRefresh.title = isRoutines
        ? 'Actualizar estado de rutinas (0 tokens)'
        : 'Actualizar lectura de cuota (0 tokens)';
    }
    if (consoleScrollArea) {
      consoleScrollArea.hidden = isSpecialTab;
    }
    if (consoleTokensView) {
      consoleTokensView.hidden = !isTokens;
    }
    if (consoleRoutinesView) {
      consoleRoutinesView.hidden = !isRoutines;
    }
    updateJumpToBottomButton();
  }

  function pad2(n) {
    return n < 10 ? '0' + String(n) : String(n);
  }

  function formatCountdown(totalSeconds) {
    const secs = Math.max(0, Math.floor(Number(totalSeconds) || 0));
    if (secs >= 86400) {
      const d = Math.floor(secs / 86400);
      const rem = secs % 86400;
      const h = Math.floor(rem / 3600);
      const m = Math.floor((rem % 3600) / 60);
      const s = rem % 60;
      return d + 'd ' + pad2(h) + 'h ' + pad2(m) + 'm ' + pad2(s) + 's';
    }
    const h = Math.floor(secs / 3600);
    const m = Math.floor((secs % 3600) / 60);
    const s = secs % 60;
    return pad2(h) + ':' + pad2(m) + ':' + pad2(s);
  }

  function formatPercent(val) {
    const clamped = Math.max(0, Math.min(100, Number(val) || 0));
    if (Math.abs(clamped - Math.round(clamped)) < 0.05) {
      return String(Math.round(clamped)) + '%';
    }
    return clamped.toFixed(1) + '%';
  }

  function evaluateSeverityFallback(bucketId, remainingPct) {
    if (bucketId === 'gemini-5h') {
      if (remainingPct < 15) return 'critical';
      if (remainingPct < 30) return 'warning';
      return 'optimal';
    }
    if (remainingPct < 10) return 'critical';
    if (remainingPct < 20) return 'warning';
    return 'optimal';
  }

  function resolveBucketState(raw, bucketId) {
    if (!raw || typeof raw !== 'object') {
      return {
        isIdle: true,
        remainingPct: 100,
        usedPct: 0,
        severity: 'optimal',
        countdownSeconds: 0,
        countdownText: 'Lista para usar',
        resetLabel: 'Sin consumo activo'
      };
    }

    let remainingPct = raw.remaining_pct !== undefined && raw.remaining_pct !== null
      ? Number(raw.remaining_pct)
      : Number(raw.remaining_fraction !== undefined ? raw.remaining_fraction * 100 : 0);
    if (!Number.isFinite(remainingPct)) remainingPct = 0;
    remainingPct = Math.max(0, Math.min(100, remainingPct));

    let usedPct = raw.used_pct !== undefined && raw.used_pct !== null
      ? Number(raw.used_pct)
      : Math.max(0, 100 - remainingPct);
    if (!Number.isFinite(usedPct)) usedPct = Math.max(0, 100 - remainingPct);

    const resetIso = raw.reset_time ? String(raw.reset_time) : '';
    let isEpoch1970 = false;
    if (resetIso) {
      if (resetIso.indexOf('1970') === 0) {
        isEpoch1970 = true;
      } else {
        const parsedDate = new Date(resetIso);
        if (!Number.isNaN(parsedDate.getTime()) && parsedDate.getUTCFullYear() <= 1970) {
          isEpoch1970 = true;
        }
      }
    }

    const isIdle = Boolean(raw.is_idle_cycle) || remainingPct >= 99.9 || isEpoch1970;
    const severity = isIdle
      ? 'optimal'
      : (raw.severity && ['optimal', 'warning', 'critical'].indexOf(raw.severity) !== -1
        ? raw.severity
        : evaluateSeverityFallback(bucketId, remainingPct));

    const countdownSeconds = isIdle
      ? 0
      : Math.max(0, Math.floor(Number(raw.countdown_seconds || 0)));

    const resetLabel = isIdle
      ? 'Sin consumo activo'
      : String(raw.reset_label_ui || raw.reset_label || 'Pendiente de renovación');

    const countdownText = isIdle
      ? String(raw.status_sublabel || 'Lista para usar')
      : formatCountdown(countdownSeconds);

    return {
      isIdle: isIdle,
      remainingPct: isIdle ? 100 : remainingPct,
      usedPct: isIdle ? 0 : usedPct,
      severity: severity,
      countdownSeconds: countdownSeconds,
      countdownText: countdownText,
      resetLabel: resetLabel
    };
  }

  function renderTokenBay(bucketId, state) {
    const refs = tokenBayRefs[bucketId];
    if (!refs) return;

    activeBucketsState[bucketId] = state;

    if (refs.bay) {
      refs.bay.classList.remove('severity-optimal', 'severity-warning', 'severity-critical');
      refs.bay.classList.add('severity-' + state.severity);
      refs.bay.setAttribute('data-severity', state.severity);
    }

    if (refs.arc) {
      if (state.remainingPct <= 0.05) {
        refs.arc.style.opacity = '0';
        refs.arc.style.strokeDasharray = '0 ' + RING_CIRCUMFERENCE.toFixed(3);
        refs.arc.style.strokeDashoffset = '0';
      } else {
        const offset = RING_CIRCUMFERENCE * (1 - (state.remainingPct / 100));
        refs.arc.style.opacity = '1';
        refs.arc.style.strokeDasharray = RING_CIRCUMFERENCE.toFixed(3);
        refs.arc.style.strokeDashoffset = offset.toFixed(3);
      }
    }

    if (refs.pct) {
      refs.pct.textContent = formatPercent(state.remainingPct);
    }
    if (refs.used) {
      refs.used.textContent = formatPercent(state.usedPct);
    }
    if (refs.countdown) {
      refs.countdown.textContent = state.countdownText;
    }
    if (refs.reset) {
      if (state.isIdle) {
        refs.reset.textContent = 'Sin consumo activo';
      } else {
        const lowerReset = state.resetLabel.charAt(0).toLowerCase() + state.resetLabel.slice(1);
        if (lowerReset.indexOf('hoy ') === 0 || lowerReset.indexOf('mañana ') === 0) {
          refs.reset.textContent = 'Renueva ' + lowerReset;
        } else if (/^(lunes|martes|miércoles|jueves|viernes|sábado|domingo)\b/.test(lowerReset)) {
          refs.reset.textContent = 'Renueva el ' + lowerReset;
        } else {
          refs.reset.textContent = state.resetLabel;
        }
      }
    }
  }

  function pauseTokensTimer() {
    if (tokensCountdownTimer !== null) {
      clearInterval(tokensCountdownTimer);
      tokensCountdownTimer = null;
    }
  }
  window.pauseTokensTimer = pauseTokensTimer;

  function startTokensTimer() {
    pauseTokensTimer();
    if (currentViewMode !== 'console' || currentConsoleTab !== 'tokens') {
      return;
    }

    const keys = ['gemini-5h', 'gemini-weekly'];
    const hasActiveCountdown = keys.some(function(key) {
      const st = activeBucketsState[key];
      return Boolean(st && !st.isIdle && st.countdownSeconds > 0);
    });

    if (!hasActiveCountdown) {
      return;
    }

    tokensCountdownTimer = setInterval(function() {
      if (currentViewMode !== 'console' || currentConsoleTab !== 'tokens') {
        pauseTokensTimer();
        return;
      }

      let anyRemaining = false;
      for (let i = 0; i < keys.length; i++) {
        const key = keys[i];
        const st = activeBucketsState[key];
        const refs = tokenBayRefs[key];
        if (!st || st.isIdle) continue;
        if (st.countdownSeconds > 0) {
          st.countdownSeconds = Math.max(0, st.countdownSeconds - 1);
          if (refs && refs.countdown) {
            refs.countdown.textContent = st.countdownSeconds > 0
              ? formatCountdown(st.countdownSeconds)
              : 'Renovación lista';
          }
          if (st.countdownSeconds > 0) {
            anyRemaining = true;
          }
        }
      }

      if (!anyRemaining) {
        pauseTokensTimer();
      }
    }, 1000);
  }

  function setTokensRefreshLoading(loading) {
    isTokensRequestPending = Boolean(loading);
    if (btnConsoleRefresh) {
      btnConsoleRefresh.classList.toggle('is-loading', isTokensRequestPending);
      btnConsoleRefresh.disabled = isTokensRequestPending;
    }
    if (tokensLoadingState) {
      tokensLoadingState.hidden = !(isTokensRequestPending && !lastTokensSnapshot);
    }
  }

  window.updateTokensSnapshot = function(data) {
    setTokensRefreshLoading(false);
    if (tokensLoadingState) {
      tokensLoadingState.hidden = true;
    }

    if (!data || data.ok === false) {
      const msg = (data && data.error_message)
        ? String(data.error_message)
        : 'No se pudo consultar la cuota de Gemini Models.';
      if (tokensErrorText) {
        tokensErrorText.textContent = msg;
      }
      if (tokensErrorBanner) {
        tokensErrorBanner.hidden = false;
      }
      if (!lastTokensSnapshot) {
        if (tokensStage) {
          tokensStage.hidden = true;
        }
        if (tokensOverallBadge) {
          tokensOverallBadge.textContent = (data && data.cooldown_active) ? 'Crítico' : 'Sin conexión';
          tokensOverallBadge.setAttribute('data-severity', (data && data.cooldown_active) ? 'critical' : 'unknown');
        }
      }
      if (tokensCooldownBadge) {
        tokensCooldownBadge.hidden = !(data && data.cooldown_active);
      }
      if (tokensLastUpdated && data && data.fetched_at_label) {
        tokensLastUpdated.textContent = 'Último intento: ' + String(data.fetched_at_label);
      }
      return;
    }

    lastTokensSnapshot = data;
    if (tokensErrorBanner) {
      tokensErrorBanner.hidden = true;
    }
    if (tokensStage) {
      tokensStage.hidden = false;
    }

    if (tokensGroupTitle) {
      tokensGroupTitle.textContent = data.group_name ? String(data.group_name) : 'Gemini Models';
    }
    if (tokensGroupSubtitle) {
      tokensGroupSubtitle.textContent = 'Ventanas compartidas de modelos Gemini';
    }

    const bucketsObj = (data.buckets && typeof data.buckets === 'object') ? data.buckets : {};
    const b5Raw = bucketsObj['gemini-5h'] || data.five_hour || null;
    const bwRaw = bucketsObj['gemini-weekly'] || data.weekly || null;
    const hasFiveHour = !(data.is_weekly_only === true || b5Raw === null);

    const b5Bay = tokenBayRefs['gemini-5h'] && tokenBayRefs['gemini-5h'].bay;
    const stageDivider = tokensStage ? tokensStage.querySelector('.tokens-stage-divider') : null;
    if (b5Bay) {
      b5Bay.hidden = !hasFiveHour;
      b5Bay.style.display = hasFiveHour ? '' : 'none';
    }
    if (stageDivider) {
      stageDivider.hidden = !hasFiveHour;
      stageDivider.style.display = hasFiveHour ? '' : 'none';
    }

    const b5State = hasFiveHour ? resolveBucketState(b5Raw, 'gemini-5h') : null;
    const bwState = resolveBucketState(bwRaw, 'gemini-weekly');

    if (hasFiveHour && b5State) {
      renderTokenBay('gemini-5h', b5State);
    } else {
      activeBucketsState['gemini-5h'] = null;
    }
    renderTokenBay('gemini-weekly', bwState);

    const sevRank = { optimal: 0, warning: 1, critical: 2 };
    let overallSev = data.overall_severity;
    if (!overallSev || sevRank[overallSev] === undefined) {
      if (hasFiveHour && b5State) {
        overallSev = sevRank[b5State.severity] >= sevRank[bwState.severity]
          ? b5State.severity
          : bwState.severity;
      } else {
        overallSev = bwState.severity;
      }
    }

    if (tokensOverallBadge) {
      tokensOverallBadge.setAttribute('data-severity', overallSev);
      tokensOverallBadge.textContent = data.overall_label
        ? String(data.overall_label)
        : (SEVERITY_LABELS_ES[overallSev] || 'Óptimo');
    }

    if (tokensCooldownBadge) {
      const hasCooldown = Boolean(data.cooldown_active);
      tokensCooldownBadge.hidden = !hasCooldown;
      if (hasCooldown && data.cooldown_until_label) {
        tokensCooldownBadge.textContent = 'Enfriamiento 429 hasta ' + String(data.cooldown_until_label);
      } else {
        tokensCooldownBadge.textContent = 'Enfriamiento 429 activo';
      }
    }

    if (tokensLastUpdated) {
      tokensLastUpdated.textContent = data.fetched_at_label
        ? 'Última lectura: ' + String(data.fetched_at_label)
        : 'Última lectura: actualizada';
    }
    if (tokensCostNote) {
      const totalTok = Number(data.total_tokens || 0);
      tokensCostNote.textContent = String(Number.isFinite(totalTok) ? totalTok : 0) + ' tokens consumidos';
    }

    startTokensTimer();
  };

  function setRoutinesLoading(loading) {
    isRoutinesRequestPending = Boolean(loading);
    if (btnConsoleRefresh && currentConsoleTab === 'routines') {
      btnConsoleRefresh.classList.toggle('is-loading', isRoutinesRequestPending);
      btnConsoleRefresh.disabled = isRoutinesRequestPending;
    }
  }

  function renderRoutinesCatalog(catalog) {
    if (!catalog || typeof catalog !== 'object') {
      return;
    }
    lastRoutinesCatalog = catalog;

    const moduleEnabled = catalog.module_enabled !== false;
    const routines = Array.isArray(catalog.routines) ? catalog.routines : [];
    const total = routines.length;
    const activeCount = routines.filter(function(r) { return Boolean(r && r.enabled !== false); }).length;
    const warningsCount = routines.filter(function(r) { return r && r.health === 'warning'; }).length;

    if (routinesSubtitle) {
      routinesSubtitle.textContent = warningsCount > 0
        ? ('Automatizaciones locales en 0 tokens · ' + warningsCount + ' con pasos por revisar')
        : 'Automatizaciones locales en 0 tokens';
    }

    if (routinesModulePill) {
      routinesModulePill.classList.toggle('is-enabled', moduleEnabled);
      routinesModulePill.classList.toggle('is-paused', !moduleEnabled);
      routinesModulePill.textContent = moduleEnabled ? 'Módulo activo' : 'Módulo en pausa';
    }

    if (routinesPausedBanner) {
      routinesPausedBanner.hidden = moduleEnabled;
    }

    if (btnRoutinesEnableAll) {
      btnRoutinesEnableAll.disabled = total === 0 || activeCount === total || isRoutinesMutationPending;
    }
    if (btnRoutinesDisableAll) {
      btnRoutinesDisableAll.disabled = total === 0 || activeCount === 0 || isRoutinesMutationPending;
    }

    if (routinesFooterSummary) {
      routinesFooterSummary.textContent = activeCount + ' activas de ' + total + ' registradas';
    }

    if (routinesEmptyState) {
      routinesEmptyState.hidden = total > 0;
    }

    if (!routinesList) {
      return;
    }

    routinesList.textContent = '';
    if (total === 0) {
      return;
    }

    const fragment = document.createDocumentFragment();
    for (let i = 0; i < routines.length; i++) {
      const r = routines[i] || {};
      const rId = String(r.id || '');
      const rName = String(r.name || rId || 'Rutina');
      const isEnabled = r.enabled !== false;
      const isWarning = r.health === 'warning';

      const card = document.createElement('article');
      card.className = 'routine-card' + (isEnabled ? '' : ' is-paused');
      card.setAttribute('role', 'listitem');
      card.dataset.routineId = rId;

      // Cabecera de rutina: nombre + estado + salud + interruptor
      const header = document.createElement('div');
      header.className = 'routine-card-header';

      const titleRow = document.createElement('div');
      titleRow.className = 'routine-card-title-row';

      const titleEl = document.createElement('h3');
      titleEl.className = 'routine-card-title';
      titleEl.textContent = rName;
      titleRow.appendChild(titleEl);

      const statusPill = document.createElement('span');
      statusPill.className = 'routine-status-pill ' + (isEnabled ? 'is-active' : 'is-paused');
      statusPill.textContent = isEnabled ? 'Activa' : 'Pausada';
      titleRow.appendChild(statusPill);

      const healthPill = document.createElement('span');
      healthPill.className = 'routine-health-pill ' + (isWarning ? 'is-warning' : 'is-ok');
      healthPill.textContent = isWarning ? 'Revisar pasos' : 'Lista';
      titleRow.appendChild(healthPill);

      const toggleWrap = document.createElement('div');
      toggleWrap.className = 'routine-toggle-wrap';

      const switchBtn = document.createElement('button');
      switchBtn.type = 'button';
      switchBtn.className = 'routine-switch' + (isEnabled ? ' is-active' : '');
      switchBtn.setAttribute('role', 'switch');
      switchBtn.setAttribute('aria-checked', isEnabled ? 'true' : 'false');
      switchBtn.setAttribute('aria-label', (isEnabled ? 'Pausar rutina ' : 'Activar rutina ') + rName);
      switchBtn.title = isEnabled ? 'Clic para pausar esta rutina' : 'Clic para activar esta rutina';
      switchBtn.dataset.routineId = rId;
      switchBtn.disabled = isRoutinesMutationPending;

      const thumb = document.createElement('span');
      thumb.className = 'routine-switch-thumb';
      thumb.setAttribute('aria-hidden', 'true');
      switchBtn.appendChild(thumb);

      switchBtn.addEventListener('click', function(e) {
        e.preventDefault();
        e.stopPropagation();
        requestToggleRoutine(rId, !isEnabled);
      });

      toggleWrap.appendChild(switchBtn);
      header.appendChild(titleRow);
      header.appendChild(toggleWrap);
      card.appendChild(header);

      // Metadatos: triggers + badge de audio pre-cacheado
      const metaRow = document.createElement('div');
      metaRow.className = 'routine-meta-row';

      const triggersGroup = document.createElement('div');
      triggersGroup.className = 'routine-triggers-group';
      const triggersLabel = document.createElement('span');
      triggersLabel.className = 'routine-meta-label';
      triggersLabel.textContent = 'Disparadores:';
      triggersGroup.appendChild(triggersLabel);

      const triggers = Array.isArray(r.triggers) ? r.triggers : [];
      if (triggers.length === 0) {
        const emptyChip = document.createElement('span');
        emptyChip.className = 'routine-trigger-chip';
        emptyChip.textContent = 'Sin disparadores';
        triggersGroup.appendChild(emptyChip);
      } else {
        for (let tIdx = 0; tIdx < triggers.length; tIdx++) {
          const chip = document.createElement('span');
          chip.className = 'routine-trigger-chip';
          chip.textContent = '«' + String(triggers[tIdx]) + '»';
          triggersGroup.appendChild(chip);
        }
      }
      metaRow.appendChild(triggersGroup);

      const audioPill = document.createElement('span');
      const hasAudio = Boolean(r.has_cached_audio);
      audioPill.className = 'routine-audio-pill ' + (hasAudio ? 'is-cached' : 'is-tts');
      audioPill.textContent = hasAudio ? 'MP3 cacheado' : 'TTS dinámico';
      metaRow.appendChild(audioPill);

      card.appendChild(metaRow);

      if (r.voice_phrase) {
        const voiceLine = document.createElement('p');
        voiceLine.className = 'routine-voice-line';
        voiceLine.textContent = 'Confirmación vocal: «' + String(r.voice_phrase) + '»';
        card.appendChild(voiceLine);
      }

      // Tabla de ancho completo con pasos en orden
      const stepsWrap = document.createElement('div');
      stepsWrap.className = 'routine-steps-wrap';

      const table = document.createElement('table');
      table.className = 'routine-steps-table';

      const thead = document.createElement('thead');
      const headRow = document.createElement('tr');

      const thStep = document.createElement('th');
      thStep.className = 'routine-col-step';
      thStep.scope = 'col';
      thStep.textContent = 'Paso';

      const thType = document.createElement('th');
      thType.className = 'routine-col-type';
      thType.scope = 'col';
      thType.textContent = 'Tipo';

      const thTarget = document.createElement('th');
      thTarget.scope = 'col';
      thTarget.textContent = 'Qué abre / ejecuta';

      headRow.appendChild(thStep);
      headRow.appendChild(thType);
      headRow.appendChild(thTarget);
      thead.appendChild(headRow);
      table.appendChild(thead);

      const tbody = document.createElement('tbody');
      const steps = Array.isArray(r.steps) ? r.steps : [];
      for (let sIdx = 0; sIdx < steps.length; sIdx++) {
        const st = steps[sIdx] || {};
        const tr = document.createElement('tr');
        const stepWarning = st.status === 'warning';
        tr.className = 'routine-step-row' + (stepWarning ? ' is-warning' : '');

        const tdIdx = document.createElement('td');
        tdIdx.className = 'routine-step-index';
        tdIdx.textContent = String(st.index || (sIdx + 1));

        const tdType = document.createElement('td');
        const typeBadge = document.createElement('span');
        typeBadge.className = 'routine-type-badge';
        const rawType = String(st.type || '').toLowerCase();
        typeBadge.textContent = STEP_TYPE_LABELS[rawType] || rawType || '?';
        tdType.appendChild(typeBadge);

        const tdTarget = document.createElement('td');
        tdTarget.className = 'routine-step-target';
        tdTarget.textContent = String(st.target || '');
        if (st.issue) {
          const issueSpan = document.createElement('span');
          issueSpan.className = 'routine-step-issue';
          issueSpan.textContent = 'Aviso: ' + String(st.issue);
          tdTarget.appendChild(issueSpan);
        }

        tr.appendChild(tdIdx);
        tr.appendChild(tdType);
        tr.appendChild(tdTarget);
        tbody.appendChild(tr);
      }

      table.appendChild(tbody);
      stepsWrap.appendChild(table);
      card.appendChild(stepsWrap);
      fragment.appendChild(card);
    }

    routinesList.appendChild(fragment);
  }

  window.setRoutinesCatalog = function(catalog) {
    setRoutinesLoading(false);
    renderRoutinesCatalog(catalog);
  };

  async function requestRoutinesCatalog() {
    if (isRoutinesRequestPending) {
      return;
    }
    if (!(window.pywebview && window.pywebview.api && window.pywebview.api.get_routines_catalog)) {
      return;
    }
    setRoutinesLoading(true);
    try {
      const catalog = await window.pywebview.api.get_routines_catalog();
      window.setRoutinesCatalog(catalog);
    } catch (_) {
      setRoutinesLoading(false);
    }
  }

  async function requestToggleRoutine(routineId, enabled) {
    if (isRoutinesMutationPending || !routineId) {
      return;
    }
    if (!(window.pywebview && window.pywebview.api && window.pywebview.api.toggle_routine_enabled)) {
      return;
    }
    isRoutinesMutationPending = true;
    if (lastRoutinesCatalog) {
      renderRoutinesCatalog(lastRoutinesCatalog);
    }
    try {
      const res = await window.pywebview.api.toggle_routine_enabled(routineId, Boolean(enabled));
      if (res && res.catalog) {
        renderRoutinesCatalog(res.catalog);
      } else {
        await requestRoutinesCatalog();
      }
    } catch (_) {
      // Ignorar fallo transitorio y refrescar estado actual
    } finally {
      isRoutinesMutationPending = false;
      if (lastRoutinesCatalog) {
        renderRoutinesCatalog(lastRoutinesCatalog);
      }
    }
  }

  async function requestBulkRoutinesEnabled(enabled) {
    if (isRoutinesMutationPending) {
      return;
    }
    if (!(window.pywebview && window.pywebview.api && window.pywebview.api.set_all_routines_enabled)) {
      return;
    }
    isRoutinesMutationPending = true;
    if (lastRoutinesCatalog) {
      renderRoutinesCatalog(lastRoutinesCatalog);
    }
    try {
      const res = await window.pywebview.api.set_all_routines_enabled(Boolean(enabled));
      if (res && res.catalog) {
        renderRoutinesCatalog(res.catalog);
      } else {
        await requestRoutinesCatalog();
      }
    } catch (_) {
      // Ignorar fallo transitorio
    } finally {
      isRoutinesMutationPending = false;
      if (lastRoutinesCatalog) {
        renderRoutinesCatalog(lastRoutinesCatalog);
      }
    }
  }

  async function requestEnableRoutinesModule() {
    if (isRoutinesMutationPending) {
      return;
    }
    if (!(window.pywebview && window.pywebview.api && window.pywebview.api.toggle_fastpath_module)) {
      return;
    }
    isRoutinesMutationPending = true;
    try {
      await window.pywebview.api.toggle_fastpath_module('routines', true);
      await requestRoutinesCatalog();
    } catch (_) {
      // Ignorar fallo transitorio
    } finally {
      isRoutinesMutationPending = false;
      if (lastRoutinesCatalog) {
        renderRoutinesCatalog(lastRoutinesCatalog);
      }
    }
  }

  async function requestTokensUsage(force) {
    if (isTokensRequestPending && !force) {
      return;
    }
    if (!(window.pywebview && window.pywebview.api && window.pywebview.api.get_usage_quota)) {
      return;
    }

    if (tokensErrorBanner) {
      tokensErrorBanner.hidden = true;
    }
    setTokensRefreshLoading(true);
    try {
      const snapshot = await window.pywebview.api.get_usage_quota(Boolean(force));
      window.updateTokensSnapshot(snapshot);
    } catch (err) {
      window.updateTokensSnapshot({
        ok: false,
        error_message: err && err.message ? String(err.message) : 'Error consultando el uso de tokens.'
      });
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

  // Modo Consola en vivo (Spec 022 + Spec 023 + Spec 032)
  window.enterConsoleMode = function(entries, hasContent, activeTab) {
    currentViewMode = 'console';
    hasContentAvailable = Boolean(hasContent);
    hasUnreadContent = false;
    if (activeTab === 'all' || activeTab === 'warn' || activeTab === 'tokens' || activeTab === 'routines') {
      currentConsoleTab = activeTab;
    }
    resetRestartConfirmation();
    resetCopyFeedback();

    const safeEntries = Array.isArray(entries) ? entries.slice(-MAX_DOM_ENTRIES) : [];
    consoleEntries = safeEntries.map(function(entryData) {
      return { data: entryData, el: null };
    });

    isAutoScrollEnabled = true;
    syncModeSwitcherUI();
    syncFilterButtonsUI();

    if (currentConsoleTab === 'tokens') {
      renderConsoleList();
      requestTokensUsage(false);
    } else if (currentConsoleTab === 'routines') {
      pauseTokensTimer();
      renderConsoleList();
      requestRoutinesCatalog();
    } else {
      pauseTokensTimer();
      renderConsoleList();
      requestAnimationFrame(function() {
        if (currentViewMode === 'console' && currentConsoleTab !== 'tokens' && currentConsoleTab !== 'routines' && isAutoScrollEnabled) {
          scrollToConsoleBottom();
        }
      });
    }
  };

  // Modo Contenido Estructurado (Spec 008 + Spec 022)
  window.enterContentMode = function(htmlContent, hasContent) {
    pauseTokensTimer();
    currentViewMode = 'content';
    const hasHtml = Boolean(htmlContent && String(htmlContent).trim());
    hasContentAvailable = Boolean(hasContent) || hasHtml;
    hasUnreadContent = false;
    resetRestartConfirmation();
    resetCopyFeedback();

    if (expandedContent) {
      if (hasHtml) {
        expandedContent.innerHTML = htmlContent;
        applyStaggerToCards(expandedContent);
        if (window.AkaiMarkdownEnhancer && typeof window.AkaiMarkdownEnhancer.enhance === 'function') {
          window.AkaiMarkdownEnhancer.enhance(expandedContent);
        }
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
    const isSpecialTab = currentConsoleTab === 'tokens' || currentConsoleTab === 'routines';
    const shouldAutoScroll = !isSpecialTab && isAutoScrollEnabled;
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

      if (!isSpecialTab && matchesFilter(entryData)) {
        const el = createEntryElement(entryData);
        item.el = el;
        fragment.appendChild(el);
      }
    }

    if (!isSpecialTab && consoleLogList) {
      if (fragment.childNodes.length > 0) {
        consoleLogList.appendChild(fragment);
      }
      while (consoleLogList.childElementCount > MAX_DOM_ENTRIES) {
        consoleLogList.removeChild(consoleLogList.firstElementChild);
      }
    }

    if (isSpecialTab) {
      return;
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
      applyStaggerToCards(expandedContent);
      if (window.AkaiMarkdownEnhancer && typeof window.AkaiMarkdownEnhancer.enhance === 'function') {
        window.AkaiMarkdownEnhancer.enhance(expandedContent);
      }
    }
    if (expandedScrollArea) {
      expandedScrollArea.scrollTop = 0;
    }
    requestAnimationFrame(updateScrollMask);
  };

  // Animaciones GPU de ciclo de vida (Spec 029: scale 0.96 -> 1.0, opacity 0 -> 1)
  window.prepareEmerge = function() {
    expandedTransitionEpoch += 1;
    if (expandedCollapseTimer) {
      clearTimeout(expandedCollapseTimer);
      expandedCollapseTimer = null;
    }
    if (expandedWindow) {
      expandedWindow.classList.remove('window-collapsing', 'window-emerging');
      expandedWindow.classList.add('window-pre-emerge');
    }
  };

  window.collapseToTaskbar = function(backendEpoch = 0) {
    expandedTransitionEpoch += 1;
    const myEpoch = expandedTransitionEpoch;
    if (expandedCollapseTimer) {
      clearTimeout(expandedCollapseTimer);
      expandedCollapseTimer = null;
    }
    pauseTokensTimer();
    resetRestartConfirmation();
    if (expandedWindow) {
      expandedWindow.classList.remove('window-emerging', 'window-pre-emerge', 'window-collapsing');
      void expandedWindow.offsetWidth;
      expandedWindow.classList.add('window-collapsing');
    }
    expandedCollapseTimer = setTimeout(function() {
      expandedCollapseTimer = null;
      if (expandedTransitionEpoch !== myEpoch) return;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.on_expanded_collapsed) {
        try {
          window.pywebview.api.on_expanded_collapsed(backendEpoch || 0);
        } catch (_) {}
      }
    }, 280);
  };

  window.emergeFromTaskbar = function() {
    expandedTransitionEpoch += 1;
    const myEpoch = expandedTransitionEpoch;
    if (expandedCollapseTimer) {
      clearTimeout(expandedCollapseTimer);
      expandedCollapseTimer = null;
    }
    if (!expandedWindow) return;
    expandedWindow.classList.remove('window-collapsing', 'window-emerging');
    expandedWindow.classList.add('window-pre-emerge');
    requestAnimationFrame(function() {
      requestAnimationFrame(function() {
        if (expandedTransitionEpoch !== myEpoch) return;
        expandedWindow.classList.remove('window-pre-emerge');
        void expandedWindow.offsetWidth;
        expandedWindow.classList.add('window-emerging');
      });
    });
    // Watchdog anti-bloqueo
    setTimeout(function() {
      if (expandedWindow.classList.contains('window-pre-emerge')) {
        expandedWindow.classList.remove('window-pre-emerge');
        expandedWindow.classList.add('window-emerging');
      }
    }, 650);
  };

  window.setModelLabelsState = function(labels) {
    if (!labels || typeof labels !== 'object' || !labels.advanced_badge) return;
    const neonPill = document.getElementById('expanded-neon-pill');
    if (neonPill) {
      neonPill.textContent = String(labels.advanced_badge).toUpperCase();
    }
  };

  // Sincronización del Modo Deep Focus en Ventana Grande (Spec 014 / Spec 029)
  window.setDeepFocus = function(enabled) {
    const active = !!enabled;
    if (expandedWindow) {
      expandedWindow.classList.toggle('dock-deep-focus', active);
    }
    const neonPill = document.getElementById('expanded-neon-pill');
    if (neonPill) {
      neonPill.setAttribute('aria-hidden', active ? 'false' : 'true');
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
      pauseTokensTimer();
      if (window.pywebview && window.pywebview.api && window.pywebview.api.switch_expanded_mode) {
        window.pywebview.api.switch_expanded_mode('content');
      }
    });
  }

  function selectConsoleTab(nextTab) {
    if (currentConsoleTab === nextTab) return;
    currentConsoleTab = nextTab;
    if (window.pywebview && window.pywebview.api && window.pywebview.api.set_console_tab) {
      try {
        window.pywebview.api.set_console_tab(nextTab);
      } catch (_) {
        // Ignorar error de IPC transitorio
      }
    }
    syncFilterButtonsUI();

    if (nextTab === 'tokens') {
      requestTokensUsage(false);
    } else if (nextTab === 'routines') {
      pauseTokensTimer();
      requestRoutinesCatalog();
    } else {
      pauseTokensTimer();
      isAutoScrollEnabled = true;
      renderConsoleList();
    }
  }

  // 4. Controles de la Consola en vivo (Todos, Avisos, Tokens, Rutinas, Copiar, Actualizar, Reiniciar)
  if (btnFilterAll) {
    btnFilterAll.addEventListener('click', function(e) {
      e.preventDefault();
      selectConsoleTab('all');
    });
  }

  if (btnFilterWarn) {
    btnFilterWarn.addEventListener('click', function(e) {
      e.preventDefault();
      selectConsoleTab('warn');
    });
  }

  if (btnFilterTokens) {
    btnFilterTokens.addEventListener('click', function(e) {
      e.preventDefault();
      selectConsoleTab('tokens');
    });
  }

  if (btnFilterRoutines) {
    btnFilterRoutines.addEventListener('click', function(e) {
      e.preventDefault();
      selectConsoleTab('routines');
    });
  }

  if (btnRoutinesEnableAll) {
    btnRoutinesEnableAll.addEventListener('click', function(e) {
      e.preventDefault();
      requestBulkRoutinesEnabled(true);
    });
  }

  if (btnRoutinesDisableAll) {
    btnRoutinesDisableAll.addEventListener('click', function(e) {
      e.preventDefault();
      requestBulkRoutinesEnabled(false);
    });
  }

  if (btnRoutinesEnableModule) {
    btnRoutinesEnableModule.addEventListener('click', function(e) {
      e.preventDefault();
      requestEnableRoutinesModule();
    });
  }

  if (btnConsoleRefresh) {
    btnConsoleRefresh.addEventListener('click', function(e) {
      e.preventDefault();
      if (currentConsoleTab === 'routines') {
        requestRoutinesCatalog();
      } else {
        requestTokensUsage(true);
      }
    });
  }

  if (btnTokensRetry) {
    btnTokensRetry.addEventListener('click', function(e) {
      e.preventDefault();
      requestTokensUsage(true);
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
      pauseTokensTimer();
      resetRestartConfirmation();
      if (window.pywebview && window.pywebview.api && window.pywebview.api.collapse_to_dock) {
        window.pywebview.api.collapse_to_dock();
      }
    });
  }

  // 6. Prioridad de Escape: cerrar solo Consola si está en modo consola; cierre global en modo contenido (RF-10)
  window.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
      pauseTokensTimer();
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
    if (currentViewMode === 'console' && currentConsoleTab !== 'tokens' && currentConsoleTab !== 'routines') {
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
