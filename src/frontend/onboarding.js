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

  const state = {
    step: 1,
    preset: 'efficient',
    agyInstalled: false,
    agyVerified: false,
    enabledModules: {
      apps: true,
      datetime: true,
      weather: true,
      telemetry: true,
      lighting: true,
      display: true,
      routines: true,
    },
    suggestedApps: [],
    customApps: [],
    busy: false,
  };

  function el(id) {
    return document.getElementById(id);
  }

  function hasApi(name) {
    return Boolean(window.pywebview && window.pywebview.api && typeof window.pywebview.api[name] === 'function');
  }

  function syncAgyControls() {
    const step1Install = el('step1-install-box');
    if (step1Install) step1Install.hidden = state.agyInstalled;

    const installDetails = el('agy-install-details');
    if (installDetails && !state.agyInstalled) installDetails.open = true;

    const finishBtn = el('btn-finish-onboarding');
    if (finishBtn) finishBtn.disabled = !state.agyVerified;

    const hint = el('finish-requirement-hint');
    if (hint) {
      if (state.agyVerified) {
        hint.textContent = 'Antigravity verificado · listo para finalizar';
        hint.classList.add('is-ready');
      } else if (!state.agyInstalled) {
        hint.textContent = 'Instala Antigravity CLI (agy) para continuar';
        hint.classList.remove('is-ready');
      } else {
        hint.textContent = 'Inicia sesión y verifica Antigravity para finalizar';
        hint.classList.remove('is-ready');
      }
    }
  }

  function setStep(stepNum) {
    state.step = stepNum === 2 ? 2 : 1;
    const isStep1 = state.step === 1;

    el('step-1').hidden = !isStep1;
    el('step-1').classList.toggle('is-active', isStep1);
    el('step-2').hidden = isStep1;
    el('step-2').classList.toggle('is-active', !isStep1);

    el('tab-step-1').classList.toggle('is-active', isStep1);
    el('tab-step-1').setAttribute('aria-selected', String(isStep1));
    el('tab-step-2').classList.toggle('is-active', !isStep1);
    el('tab-step-2').setAttribute('aria-selected', String(!isStep1));

    el('btn-back-step1').hidden = isStep1;
    el('btn-next-step2').hidden = !isStep1;
    el('btn-finish-onboarding').hidden = isStep1;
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
    b.type = 'button';
    b.className = 'ob-btn ob-btn-secondary';
    b.textContent = label;
    b.addEventListener('click', onClick);
    return b;
  }

  function renderErrorCard(slotId, card, handlers) {
    const slot = el(slotId);
    if (!slot) return;
    slot.innerHTML = '';
    if (!card || typeof card !== 'object') return;

    const wrap = document.createElement('div');
    wrap.className = 'ob-error-card';

    const title = document.createElement('div');
    title.className = 'ob-error-card-title';
    const dot = document.createElement('span');
    dot.className = 'ob-error-dot';
    title.appendChild(dot);
    title.appendChild(document.createTextNode(card.title || 'Incidencia detectada'));
    wrap.appendChild(title);

    const cause = document.createElement('p');
    cause.className = 'ob-error-card-cause';
    cause.textContent = card.cause || '';
    wrap.appendChild(cause);

    if (Array.isArray(card.steps) && card.steps.length) {
      const list = document.createElement('ul');
      list.className = 'ob-error-card-steps';
      card.steps.forEach(function (stepText) {
        const li = document.createElement('li');
        li.textContent = stepText;
        list.appendChild(li);
      });
      wrap.appendChild(list);
    }

    const actions = Array.isArray(card.actions) ? card.actions : [];
    if (actions.length && handlers) {
      const btnRow = document.createElement('div');
      btnRow.className = 'ob-error-card-actions';
      actions.forEach(function (act) {
        if (act === 'login_google' && handlers.onLogin) {
          btnRow.appendChild(makeMiniBtn('Iniciar sesión con Google', handlers.onLogin));
        } else if (act === 'retry' && handlers.onRetry) {
          btnRow.appendChild(makeMiniBtn('Reintentar', handlers.onRetry));
        } else if (act === 'show_guide' && handlers.onGuide) {
          btnRow.appendChild(makeMiniBtn('Ver guía', handlers.onGuide));
        }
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

      const row = document.createElement('div');
      row.className = 'ob-audit-item';

      const left = document.createElement('div');
      const title = document.createElement('div');
      title.className = 'ob-audit-item-title';
      title.textContent = chk.label || chk.id;
      const detail = document.createElement('div');
      detail.className = 'ob-audit-item-detail';
      detail.textContent = chk.detail || '';
      left.appendChild(title);
      left.appendChild(detail);

      const badge = document.createElement('span');
      badge.className = 'ob-badge';
      if (chk.status === 'ready') {
        badge.classList.add('ob-badge-ready');
        badge.textContent = 'Listo';
      } else if (chk.status === 'pending') {
        badge.classList.add('ob-badge-pending');
        badge.textContent = 'Pendiente';
        if (!firstBlockingError && chk.error) firstBlockingError = chk.error;
      } else {
        badge.textContent = 'Opcional';
      }

      row.appendChild(left);
      row.appendChild(badge);
      list.appendChild(row);
    });

    state.agyInstalled = agyReady;
    if (agyReady && authReady) {
      state.agyVerified = true;
      setBadge('agy-status-badge', 'Sesión activa', 'ready');
    } else if (!agyReady) {
      state.agyVerified = false;
    }

    if (audit && audit.all_required_ready) {
      setBadge('audit-summary-badge', 'Entorno listo', 'ready');
    } else {
      setBadge('audit-summary-badge', 'Requisitos pendientes', 'pending');
      if (firstBlockingError) {
        renderErrorCard('audit-error-slot', firstBlockingError, {
          onRetry: runAudit,
          onLogin: function () { setStep(2); startAgyLogin(); },
        });
      }
    }
    syncAgyControls();
  }

  function selectPreset(preset) {
    state.preset = preset === 'maximum' ? 'maximum' : 'efficient';
    const effCard = el('preset-card-efficient');
    const maxCard = el('preset-card-maximum');
    if (effCard) {
      const active = state.preset === 'efficient';
      effCard.classList.toggle('is-selected', active);
      effCard.setAttribute('aria-checked', String(active));
    }
    if (maxCard) {
      const active = state.preset === 'maximum';
      maxCard.classList.toggle('is-selected', active);
      maxCard.setAttribute('aria-checked', String(active));
    }
  }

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
      });
      grid.appendChild(chip);
    });
  }

  function renderAppChips() {
    const grid = el('ob-apps-grid');
    if (!grid) return;
    grid.innerHTML = '';
    const allApps = state.suggestedApps.concat(state.customApps);
    allApps.forEach(function (appItem) {
      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'ob-chip' + (appItem.selected ? ' is-active' : '');
      chip.textContent = appItem.label + (appItem.detected === false ? ' (manual)' : '');
      chip.addEventListener('click', function () {
        appItem.selected = !appItem.selected;
        chip.classList.toggle('is-active', Boolean(appItem.selected));
      });
      grid.appendChild(chip);
    });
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

  async function startAgyLogin() {
    if (!hasApi('start_agy_login') || state.busy) return;
    state.busy = true;
    clearErrorCard('agy-error-slot');
    const box = el('agy-result-box');
    box.hidden = false;
    box.textContent = 'Abriendo inicio de sesión con Google en Antigravity...';
    setBadge('agy-status-badge', 'Iniciando sesión...', 'neutral');
    try {
      const noBrowser = Boolean(el('chk-no-browser') && el('chk-no-browser').checked);
      const res = await window.pywebview.api.start_agy_login({ no_browser: noBrowser });
      if (res && res.ok) {
        box.textContent = 'Sesión iniciada. Pulsa "Verificar conexión (0 tokens)" para confirmar.';
        setBadge('agy-status-badge', 'Sesión iniciada', 'ready');
        await runAudit();
      } else {
        state.agyVerified = false;
        box.hidden = true;
        setBadge('agy-status-badge', 'Pendiente', 'pending');
        renderErrorCard('agy-error-slot', res && res.error, {
          onLogin: startAgyLogin,
          onRetry: verifyAgyConnection,
          onGuide: function () { setStep(1); },
        });
      }
    } finally {
      state.busy = false;
      syncAgyControls();
    }
  }

  async function verifyAgyConnection() {
    if (!hasApi('verify_agy_connection') || state.busy) return;
    state.busy = true;
    clearErrorCard('agy-error-slot');
    const box = el('agy-result-box');
    box.hidden = false;
    box.textContent = 'Consultando /usage (0 tokens)...';
    setBadge('agy-status-badge', 'Verificando...', 'neutral');
    try {
      const res = await window.pywebview.api.verify_agy_connection();
      if (res && res.ok) {
        state.agyInstalled = true;
        state.agyVerified = true;
        const weeklyTxt = typeof res.weekly_remaining_pct === 'number' ? res.weekly_remaining_pct + '% semanal' : 'semanal activo';
        const fiveTxt = typeof res.five_hour_remaining_pct === 'number' ? ' · ' + res.five_hour_remaining_pct + '% (5h)' : '';
        box.textContent = 'Conectado con éxito (0 tokens consumidos). Cuota disponible: ' + weeklyTxt + fiveTxt + '.';
        setBadge('agy-status-badge', 'Operativo', 'ready');
        await runAudit();
      } else {
        state.agyVerified = false;
        box.hidden = true;
        setBadge('agy-status-badge', 'Error', 'pending');
        renderErrorCard('agy-error-slot', res && res.error, {
          onLogin: startAgyLogin,
          onRetry: verifyAgyConnection,
          onGuide: function () { setStep(1); },
        });
      }
    } finally {
      state.busy = false;
      syncAgyControls();
    }
  }

  async function finishOnboarding() {
    if (!hasApi('complete_onboarding') || state.busy || !state.agyVerified) return;
    state.busy = true;
    clearErrorCard('complete-error-slot');
    const selectedApps = state.suggestedApps.concat(state.customApps).filter(function (a) { return a.selected; });
    const userName = el('input-user-name') ? el('input-user-name').value.trim() : '';

    try {
      const res = await window.pywebview.api.complete_onboarding({
        preset: state.preset,
        user_name: userName || null,
        enabled_modules: state.enabledModules,
        selected_apps: selectedApps,
      });
      if (!res || !res.ok) {
        renderErrorCard('complete-error-slot', (res && res.error) || {
          title: 'No se pudo completar el asistente',
          cause: 'Verifica que Antigravity CLI esté instalado y autenticado antes de finalizar.',
          steps: ['Pulsa "Verificar conexión (0 tokens)" e intenta finalizar nuevamente.'],
          actions: ['retry'],
        }, { onRetry: finishOnboarding, onLogin: startAgyLogin });
      }
    } finally {
      state.busy = false;
    }
  }

  function addCustomApp() {
    const nameIn = el('input-custom-app-name');
    const pathIn = el('input-custom-app-path');
    const label = nameIn ? nameIn.value.trim() : '';
    const target = pathIn ? pathIn.value.trim() : '';
    if (!label || !target) return;
    state.customApps.push({
      id: 'custom_' + Date.now(),
      label: label,
      exe_or_path: target,
      launch_type: 'path',
      detected: true,
      selected: true,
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
      if (init && init.audit) renderAuditReport(init.audit);
      if (init && init.preset) selectPreset(init.preset);
      if (init && init.profile) {
        if (init.profile.name && el('input-user-name')) {
          el('input-user-name').value = String(init.profile.name);
        }
        if (init.profile.enabled_modules && Object.keys(init.profile.enabled_modules).length) {
          state.enabledModules = Object.assign({}, state.enabledModules, init.profile.enabled_modules);
          renderModulesChips();
        }
        if (Array.isArray(init.profile.suggested_apps)) {
          state.suggestedApps = init.profile.suggested_apps;
        }
        if (Array.isArray(init.profile.apps)) {
          const sugLabels = new Set(state.suggestedApps.map(function (a) {
            return String(a.label || '').trim().toLowerCase();
          }));
          const regLabels = new Set(init.profile.apps.map(function (a) {
            return String(a.label || '').trim().toLowerCase();
          }));
          state.suggestedApps.forEach(function (a) {
            if (regLabels.has(String(a.label || '').trim().toLowerCase())) {
              a.selected = true;
            }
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

  function bindEvents() {
    el('tab-step-1').addEventListener('click', function () { setStep(1); });
    el('tab-step-2').addEventListener('click', function () { setStep(2); });
    el('btn-next-step2').addEventListener('click', function () { setStep(2); });
    el('btn-back-step1').addEventListener('click', function () { setStep(1); });
    el('btn-reaudit').addEventListener('click', runAudit);
    el('btn-agy-login').addEventListener('click', startAgyLogin);
    el('btn-agy-verify').addEventListener('click', verifyAgyConnection);
    el('btn-add-custom-app').addEventListener('click', addCustomApp);
    el('btn-finish-onboarding').addEventListener('click', finishOnboarding);

    el('preset-card-efficient').addEventListener('click', function () { selectPreset('efficient'); });
    el('preset-card-maximum').addEventListener('click', function () { selectPreset('maximum'); });

    document.querySelectorAll('.ob-btn-open-url').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const url = btn.getAttribute('data-url');
        if (url && hasApi('open_external_url')) window.pywebview.api.open_external_url(url);
      });
    });

    document.querySelectorAll('.ob-btn-copy-cmd').forEach(function (btn) {
      btn.addEventListener('click', function () {
        const targetId = btn.getAttribute('data-copy-target');
        const codeNode = targetId ? el(targetId) : null;
        if (!codeNode || !navigator.clipboard) return;
        navigator.clipboard.writeText(codeNode.textContent.trim()).then(function () {
          const prev = btn.textContent;
          btn.textContent = 'Copiado';
          setTimeout(function () { btn.textContent = prev; }, 1400);
        }).catch(function () {});
      });
    });

    el('btn-close-abrupt').addEventListener('click', function () {
      if (hasApi('close_abrupt')) window.pywebview.api.close_abrupt();
    });

    el('ob-titlebar').addEventListener('mousedown', function (e) {
      if (e.button !== 0 || e.target.closest('button')) return;
      if (hasApi('start_drag_onboarding')) window.pywebview.api.start_drag_onboarding();
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    bindEvents();
    setStep(1);
    if (window.pywebview && window.pywebview.api) {
      hydrateInitialState();
    } else {
      window.addEventListener('pywebviewready', hydrateInitialState, { once: true });
    }
  });
})();
