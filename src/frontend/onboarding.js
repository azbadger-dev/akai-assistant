(function () {
  'use strict';

  const MODULE_LABELS = {
    apps: 'Aplicaciones',
    datetime: 'Fecha y hora',
    weather: 'Clima local',
    telemetry: 'Telemetría PC',
    lighting: 'Iluminación',
    display: 'Pantallas',
    routines: 'Rutinas',
  };

  const BROWSER_FALLBACK_TIMEOUT_MS = 20000;

  const state = {
    step: 1,
    preset: 'efficient',
    customModelsValid: true,
    agyInstalled: false,
    agyVerified: false,
    loginFlowActive: false,
    isExistingSetup: false,
    manualLinkMode: false,
    quotaInfo: null,
    verifyingConnection: false,
    reinstallModalOpen: false,
    dynamicAuthUrl: null,
    dynamicVerifyUrl: null,
    loginPollTimer: null,
    loginFallbackTimer: null,
    enabledModules: {
      apps: true, datetime: true, weather: true, telemetry: true,
      lighting: true, display: true, routines: true,
    },
    suggestedApps: [],
    customApps: [],
    busy: false,
  };

  function el(id) { return document.getElementById(id); }
  function hideEl(id, flag) { const n = el(id); if (n) n.hidden = Boolean(flag); }
  function setDisabled(id, flag) { const n = el(id); if (n) n.disabled = Boolean(flag); }

  function hasApi(name) {
    return Boolean(window.pywebview && window.pywebview.api && typeof window.pywebview.api[name] === 'function');
  }

  function stopLoginPolling() {
    if (state.loginPollTimer) { clearInterval(state.loginPollTimer); state.loginPollTimer = null; }
  }

  function stopLoginFallbackTimer() {
    if (state.loginFallbackTimer) { clearTimeout(state.loginFallbackTimer); state.loginFallbackTimer = null; }
  }

  function startLoginFallbackTimer() {
    stopLoginFallbackTimer();
    state.loginFallbackTimer = setTimeout(function () {
      state.loginFallbackTimer = null;
      const panel = el('agy-interactive-panel');
      if (panel && !panel.hidden && !state.agyVerified && !state.manualLinkMode) {
        switchToManualLogin(true);
      }
    }, BROWSER_FALLBACK_TIMEOUT_MS);
  }

  function setManualLinkMode(enabled) {
    state.manualLinkMode = Boolean(enabled);
    const toggle = el('btn-no-browser-toggle');
    if (toggle) {
      toggle.classList.toggle('is-active', state.manualLinkMode);
      toggle.setAttribute('aria-checked', String(state.manualLinkMode));
    }
    hideEl('manual-mode-hint', !state.manualLinkMode);
  }

  function formatQuotaBannerText() {
    if (state.verifyingConnection) {
      return 'Consultando /usage (0 tokens)...';
    }
    if (state.agyVerified && state.quotaInfo) {
      const q = state.quotaInfo;
      const weeklyTxt = typeof q.weekly_remaining_pct === 'number'
        ? q.weekly_remaining_pct + '% semanal'
        : 'semanal activo';
      const showFive = !q.is_weekly_only && typeof q.five_hour_remaining_pct === 'number';
      const fiveTxt = showFive ? ' · ' + q.five_hour_remaining_pct + '% (5h)' : '';
      return 'Conectado · 0 tokens consumidos · Cuota: ' + weeklyTxt + fiveTxt;
    }
    if (state.agyVerified) {
      return 'Sesión detectada · Pulsa refrescar para consultar cuota (0 tokens)';
    }
    return 'Sin conexión activa · Sin datos de cuota que mostrar';
  }

  function renderConnectionBanner() {
    const banner = el('agy-connection-banner');
    const txt = el('agy-connection-text');
    if (txt) txt.textContent = formatQuotaBannerText();
    if (banner) banner.classList.toggle('is-connected', Boolean(state.agyVerified));
  }

  function updateProfileSummaryMeta() {
    const meta = el('profile-summary-meta');
    if (!meta) return;
    const modCount = Object.keys(MODULE_LABELS).filter(function (k) { return Boolean(state.enabledModules[k]); }).length;
    const appCount = state.suggestedApps.concat(state.customApps).filter(function (a) { return Boolean(a.selected); }).length;
    meta.textContent = modCount + ' módulos · ' + appCount + ' apps';
  }

  function setLockedState(cardId, noticeId, unlocked) {
    const card = el(cardId);
    const notice = el(noticeId);
    if (card) {
      card.classList.toggle('is-locked', !unlocked);
      card.setAttribute('aria-disabled', String(!unlocked));
    }
    if (notice) notice.hidden = Boolean(unlocked);
  }

  function syncAgyControls() {
    hideEl('agy-install-view', state.agyInstalled);
    hideEl('agy-installed-bar', !state.agyInstalled);

    const canAuth = Boolean(state.agyInstalled);
    const canCustomize = Boolean(state.agyInstalled && state.agyVerified);

    setLockedState('card-agy-auth', 'auth-lock-notice', canAuth);
    setLockedState('card-preset', 'preset-lock-notice', canCustomize);
    setLockedState('ob-optional-profile', 'profile-lock-notice', canCustomize);

    const opt = el('ob-optional-profile');
    if (opt && !canCustomize) opt.open = false;
    const lb = el('btn-agy-login');
    if (lb) { lb.disabled = !canAuth || state.busy; lb.className = state.agyVerified ? 'ob-btn ob-btn-secondary' : 'ob-btn ob-btn-primary'; lb.textContent = state.agyVerified ? 'Re-autenticar / Cambiar cuenta' : 'Iniciar sesión con Google'; }
    const vb = el('btn-agy-verify');
    if (vb) { vb.disabled = !canAuth || state.busy; const ic = vb.querySelector('.ob-refresh-icon'); if (ic) ic.classList.toggle('is-spinning', state.verifyingConnection); }
    const showManual = Boolean(canAuth && (!state.agyVerified || state.loginFlowActive));
    hideEl('manual-mode-wrap', !showManual);
    hideEl('manual-mode-hint', !showManual || !state.manualLinkMode);
    setDisabled('btn-no-browser-toggle', !canAuth || state.busy);
    setDisabled('btn-install-agy-2', state.busy);
    setDisabled('btn-open-reinstall-modal', !canAuth || state.busy);
    setDisabled('btn-confirm-reinstall', state.busy);
    const finishBtn = el('btn-finish-onboarding');
    if (finishBtn) {
      finishBtn.disabled = !canCustomize || state.busy || (state.preset === 'custom' && !state.customModelsValid);
      finishBtn.textContent = state.isExistingSetup ? 'Guardar' : 'Finalizar y comenzar';
    }

    renderConnectionBanner();
    updateProfileSummaryMeta();

    const hint = el('finish-requirement-hint');
    if (hint) {
      hint.classList.toggle('is-ready', canCustomize);
      if (canCustomize) {
        hint.textContent = state.isExistingSetup
          ? 'Antigravity verificado · listo para guardar'
          : 'Antigravity verificado · listo para finalizar';
      } else if (!state.agyInstalled) {
        hint.textContent = 'Instala Antigravity CLI (agy) en Conexión para continuar';
      } else {
        hint.textContent = 'Inicia sesión con Google para habilitar los últimos pasos';
      }
    }
  }

  function setStep(stepNum) {
    state.step = stepNum === 2 ? 2 : 1;
    const isStep1 = state.step === 1;
    hideEl('step-1', !isStep1);
    el('step-1').classList.toggle('is-active', isStep1);
    hideEl('step-2', isStep1);
    el('step-2').classList.toggle('is-active', !isStep1);
    el('tab-step-1').classList.toggle('is-active', isStep1);
    el('tab-step-1').setAttribute('aria-selected', String(isStep1));
    el('tab-step-2').classList.toggle('is-active', !isStep1);
    el('tab-step-2').setAttribute('aria-selected', String(!isStep1));
    hideEl('btn-back-step1', isStep1);
    hideEl('btn-next-step2', !isStep1);
    hideEl('btn-finish-onboarding', isStep1);
    syncAgyControls();
  }

  function setBadge(id, text, kind) {
    const node = el(id);
    if (!node) return;
    node.textContent = text;
    node.className = 'ob-badge';
    if (kind === 'ready') node.classList.add('ob-badge-ready');
    else if (kind === 'pending') node.classList.add('ob-badge-pending');
  }

  function clearErrorCard(slotId) {
    const slot = el(slotId);
    if (slot) slot.innerHTML = '';
  }

  function makeMiniBtn(label, onClick) {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'ob-btn ob-btn-secondary'; b.textContent = label;
    b.addEventListener('click', onClick);
    return b;
  }

  function makeNode(tag, className, text) {
    const n = document.createElement(tag);
    if (className) n.className = className;
    if (text !== undefined) n.textContent = text;
    return n;
  }

  function renderErrorCard(slotId, card, handlers) {
    const slot = el(slotId);
    if (!slot) return;
    slot.innerHTML = '';
    if (!card || typeof card !== 'object') return;

    const wrap = makeNode('div', 'ob-error-card');
    const title = makeNode('div', 'ob-error-card-title');
    title.appendChild(makeNode('span', 'ob-error-dot'));
    title.appendChild(document.createTextNode(card.title || 'Incidencia detectada'));
    wrap.appendChild(title);
    wrap.appendChild(makeNode('p', 'ob-error-card-cause', card.cause || ''));

    if (Array.isArray(card.steps) && card.steps.length) {
      const list = makeNode('ul', 'ob-error-card-steps');
      card.steps.forEach(function (stepText) { list.appendChild(makeNode('li', '', stepText)); });
      wrap.appendChild(list);
    }

    const actions = Array.isArray(card.actions) ? card.actions : [];
    if ((actions.length || (handlers && handlers.onGoStep2)) && handlers) {
      const btnRow = makeNode('div', 'ob-error-card-actions');
      if (handlers.onGoStep2) btnRow.appendChild(makeMiniBtn('Ir a Conexión para instalar →', handlers.onGoStep2));
      actions.forEach(function (act) {
        if (act === 'login_google' && handlers.onLogin) btnRow.appendChild(makeMiniBtn('Iniciar sesión con Google', handlers.onLogin));
        else if (act === 'retry' && handlers.onRetry) btnRow.appendChild(makeMiniBtn('Reintentar', handlers.onRetry));
        else if (act === 'show_guide' && handlers.onGuide) btnRow.appendChild(makeMiniBtn('Ver guía', handlers.onGuide));
      });
      if (btnRow.childElementCount > 0) wrap.appendChild(btnRow);
    }
    slot.appendChild(wrap);
  }

  function renderAuditReport(audit) {
    const list = el('audit-list');
    if (!list) return;
    list.innerHTML = '';
    clearErrorCard('audit-error-slot');

    const checks = (audit && Array.isArray(audit.checks)) ? audit.checks : [];
    let firstBlockingError = null;
    let agyReady = false;
    let authReady = false;

    checks.forEach(function (chk) {
      if (chk.id === 'agy_cli' && chk.status === 'ready') agyReady = true;
      if (chk.id === 'google_auth' && chk.status === 'ready') authReady = true;

      const row = makeNode('div', 'ob-audit-item');
      const left = makeNode('div');
      left.appendChild(makeNode('div', 'ob-audit-item-title', chk.label || chk.id));
      left.appendChild(makeNode('div', 'ob-audit-item-detail', chk.detail || ''));

      const badge = makeNode('span', 'ob-badge');
      if (chk.status === 'ready') { badge.classList.add('ob-badge-ready'); badge.textContent = 'Listo'; }
      else if (chk.status === 'pending') {
        badge.classList.add('ob-badge-pending'); badge.textContent = 'Pendiente';
        if (!firstBlockingError && chk.error) firstBlockingError = chk.error;
      } else { badge.textContent = 'Opcional'; }
      row.appendChild(left);
      row.appendChild(badge);
      list.appendChild(row);
    });

    state.agyInstalled = agyReady;
    setBadge('agy-cli-badge', agyReady ? 'Listo' : 'Pendiente', agyReady ? 'ready' : 'pending');

    if (agyReady && authReady) {
      state.agyVerified = true;
      setBadge('agy-status-badge', state.quotaInfo ? 'Operativo' : 'Sesión activa', 'ready');
    } else {
      state.agyVerified = false;
      state.quotaInfo = null;
      setBadge('agy-status-badge', agyReady ? 'Pendiente' : 'Requiere agy', 'pending');
    }

    if (audit && audit.all_required_ready) {
      setBadge('audit-summary-badge', 'Entorno listo', 'ready');
    } else {
      setBadge('audit-summary-badge', 'Requisitos pendientes', 'pending');
      if (firstBlockingError) {
        const goStep2Fn = firstBlockingError.code === 'AGY_NOT_FOUND'
          ? function () { setStep(2); }
          : null;
        renderErrorCard('audit-error-slot', firstBlockingError, {
          onRetry: runAudit,
          onGoStep2: goStep2Fn,
          onLogin: function () { setStep(2); startAgyLogin(); },
        });
      }
    }
    syncAgyControls();
  }

  function selectPreset(preset) {
    state.preset = (preset === 'maximum' || preset === 'custom') ? preset : 'efficient';
    [['preset-card-efficient', 'efficient'], ['preset-card-maximum', 'maximum'], ['preset-card-custom', 'custom']].forEach(function (pair) {
      const card = el(pair[0]);
      const active = state.preset === pair[1];
      if (card) { card.classList.toggle('is-selected', active); card.setAttribute('aria-checked', String(active)); }
    });
    if (window.AkaiOnboardingModels) window.AkaiOnboardingModels.setPanelVisible(state.preset === 'custom');
    syncAgyControls();
  }

  window.focusOnboardingSection = function (section, openCustom) {
    if (section === 'preset' || openCustom) {
      setStep(2);
      if (openCustom) selectPreset('custom');
      const target = el('card-preset');
      if (target && typeof target.scrollIntoView === 'function') {
        setTimeout(function () { target.scrollIntoView({ behavior: 'smooth', block: 'center' }); }, 60);
      }
    }
  };

  function renderModulesChips() {
    const grid = el('ob-modules-grid');
    if (!grid) return;
    grid.innerHTML = '';
    Object.keys(MODULE_LABELS).forEach(function (modKey) {
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'ob-chip' + (state.enabledModules[modKey] ? ' is-active' : '');
      chip.textContent = MODULE_LABELS[modKey];
      chip.addEventListener('click', function () {
        state.enabledModules[modKey] = !state.enabledModules[modKey];
        chip.classList.toggle('is-active', Boolean(state.enabledModules[modKey]));
        updateProfileSummaryMeta();
      });
      grid.appendChild(chip);
    });
    updateProfileSummaryMeta();
  }

  function renderAppChips() {
    const grid = el('ob-apps-grid');
    if (!grid) return;
    grid.innerHTML = '';
    state.suggestedApps.concat(state.customApps).forEach(function (appItem) {
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'ob-chip' + (appItem.selected ? ' is-active' : '');
      chip.textContent = appItem.label + (appItem.detected === false ? ' (manual)' : '');
      chip.addEventListener('click', function () {
        appItem.selected = !appItem.selected;
        chip.classList.toggle('is-active', Boolean(appItem.selected));
        updateProfileSummaryMeta();
      });
      grid.appendChild(chip);
    });
    updateProfileSummaryMeta();
  }

  async function runAudit() {
    if (!hasApi('run_environment_audit')) return;
    setBadge('audit-summary-badge', 'Auditando...', 'neutral');
    try {
      const res = await window.pywebview.api.run_environment_audit();
      renderAuditReport(res);
    } catch (_) {
      setBadge('audit-summary-badge', 'Error al auditar', 'pending');
    }
  }

  function scheduleHideStatus(statusBox) {
    setTimeout(function () {
      if (!state.busy && statusBox) statusBox.hidden = true;
    }, 2400);
  }

  function setInstallStatusLoading(statusBox, loading) {
    if (!statusBox) return;
    statusBox.classList.toggle('is-loading', loading);
    if (loading) statusBox.setAttribute('aria-busy', 'true');
    else statusBox.removeAttribute('aria-busy');
  }

  async function runAgyCliAction(apiName, busyMsg, okMsg, onRetry) {
    if (!hasApi(apiName) || state.busy) return;
    state.busy = true;
    const statusBox = el('install-status-2');
    if (statusBox) {
      statusBox.hidden = false;
      statusBox.textContent = busyMsg;
      setInstallStatusLoading(statusBox, true);
    }
    clearErrorCard('audit-error-slot');
    clearErrorCard('agy-cli-error-slot');
    syncAgyControls();
    try {
      const res = await window.pywebview.api[apiName]();
      if (res && res.ok) {
        if (statusBox) statusBox.textContent = okMsg;
        await runAudit();
        setInstallStatusLoading(statusBox, false);
        scheduleHideStatus(statusBox);
      } else {
        setInstallStatusLoading(statusBox, false);
        if (statusBox) statusBox.hidden = true;
        renderErrorCard('agy-cli-error-slot', res && res.error, { onRetry: onRetry });
        if (res && res.restored_previous) await runAudit();
      }
    } finally {
      setInstallStatusLoading(statusBox, false);
      state.busy = false;
      syncAgyControls();
    }
  }

  function installAgyCli() {
    return runAgyCliAction(
      'install_agy_cli',
      'Instalando Antigravity CLI automáticamente... esto puede tardar 15–30 segundos.',
      'Antigravity CLI instalado y detectado en vivo. Actualizando auditoría...',
      installAgyCli
    );
  }

  function openReinstallModal() {
    if (!state.agyInstalled || state.busy) return;
    const modal = el('reinstall-modal');
    if (!modal) return;
    state.reinstallModalOpen = true;
    modal.hidden = false;
    const cancelBtn = el('btn-cancel-reinstall');
    if (cancelBtn) cancelBtn.focus();
  }

  function closeReinstallModal() {
    const modal = el('reinstall-modal');
    state.reinstallModalOpen = false;
    if (modal) modal.hidden = true;
  }

  function confirmReinstallAgy() {
    closeReinstallModal();
    return runAgyCliAction(
      'reinstall_agy_cli',
      'Respaldando binario actual y reinstalando Antigravity CLI...',
      'Antigravity CLI reinstalado correctamente. Actualizando auditoría...',
      openReinstallModal
    );
  }

  function closeInteractiveBoxes() {
    hideEl('agy-code-box', true);
    hideEl('agy-verify-box', true);
  }

  function showManualCodePanel(customMsg) {
    hideEl('agy-interactive-panel', false);
    hideEl('agy-verify-box', true);
    hideEl('agy-code-box', false);
    hideEl('btn-open-auth-url', !state.dynamicAuthUrl);
    const msg = el('agy-interactive-msg');
    if (msg) {
      msg.textContent = customMsg || 'Generando enlace manual de Google... o pega aquí el código de autorización:';
    }
  }

  async function renderInteractiveLoginState(res, customMsg) {
    const panel = el('agy-interactive-panel');
    const msg = el('agy-interactive-msg');
    if (!res || !panel) return;

    if (res.status === 'authenticated') {
      stopLoginPolling();
      stopLoginFallbackTimer();
      state.loginFlowActive = false;
      setManualLinkMode(false);
      panel.hidden = true;
      closeInteractiveBoxes();
      setBadge('agy-status-badge', 'Sesión iniciada', 'ready');
      await verifyAgyConnection();
      return;
    }

    if (res.status === 'error') {
      stopLoginPolling();
      stopLoginFallbackTimer();
      state.loginFlowActive = false;
      panel.hidden = true;
      closeInteractiveBoxes();
      state.agyVerified = false;
      state.quotaInfo = null;
      setBadge('agy-status-badge', 'Pendiente', 'pending');
      renderErrorCard('agy-error-slot', res.error, {
        onLogin: function () { startAgyLogin(); },
        onRetry: verifyAgyConnection,
        onGuide: function () { setStep(1); },
      });
      syncAgyControls();
      return;
    }

    panel.hidden = false;
    hideEl('agy-code-box', true);
    hideEl('agy-verify-box', true);

    if (res.status === 'needs_code') {
      stopLoginFallbackTimer();
      state.dynamicAuthUrl = res.auth_url || null;
      msg.textContent = customMsg || 'Completa el acceso en Google y pega aquí el código de autorización:';
      hideEl('agy-code-box', false);
      hideEl('btn-open-auth-url', !state.dynamicAuthUrl);
      setBadge('agy-status-badge', 'Esperando código', 'neutral');
    } else if (res.status === 'needs_verification') {
      stopLoginFallbackTimer();
      state.dynamicVerifyUrl = res.verify_url || null;
      msg.textContent = 'Verificación gratuita de cuenta Google requerida';
      hideEl('agy-verify-box', false);
      hideEl('btn-open-verify-url', !state.dynamicVerifyUrl);
      setBadge('agy-status-badge', 'Verificar cuenta', 'pending');
    } else if (res.status === 'submitting_code') {
      stopLoginFallbackTimer();
      msg.textContent = 'Validando código con Google...';
      setBadge('agy-status-badge', 'Validando...', 'neutral');
    } else if (state.manualLinkMode) {
      showManualCodePanel(customMsg);
      setBadge('agy-status-badge', 'Esperando código', 'neutral');
    } else {
      msg.textContent = 'Abriendo inicio de sesión en tu navegador... complétalo y regresa aquí.';
      setBadge('agy-status-badge', 'Esperando Google...', 'neutral');
    }
  }

  async function startAgyLogin(forceNoBrowser, customMsg) {
    if (!state.agyInstalled || state.busy) return;
    stopLoginPolling();
    stopLoginFallbackTimer();
    clearErrorCard('agy-error-slot');
    state.loginFlowActive = true;
    if (forceNoBrowser === true) setManualLinkMode(true);
    const noBrowser = typeof forceNoBrowser === 'boolean' ? forceNoBrowser : state.manualLinkMode;
    if (noBrowser) showManualCodePanel(customMsg);
    syncAgyControls();
    if (!hasApi('start_agy_login_interactive')) return;
    const res = await window.pywebview.api.start_agy_login_interactive({ no_browser: noBrowser });
    await renderInteractiveLoginState(res, customMsg);
    if (res && res.ok && res.status !== 'authenticated') {
      if (!noBrowser && res.status === 'waiting_browser') {
        startLoginFallbackTimer();
      }
      state.loginPollTimer = setInterval(async function () {
        if (!hasApi('poll_agy_login_status')) return;
        const pollRes = await window.pywebview.api.poll_agy_login_status();
        await renderInteractiveLoginState(pollRes);
      }, 900);
    }
  }

  async function switchToManualLogin(fromTimeout) {
    if (state.busy || !state.agyInstalled) return;
    stopLoginPolling();
    stopLoginFallbackTimer();
    const timeoutMsg = fromTimeout
      ? 'El navegador tardó en regresar. Se activó el modo con enlace y código manual:'
      : null;
    state.loginFlowActive = true;
    setManualLinkMode(true);
    showManualCodePanel(timeoutMsg);
    syncAgyControls();
    if (hasApi('cancel_agy_login')) {
      try { await window.pywebview.api.cancel_agy_login(); } catch (_) {}
    }
    await startAgyLogin(true, timeoutMsg);
  }

  async function toggleManualLinkMode() {
    if (!state.agyInstalled || state.busy) return;
    if (!state.manualLinkMode) {
      await switchToManualLogin(false);
      return;
    }
    stopLoginPolling();
    stopLoginFallbackTimer();
    state.loginFlowActive = false;
    setManualLinkMode(false);
    hideEl('agy-interactive-panel', true);
    closeInteractiveBoxes();
    syncAgyControls();
    if (hasApi('cancel_agy_login')) {
      try { await window.pywebview.api.cancel_agy_login(); } catch (_) {}
    }
  }

  async function submitAgyCode() {
    if (!hasApi('submit_agy_login_code')) return;
    const input = el('input-agy-code');
    const code = input ? input.value.trim() : '';
    const res = await window.pywebview.api.submit_agy_login_code(code);
    if (res && res.ok && input) input.value = '';
    await renderInteractiveLoginState(res);
  }

  async function retryVerifyAccount() {
    if (!hasApi('retry_agy_login_verification')) return;
    const res = await window.pywebview.api.retry_agy_login_verification();
    await renderInteractiveLoginState(res);
  }

  async function verifyAgyConnection() {
    if (!hasApi('verify_agy_connection') || state.busy || !state.agyInstalled) return;
    state.busy = true;
    state.verifyingConnection = true;
    clearErrorCard('agy-error-slot');
    setBadge('agy-status-badge', 'Verificando...', 'neutral');
    syncAgyControls();
    try {
      const res = await window.pywebview.api.verify_agy_connection();
      state.verifyingConnection = false;
      if (res && res.ok) {
        state.agyInstalled = true;
        state.agyVerified = true;
        state.quotaInfo = {
          weekly_remaining_pct: res.weekly_remaining_pct,
          five_hour_remaining_pct: res.five_hour_remaining_pct,
          is_weekly_only: Boolean(res.is_weekly_only),
        };
        setBadge('agy-status-badge', 'Operativo', 'ready');
        await runAudit();
      } else {
        state.agyVerified = false;
        state.quotaInfo = null;
        setBadge('agy-status-badge', 'Error', 'pending');
        renderErrorCard('agy-error-slot', res && res.error, {
          onLogin: function () { startAgyLogin(); },
          onRetry: verifyAgyConnection,
          onGuide: function () { setStep(1); },
        });
      }
    } finally {
      state.verifyingConnection = false;
      state.busy = false;
      syncAgyControls();
    }
  }

  async function finishOnboarding() {
    if (!hasApi('complete_onboarding') || state.busy || !state.agyVerified) return;
    if (state.preset === 'custom' && !state.customModelsValid) return;
    state.busy = true;
    clearErrorCard('complete-error-slot');
    syncAgyControls();
    const selectedApps = state.suggestedApps.concat(state.customApps).filter(function (a) { return a.selected; });
    const userName = el('input-user-name') ? el('input-user-name').value.trim() : '';

    try {
      const res = await window.pywebview.api.complete_onboarding({
        preset: state.preset,
        custom_models: (state.preset === 'custom' && window.AkaiOnboardingModels)
          ? window.AkaiOnboardingModels.getPayload()
          : null,
        user_name: userName || null,
        enabled_modules: state.enabledModules,
        selected_apps: selectedApps,
      });
      if (res && res.ok) {
        stopLoginPolling();
        stopLoginFallbackTimer();
        if (el('btn-finish-onboarding')) el('btn-finish-onboarding').disabled = true;
        if (el('finish-requirement-hint')) {
          el('finish-requirement-hint').textContent = state.isExistingSetup
            ? 'Guardado. Reiniciando Akai para aplicar los cambios...'
            : 'Guardado. Reiniciando Akai para comenzar...';
        }
        const doneBox = el('complete-status-box');
        if (doneBox) {
          doneBox.hidden = false;
          doneBox.textContent = state.isExistingSetup
            ? '¡Cambios guardados! Reiniciando Akai...'
            : '¡Listo! Reiniciando Akai con tu nueva conexión...';
        }
      } else {
        renderErrorCard('complete-error-slot', (res && res.error) || {
          title: 'No se pudo completar el asistente',
          cause: 'Verifica que Antigravity CLI esté instalado y autenticado antes de finalizar.',
          steps: ['Pulsa "Verificar (0 tokens)" e intenta finalizar nuevamente.'],
          actions: ['retry'],
        }, { onRetry: finishOnboarding, onLogin: function () { startAgyLogin(); } });
      }
    } finally {
      state.busy = false;
      syncAgyControls();
    }
  }

  function addCustomApp() {
    const nameIn = el('input-custom-app-name');
    const pathIn = el('input-custom-app-path');
    const label = nameIn ? nameIn.value.trim() : '';
    const target = pathIn ? pathIn.value.trim() : '';
    if (!label || !target) return;
    state.customApps.push({
      id: 'custom_' + Date.now(), label: label, exe_or_path: target,
      launch_type: 'path', detected: true, selected: true,
    });
    if (nameIn) nameIn.value = '';
    if (pathIn) pathIn.value = '';
    renderAppChips();
  }

  async function hydrateInitialState() {
    renderModulesChips();
    renderAppChips();
    if (!hasApi('get_initial_state')) return;
    try {
      const init = await window.pywebview.api.get_initial_state();
      state.isExistingSetup = Boolean(init && (init.onboarding_completed || init.has_saved_config));
      if (init && init.audit) renderAuditReport(init.audit);
      if (window.AkaiOnboardingModels && init) {
        window.AkaiOnboardingModels.hydrate(init.models_catalog, init.custom_models, init.preset_summary, function (ok) {
          state.customModelsValid = Boolean(ok);
          syncAgyControls();
        });
      }
      if (init && init.preset) selectPreset(init.preset);
      if (init && (init.initial_focus || init.open_custom)) {
        window.focusOnboardingSection(init.initial_focus, Boolean(init.open_custom));
      }
      if (init && init.profile) {
        if (init.profile.name && el('input-user-name')) el('input-user-name').value = String(init.profile.name);
        if (init.profile.enabled_modules && Object.keys(init.profile.enabled_modules).length) {
          state.enabledModules = Object.assign({}, state.enabledModules, init.profile.enabled_modules);
          renderModulesChips();
        }
        if (Array.isArray(init.profile.suggested_apps)) state.suggestedApps = init.profile.suggested_apps;
        if (Array.isArray(init.profile.apps)) {
          const sugLabels = new Set(state.suggestedApps.map(function (a) { return String(a.label || '').trim().toLowerCase(); }));
          const regLabels = new Set(init.profile.apps.map(function (a) { return String(a.label || '').trim().toLowerCase(); }));
          state.suggestedApps.forEach(function (a) {
            if (regLabels.has(String(a.label || '').trim().toLowerCase())) a.selected = true;
          });
          state.customApps = init.profile.apps.filter(function (a) {
            return !sugLabels.has(String(a.label || '').trim().toLowerCase());
          });
        }
        renderAppChips();
      }
    } catch (_) {}
    syncAgyControls();
  }

  function openExternal(url) {
    if (url && hasApi('open_external_url')) window.pywebview.api.open_external_url(url);
  }

  function bindEvents() {
    const clicks = [
      ['tab-step-1', function () { setStep(1); }],
      ['tab-step-2', function () { setStep(2); }],
      ['btn-next-step2', function () { setStep(2); }],
      ['btn-back-step1', function () { setStep(1); }],
      ['btn-reaudit', runAudit],
      ['btn-install-agy-2', installAgyCli],
      ['btn-open-reinstall-modal', openReinstallModal],
      ['btn-cancel-reinstall', closeReinstallModal],
      ['btn-confirm-reinstall', confirmReinstallAgy],
      ['btn-agy-login', function () { startAgyLogin(); }],
      ['btn-agy-verify', verifyAgyConnection],
      ['btn-submit-agy-code', submitAgyCode],
      ['btn-retry-verify', retryVerifyAccount],
      ['btn-add-custom-app', addCustomApp],
      ['btn-finish-onboarding', finishOnboarding],
      ['preset-card-efficient', function () { selectPreset('efficient'); }],
      ['preset-card-maximum', function () { selectPreset('maximum'); }],
      ['preset-card-custom', function () { selectPreset('custom'); }],
      ['btn-open-auth-url', function () { openExternal(state.dynamicAuthUrl); }],
      ['btn-open-verify-url', function () { openExternal(state.dynamicVerifyUrl); }],
      ['btn-no-browser-toggle', toggleManualLinkMode],
      ['btn-close-abrupt', function () {
        stopLoginPolling();
        stopLoginFallbackTimer();
        state.loginFlowActive = false;
        setManualLinkMode(false);
        if (hasApi('close_abrupt')) window.pywebview.api.close_abrupt();
      }],
    ];
    clicks.forEach(function (pair) {
      const node = el(pair[0]);
      if (node) node.addEventListener('click', pair[1]);
    });

    const reinstallModal = el('reinstall-modal');
    if (reinstallModal) reinstallModal.addEventListener('click', function (e) { if (e.target === reinstallModal && !state.busy) closeReinstallModal(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && state.reinstallModalOpen && !state.busy) closeReinstallModal(); });
    el('input-agy-code').addEventListener('keydown', function (e) { if (e.key === 'Enter') submitAgyCode(); });
    document.querySelectorAll('.ob-btn-open-url').forEach(function (btn) { btn.addEventListener('click', function () { openExternal(btn.getAttribute('data-url')); }); });
    document.querySelectorAll('.ob-btn-copy-cmd').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const targetId = btn.getAttribute('data-copy-target');
        const codeNode = targetId ? el(targetId) : null;
        if (!codeNode || !navigator.clipboard) return;
        navigator.clipboard.writeText(codeNode.textContent.trim()).then(function () {
          const prev = btn.textContent; btn.textContent = 'Copiado';
          setTimeout(function () { btn.textContent = prev; }, 1400);
        }).catch(function () {});
      });
    });
    el('ob-titlebar').addEventListener('mousedown', function (e) {
      if (e.button !== 0 || e.target.closest('button')) return;
      if (hasApi('start_drag_onboarding')) window.pywebview.api.start_drag_onboarding();
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    bindEvents();
    if (window.AkaiOnboardingModels) {
      window.AkaiOnboardingModels.bind(function (ok) {
        state.customModelsValid = Boolean(ok);
        syncAgyControls();
      });
    }
    setManualLinkMode(false);
    setStep(1);
    if (window.pywebview && window.pywebview.api) {
      hydrateInitialState();
    } else {
      window.addEventListener('pywebviewready', hydrateInitialState, { once: true });
    }
  });
})();
