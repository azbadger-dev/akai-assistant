// ==========================================================================
// AKAI OS ASSISTANT — CONTROLADOR DEL DOCK COMPACTO (app.js)
// Puente resiliente entre UI y backend Python (PyWebView API)
// ==========================================================================

(function() {
  let visualizerInstance = null;
  let isCollapsing = false;
  let desiredVizState = 'STANDBY';
  let desiredVizOptions = {};
  let pendingThinkingUpdate = null;
  let isFallbackActive = false;
  let fallbackMessage = '';
  let isDeepFocusActive = false;
  let isSettingsOpen = false;
  let settingsToggleInFlight = false;
  let currentSettingsStatusKey = 'WAITING';
  let currentSettingsStatusLabel = 'En espera';
  let currentVoiceVolume = 1.0;
  let lastAudibleVoiceVolume = 0.20;
  let hasAudibleVoiceHistory = false;
  let hasUserAdjustedVolume = false;
  let isDraggingVoiceSlider = false;
  let cachedPreviewAudioB64 = null;
  let wheelCommitTimer = null;
  let lastSpokenAudioB64 = null;
  let isReplayPlaying = false;
  let replaySessionToken = 0;
  let replayTransitionInFlight = false;
  let lastReplayClickAt = 0;
  let micLockEnabled = true;
  let micLockActive = false;
  let micLockApp = '';
  let micLockToggleInFlight = false;
  let lastMicLockClickAt = 0;
  let mediaLockEnabled = true;
  let mediaLockActive = false;
  let mediaLockMode = 'none';
  let mediaLockApp = '';
  let mediaLockToggleInFlight = false;
  let lastMediaLockClickAt = 0;
  let fastPathEnabledModules = {
    apps: true,
    datetime: true,
    weather: true,
    telemetry: true,
    lighting: true,
    display: true,
    routines: true
  };
  let fastPathRoutinesTotal = 0;
  let fastPathRoutinesActive = 0;
  let fastPathRoutineNames = [];
  let fastPathToggleInFlight = false;
  let lastFastPathClickAt = 0;
  let currentSettingsPage = 0;
  let lastSettingsWheelAt = 0;
  let activeBackendEpoch = 0;
  let localFlowCounter = 1000;
  let settingsCloseTimer = null;
  let previewCloseTimer = null;
  let collapseStandbyTimer = null;
  let minimizeAnimTimer = null;
  let restoreAnimTimer = null;
  let lastStatusOrbText = 'Esperando llamado...';

  function bumpFlowEpoch(explicitEpoch = 0) {
    if (explicitEpoch && Number.isFinite(Number(explicitEpoch))) {
      activeBackendEpoch = Number(explicitEpoch);
    } else {
      localFlowCounter += 1;
      activeBackendEpoch = localFlowCounter;
    }
    return activeBackendEpoch;
  }

  function clearAllLifecycleTimers() {
    if (collapseStandbyTimer) {
      clearTimeout(collapseStandbyTimer);
      collapseStandbyTimer = null;
    }
    if (minimizeAnimTimer) {
      clearTimeout(minimizeAnimTimer);
      minimizeAnimTimer = null;
    }
    if (restoreAnimTimer) {
      clearTimeout(restoreAnimTimer);
      restoreAnimTimer = null;
    }
  }

  function clearTransitionClasses(container) {
    if (!container) return;
    container.classList.remove(
      'dock-emerging',
      'dock-collapsing',
      'dock-minimizing',
      'mini-pre-spring',
      'mini-spring-in',
      'mini-exiting',
      'dock-pre-spring',
      'dock-spring-in'
    );
  }

  function formatMicLockStatusLabel(appName) {
    const clean = String(appName || '').trim();
    if (!clean) {
      return 'Pausado (micrófono en uso)';
    }
    const clipped = clean.length > 18 ? (clean.slice(0, 17).trimEnd() + '…') : clean;
    return 'Pausado · ' + clipped;
  }

  function renderAutoPauseRowUI() {
    const row = document.getElementById('auto-pause-control');
    if (!row) {
      return;
    }
    const anyEnabled = Boolean(micLockEnabled || mediaLockEnabled);
    const anyHolding = Boolean((micLockEnabled && micLockActive) || (mediaLockEnabled && mediaLockActive));
    row.classList.toggle('is-all-disabled', !anyEnabled);
    row.classList.toggle('is-holding', anyEnabled && anyHolding);
    if (!anyEnabled) {
      row.title = 'Auto-pausa desactivada (activa micrófono o altavoz a la izquierda)';
    } else if (micLockEnabled && mediaLockEnabled) {
      row.title = 'Auto-pausa activa para micrófono y audio externo';
    } else if (micLockEnabled) {
      row.title = 'Auto-pausa activa solo para micrófono';
    } else {
      row.title = 'Auto-pausa activa solo para audio multimedia externo';
    }
  }

  function renderMicLockUI() {
    const btn = document.getElementById('btn-mic-lock-toggle');
    if (btn) {
      const isPaused = Boolean(micLockEnabled && micLockActive);
      const isDisabled = !micLockEnabled;
      btn.classList.toggle('is-active', Boolean(micLockEnabled));
      btn.classList.toggle('is-paused', isPaused);
      btn.classList.toggle('is-disabled', isDisabled);
      btn.setAttribute('aria-pressed', micLockEnabled ? 'true' : 'false');

      if (isDisabled) {
        btn.title = 'Auto-pausa de micrófono desactivada (clic para activar)';
      } else if (isPaused) {
        btn.title = micLockApp
          ? ('Escucha pasiva pausada: micrófono en uso por ' + micLockApp)
          : 'Escucha pasiva pausada (micrófono en uso por otra app)';
      } else {
        btn.title = 'Auto-pausa de micrófono activa: pausa escucha pasiva si otra app usa el micro';
      }
    }
    renderAutoPauseRowUI();
  }

  const FASTPATH_MODULE_LABELS = {
    apps: 'Aplicaciones',
    datetime: 'Fecha y hora',
    weather: 'Clima local',
    telemetry: 'Telemetría PC',
    lighting: 'Iluminación',
    display: 'Pantallas',
    routines: 'Rutinas'
  };

  function renderFastPathUI() {
    const switches = document.querySelectorAll('.fastpath-module-switch');
    switches.forEach(function(btn) {
      const mod = btn.dataset.module;
      if (!mod) {
        return;
      }
      const isEnabled = fastPathEnabledModules[mod] !== false;
      const label = FASTPATH_MODULE_LABELS[mod] || mod;
      btn.classList.toggle('is-active', isEnabled);
      btn.classList.toggle('is-disabled', !isEnabled);
      btn.setAttribute('aria-pressed', isEnabled ? 'true' : 'false');
      btn.title = isEnabled
        ? (label + ' activo (clic para desactivar)')
        : (label + ' desactivado (clic para activar)');
    });

    const row1 = document.getElementById('fastpath-domains-row-1');
    if (row1) {
      const anyRow1 = Boolean(
        fastPathEnabledModules.apps !== false ||
        fastPathEnabledModules.datetime !== false ||
        fastPathEnabledModules.weather !== false
      );
      row1.classList.toggle('is-all-disabled', !anyRow1);
    }

    const row2 = document.getElementById('fastpath-domains-row-2');
    if (row2) {
      const anyRow2 = Boolean(
        fastPathEnabledModules.telemetry !== false ||
        fastPathEnabledModules.lighting !== false ||
        fastPathEnabledModules.display !== false ||
        fastPathEnabledModules.routines !== false
      );
      row2.classList.toggle('is-all-disabled', !anyRow2);
    }

    const summaryEl = document.getElementById('fastpath-routines-summary');
    const badgeEl = document.getElementById('fastpath-routines-badge');
    const routinesModuleEnabled = fastPathEnabledModules.routines !== false;
    if (summaryEl && badgeEl) {
      summaryEl.classList.toggle('is-paused', !routinesModuleEnabled);
      summaryEl.classList.toggle('has-routines', routinesModuleEnabled && fastPathRoutinesActive > 0);
      if (!routinesModuleEnabled) {
        badgeEl.textContent = 'En pausa';
        summaryEl.title = 'Módulo de rutinas desactivado en Fast-Path · Clic para abrir gestor';
      } else if (fastPathRoutinesActive > 0) {
        badgeEl.textContent = fastPathRoutinesActive === 1
          ? '1 activa'
          : (fastPathRoutinesActive + ' activas');
        summaryEl.title = (fastPathRoutineNames.length
          ? ('Rutinas activas: ' + fastPathRoutineNames.join(', '))
          : (badgeEl.textContent + ' en Fast-Path')) + ' · Clic para abrir gestor';
      } else {
        badgeEl.textContent = '0 activas';
        summaryEl.title = (fastPathRoutinesTotal > 0
          ? (fastPathRoutinesTotal + ' rutinas registradas (0 activas)')
          : 'Sin rutinas registradas aún') + ' · Clic para abrir gestor';
      }
    }
  }

  function applyFastPathSnapshot(fp) {
    if (!fp || typeof fp !== 'object') {
      return;
    }
    if (fp.enabled_modules && typeof fp.enabled_modules === 'object') {
      Object.keys(fastPathEnabledModules).forEach(function(mod) {
        if (typeof fp.enabled_modules[mod] === 'boolean') {
          fastPathEnabledModules[mod] = fp.enabled_modules[mod];
        }
      });
    }
    if (typeof fp.routines_total === 'number' && Number.isFinite(fp.routines_total)) {
      fastPathRoutinesTotal = Math.max(0, Math.trunc(fp.routines_total));
    }
    if (typeof fp.routines_active === 'number' && Number.isFinite(fp.routines_active)) {
      fastPathRoutinesActive = Math.max(0, Math.trunc(fp.routines_active));
    }
    if (Array.isArray(fp.routine_names)) {
      fastPathRoutineNames = fp.routine_names.map(function(n) { return String(n || '').trim(); }).filter(Boolean);
    }
    renderFastPathUI();
  }

  function renderMediaLockUI() {
    const btn = document.getElementById('btn-media-lock-toggle');
    if (btn) {
      const isHolding = Boolean(mediaLockEnabled && mediaLockActive);
      const isDucked = isHolding && mediaLockMode === 'ducked';
      const isDisabled = !mediaLockEnabled;
      btn.classList.toggle('is-active', Boolean(mediaLockEnabled));
      btn.classList.toggle('is-holding', isHolding);
      btn.classList.toggle('is-disabled', isDisabled);
      btn.setAttribute('aria-pressed', mediaLockEnabled ? 'true' : 'false');

      if (isDisabled) {
        btn.title = 'Auto-pausa de audio externo desactivada (clic para activar)';
      } else if (isHolding) {
        if (isDucked) {
          btn.title = mediaLockApp
            ? ('Audio atenuado temporalmente: ' + mediaLockApp)
            : 'Audio externo atenuado temporalmente mientras Akai opera';
        } else {
          btn.title = mediaLockApp
            ? ('Multimedia pausado temporalmente: ' + mediaLockApp)
            : 'Multimedia externo pausado temporalmente mientras Akai opera';
        }
      } else {
        btn.title = 'Auto-pausa multimedia activa: pausa o atenúa audio externo cuando Akai escucha o habla';
      }
    }
    renderAutoPauseRowUI();
  }

  function getSettingsButton() {
    return document.getElementById('btn-settings-dock');
  }

  function getSettingsStatusDot() {
    return document.getElementById('settings-status-dot');
  }

  function getSettingsStatusLabel() {
    return document.getElementById('settings-status-label');
  }

  function getSettingsProfileLabel() {
    return document.getElementById('settings-profile-label');
  }

  function normalizeVoiceVolume(rawVol) {
    const parsed = Number(rawVol);
    if (!Number.isFinite(parsed)) {
      return 1.0;
    }
    const clamped = Math.max(0.0, Math.min(1.0, parsed));
    return Math.round(clamped * 100) / 100;
  }

  function renderVoiceVolumeUI(vol) {
    const normalized = normalizeVoiceVolume(vol);
    const pct = Math.round(normalized * 100);
    const isMuted = (pct <= 0);

    const row = document.getElementById('voice-volume-control');
    const btnMute = document.getElementById('btn-voice-mute');
    const slider = document.getElementById('voice-volume-slider');
    const percentLabel = document.getElementById('voice-volume-percent');

    if (row) {
      row.classList.toggle('is-muted', isMuted);
    }
    if (btnMute) {
      btnMute.classList.toggle('is-muted', isMuted);
      btnMute.setAttribute('aria-pressed', isMuted ? 'true' : 'false');
      btnMute.title = isMuted ? 'Reactivar voz de Akai' : 'Silenciar voz de Akai';
    }
    if (slider) {
      slider.value = String(pct);
      slider.style.setProperty('--volume-pct', pct + '%');
      slider.setAttribute('aria-valuenow', String(pct));
      slider.setAttribute('aria-valuetext', pct + '%');
    }
    if (percentLabel) {
      percentLabel.textContent = pct + '%';
    }
  }

  function applyLocalVoiceVolume(vol) {
    const normalized = normalizeVoiceVolume(vol);
    currentVoiceVolume = normalized;
    if (normalized > 0) {
      lastAudibleVoiceVolume = normalized;
      hasAudibleVoiceHistory = true;
    }
    renderVoiceVolumeUI(normalized);
    const viz = getVisualizer();
    if (viz && typeof viz.setVoiceVolume === 'function') {
      viz.setVoiceVolume(normalized);
    }
    return normalized;
  }

  function isAkaiBusyForVolumePreview() {
    const viz = getVisualizer();
    if (viz && (
      viz.isAckPlaying ||
      viz.isFinalPlaying ||
      viz.duckingTimeout ||
      viz.state === 'LISTENING' ||
      viz.state === 'THINKING' ||
      (viz.state === 'SPEAKING' && !viz.isPreviewPlaying)
    )) {
      return true;
    }
    if (
      currentSettingsStatusKey === 'LISTENING' ||
      currentSettingsStatusKey === 'THINKING' ||
      currentSettingsStatusKey === 'REASONING_HIGH' ||
      (currentSettingsStatusKey === 'SPEAKING' && !(viz && viz.isPreviewPlaying))
    ) {
      return true;
    }
    if (
      desiredVizState === 'LISTENING' ||
      desiredVizState === 'THINKING' ||
      (desiredVizState === 'SPEAKING' && !(viz && viz.isPreviewPlaying))
    ) {
      return true;
    }
    return false;
  }

  async function commitVoiceVolume(vol, triggerPreview = true) {
    const normalized = applyLocalVoiceVolume(vol);
    if (window.pywebview && window.pywebview.api && window.pywebview.api.set_voice_volume) {
      try {
        await window.pywebview.api.set_voice_volume(normalized);
      } catch (_) {}
    }

    if (!triggerPreview || normalized <= 0 || isAkaiBusyForVolumePreview()) {
      return;
    }

    let previewB64 = cachedPreviewAudioB64;
    if (!previewB64 && window.pywebview && window.pywebview.api && window.pywebview.api.get_volume_preview_audio) {
      try {
        const res = await window.pywebview.api.get_volume_preview_audio();
        if (res && res.ok && res.audio) {
          cachedPreviewAudioB64 = res.audio;
          previewB64 = res.audio;
        }
      } catch (_) {}
    }

    if (!previewB64 || currentVoiceVolume <= 0 || isAkaiBusyForVolumePreview()) {
      return;
    }

    const viz = getVisualizer();
    if (viz && typeof viz.playVolumePreview === 'function') {
      viz.playVolumePreview(previewB64);
    }
  }

  async function syncVoiceVolumeFromBackend() {
    if (hasUserAdjustedVolume) {
      return;
    }
    if (window.pywebview && window.pywebview.api && window.pywebview.api.get_voice_volume) {
      try {
        const vol = await window.pywebview.api.get_voice_volume();
        if (!hasUserAdjustedVolume && typeof vol === 'number' && Number.isFinite(vol)) {
          applyLocalVoiceVolume(vol);
        }
      } catch (_) {}
    }
  }

  function syncSettingsStatusIndicator(statusKey, labelText, profileLabelOverride) {
    const normalizedKey = String(statusKey || currentSettingsStatusKey || 'WAITING').toUpperCase();
    currentSettingsStatusKey = normalizedKey;

    let effectiveKey = normalizedKey;
    let effectiveLabel = labelText || currentSettingsStatusLabel || 'En espera';
    const isIdleState = (effectiveKey === 'WAITING' || effectiveKey === 'STANDBY' || effectiveKey === 'FALLBACK');
    const isMicPaused = Boolean(micLockEnabled && micLockActive && isIdleState);

    if (isMicPaused) {
      effectiveLabel = formatMicLockStatusLabel(micLockApp);
    } else if (isFallbackActive && isIdleState) {
      effectiveKey = 'FALLBACK';
      effectiveLabel = 'Modo contingencia [Alexa]';
    } else if (!labelText) {
      const labelMap = {
        STANDBY: 'En espera (reposo)',
        WAITING: 'En espera',
        LISTENING: 'Escuchando...',
        THINKING: 'Procesando...',
        SPEAKING: 'Hablando...',
        REASONING_HIGH: 'Razonamiento avanzado',
        FALLBACK: 'Modo contingencia [Alexa]'
      };
      effectiveLabel = labelMap[effectiveKey] || 'En espera';
    }
    currentSettingsStatusLabel = effectiveLabel;

    const dot = getSettingsStatusDot();
    if (dot) {
      let dotClass = 'dot-waiting';
      if (isMicPaused) {
        dotClass = 'dot-mic-paused';
      } else if (effectiveKey === 'FALLBACK') {
        dotClass = 'dot-fallback';
      } else if (isDeepFocusActive || effectiveKey === 'REASONING_HIGH') {
        dotClass = 'dot-deep-focus';
      } else if (effectiveKey === 'LISTENING') {
        dotClass = 'dot-listening';
      } else if (effectiveKey === 'THINKING') {
        dotClass = 'dot-thinking';
      } else if (effectiveKey === 'SPEAKING') {
        dotClass = 'dot-speaking';
      }
      dot.className = 'settings-status-dot ' + dotClass;
    }

    const statusEl = getSettingsStatusLabel();
    if (statusEl) {
      statusEl.textContent = effectiveLabel;
    }

    const profileEl = getSettingsProfileLabel();
    if (profileEl) {
      const ml = window.__akaiModelLabels || {};
      const fallbackLbl = isDeepFocusActive ? (ml.profile_high || 'Avanzado') : (ml.profile_low || 'Base');
      profileEl.textContent = profileLabelOverride || fallbackLbl;
    }
    refreshReplayButtonUI();
  }

  function isAkaiBusyForReplay() {
    if (isCollapsing) {
      return true;
    }
    const viz = getVisualizer();
    if (viz && (
      viz.isAckPlaying ||
      viz.isFinalPlaying ||
      viz.duckingTimeout ||
      viz.state === 'LISTENING' ||
      viz.state === 'THINKING' ||
      (viz.state === 'SPEAKING' && !viz.isPreviewPlaying && !viz.isReplayPlaying)
    )) {
      return true;
    }
    if (
      currentSettingsStatusKey === 'LISTENING' ||
      currentSettingsStatusKey === 'THINKING' ||
      currentSettingsStatusKey === 'REASONING_HIGH' ||
      (currentSettingsStatusKey === 'SPEAKING' && !isReplayPlaying && !(viz && (viz.isPreviewPlaying || viz.isReplayPlaying)))
    ) {
      return true;
    }
    if (
      desiredVizState === 'LISTENING' ||
      desiredVizState === 'THINKING' ||
      (desiredVizState === 'SPEAKING' && !isReplayPlaying && !(viz && (viz.isPreviewPlaying || viz.isReplayPlaying)))
    ) {
      return true;
    }
    return false;
  }

  function refreshReplayButtonUI() {
    const btn = document.getElementById('btn-voice-replay');
    const badge = document.getElementById('voice-replay-badge');
    if (!btn) {
      return;
    }

    btn.classList.remove('is-empty', 'is-ready', 'is-playing', 'is-busy');

    if (isReplayPlaying) {
      btn.classList.add('is-playing');
      btn.disabled = false;
      btn.setAttribute('aria-pressed', 'true');
      btn.title = 'Detener repetición del audio actual';
      if (badge) badge.textContent = 'Detener';
      return;
    }

    if (!lastSpokenAudioB64) {
      btn.classList.add('is-empty');
      btn.disabled = true;
      btn.setAttribute('aria-pressed', 'false');
      btn.title = 'Sin locución reciente para repetir';
      if (badge) badge.textContent = 'Sin audio';
      return;
    }

    if (isAkaiBusyForReplay()) {
      btn.classList.add('is-busy');
      btn.disabled = true;
      btn.setAttribute('aria-pressed', 'false');
      btn.title = 'Disponible cuando Akai termine su tarea actual';
      if (badge) badge.textContent = 'Ocupado';
      return;
    }

    btn.classList.add('is-ready');
    btn.disabled = false;
    btn.setAttribute('aria-pressed', 'false');
    btn.title = 'Repetir la última respuesta hablada de Akai';
    if (badge) badge.textContent = 'Listo';
  }

  function stopReplayPlayback(options = {}) {
    const restoreVisual = options.restoreVisual !== false;
    const notifyBackend = options.notifyBackend !== false;
    const wasReplay = isReplayPlaying;
    isReplayPlaying = false;
    replaySessionToken += 1;

    const viz = getVisualizer();
    if (viz && (viz.isReplayPlaying || viz._replayCleanup) && typeof viz.stopReplayAudio === 'function') {
      viz.stopReplayAudio(restoreVisual);
    }

    if (restoreVisual) {
      desiredVizState = 'WAITING';
      applyVizState('WAITING');
      syncSettingsStatusIndicator('WAITING', 'En espera');
    }

    if (notifyBackend && wasReplay && window.pywebview && window.pywebview.api && window.pywebview.api.set_replay_state) {
      try {
        window.pywebview.api.set_replay_state(false);
      } catch (_) {}
    }

    refreshReplayButtonUI();
  }

  async function startReplayPlayback() {
    if (replayTransitionInFlight || isReplayPlaying || !lastSpokenAudioB64 || isAkaiBusyForReplay()) {
      return;
    }
    const audioToPlay = lastSpokenAudioB64;
    const token = ++replaySessionToken;
    replayTransitionInFlight = true;

    try {
      // RF-8: Auto-reactivación desde Mute (0%)
      if (currentVoiceVolume <= 0) {
        const restoreVol = (hasAudibleVoiceHistory && lastAudibleVoiceVolume > 0)
          ? lastAudibleVoiceVolume
          : 0.20;
        hasUserAdjustedVolume = true;
        isDraggingVoiceSlider = false;
        if (wheelCommitTimer) {
          clearTimeout(wheelCommitTimer);
          wheelCommitTimer = null;
        }
        await commitVoiceVolume(restoreVol, false);
      }

      if (token !== replaySessionToken || isReplayPlaying || isAkaiBusyForReplay()) {
        return;
      }

      let backendLocked = false;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.set_replay_state) {
        try {
          const res = await window.pywebview.api.set_replay_state(true);
          if (res && res.ok === false) {
            return;
          }
          backendLocked = true;
        } catch (_) {}
      }

      if (token !== replaySessionToken || isReplayPlaying || isAkaiBusyForReplay()) {
        if (backendLocked && window.pywebview && window.pywebview.api && window.pywebview.api.set_replay_state) {
          try {
            window.pywebview.api.set_replay_state(false);
          } catch (_) {}
        }
        return;
      }

      const viz = getVisualizer();
      if (!viz || typeof viz.playReplayAudio !== 'function') {
        if (backendLocked && window.pywebview && window.pywebview.api && window.pywebview.api.set_replay_state) {
          try {
            window.pywebview.api.set_replay_state(false);
          } catch (_) {}
        }
        return;
      }

      isReplayPlaying = true;
      desiredVizState = 'SPEAKING';
      syncSettingsStatusIndicator('SPEAKING', 'Hablando...');

      const started = viz.playReplayAudio(audioToPlay, function() {
        if (token !== replaySessionToken || !isReplayPlaying) {
          return;
        }
        stopReplayPlayback({ restoreVisual: true, notifyBackend: true });
      });

      if (!started && isReplayPlaying) {
        stopReplayPlayback({ restoreVisual: true, notifyBackend: true });
      }
    } finally {
      replayTransitionInFlight = false;
      refreshReplayButtonUI();
    }
  }

  function setSettingsPage(pageIndex) {
    const slotsContainer = document.getElementById('settings-future-slots');
    if (!slotsContainer) {
      return;
    }
    const pages = slotsContainer.querySelectorAll('.settings-slots-page');
    if (!pages.length) {
      return;
    }
    const totalPages = pages.length;
    const parsed = Number(pageIndex);
    const targetPage = Math.max(0, Math.min(totalPages - 1, Number.isFinite(parsed) ? Math.trunc(parsed) : 0));
    currentSettingsPage = targetPage;

    pages.forEach(function(pageEl, index) {
      const pageNum = pageEl.dataset.page !== undefined ? Number(pageEl.dataset.page) : index;
      const isActive = (pageNum === targetPage);
      pageEl.classList.toggle('is-active', isActive);
      pageEl.setAttribute('aria-hidden', isActive ? 'false' : 'true');
    });

    const dots = slotsContainer.querySelectorAll('.settings-page-dot');
    dots.forEach(function(dotEl, index) {
      const dotPage = dotEl.dataset.page !== undefined ? Number(dotEl.dataset.page) : index;
      const isActive = (dotPage === targetPage);
      dotEl.classList.toggle('is-active', isActive);
      if (isActive) {
        dotEl.setAttribute('aria-current', 'page');
      } else {
        dotEl.removeAttribute('aria-current');
      }
    });

    const prevBtn = document.getElementById('btn-settings-prev-page');
    if (prevBtn) {
      const hidePrev = (targetPage <= 0);
      if (hidePrev && document.activeElement === prevBtn) {
        try {
          prevBtn.blur();
        } catch (_) {}
      }
      prevBtn.classList.toggle('is-hidden', hidePrev);
      prevBtn.setAttribute('aria-hidden', hidePrev ? 'true' : 'false');
      prevBtn.setAttribute('tabindex', hidePrev ? '-1' : '0');
      prevBtn.disabled = hidePrev;
    }

    const nextBtn = document.getElementById('btn-settings-next-page');
    if (nextBtn) {
      const hideNext = (targetPage >= totalPages - 1);
      if (hideNext && document.activeElement === nextBtn) {
        try {
          nextBtn.blur();
        } catch (_) {}
      }
      nextBtn.classList.toggle('is-hidden', hideNext);
      nextBtn.setAttribute('aria-hidden', hideNext ? 'true' : 'false');
      nextBtn.setAttribute('tabindex', hideNext ? '-1' : '0');
      nextBtn.disabled = hideNext;
    }
  }

  function applySettingsOpenState(openState, immediate = false) {
    isSettingsOpen = !!openState;
    const container = getDockContainer();
    const btn = getSettingsButton();
    if (settingsCloseTimer) {
      clearTimeout(settingsCloseTimer);
      settingsCloseTimer = null;
    }
    if (container) {
      if (isSettingsOpen && !container.classList.contains('mini-mode')) {
        container.classList.remove('settings-closing');
        container.classList.add('settings-open');
      } else {
        const wasOpen = container.classList.contains('settings-open');
        container.classList.remove('settings-open');
        isSettingsOpen = false;
        const settingsModule = document.getElementById('settings-module');
        if (settingsModule && document.activeElement && settingsModule.contains(document.activeElement)) {
          try {
            document.activeElement.blur();
          } catch (_) {}
        }
        if (!immediate && wasOpen && !container.classList.contains('mini-mode')) {
          container.classList.add('settings-closing');
          settingsCloseTimer = setTimeout(function() {
            settingsCloseTimer = null;
            container.classList.remove('settings-closing');
            if (window.pywebview && window.pywebview.api && window.pywebview.api.sync_dock_hit_region) {
              try {
                window.pywebview.api.sync_dock_hit_region();
              } catch (_) {}
            }
          }, 300);
        } else {
          container.classList.remove('settings-closing');
        }
      }
    }
    if (btn) {
      btn.classList.toggle('is-active', isSettingsOpen);
      btn.setAttribute('aria-expanded', isSettingsOpen ? 'true' : 'false');
    }
  }

  function applySettingsStateSnapshot(state) {
    if (!state || typeof state !== 'object') {
      return;
    }
    if (state.preset_labels && typeof state.preset_labels === 'object') {
      window.setModelLabelsState(state.preset_labels);
    } else if (state.advanced_badge) {
      window.setModelLabelsState({
        advanced_badge: state.advanced_badge,
        profile_low: state.base_family_label ? ('Base · ' + state.base_family_label) : undefined,
        profile_high: state.advanced_family_label ? ('Avanzado · ' + state.advanced_family_label) : undefined,
      });
    }
    if (typeof state.reasoning_mode === 'string') {
      isDeepFocusActive = (state.reasoning_mode === 'HIGH');
      const container = getDockContainer();
      if (container) {
        container.classList.toggle('dock-deep-focus', isDeepFocusActive);
      }
      const neonPill = document.getElementById('status-neon-pill');
      if (neonPill) {
        neonPill.setAttribute('aria-hidden', isDeepFocusActive ? 'false' : 'true');
      }
    }
    if (typeof state.is_fallback === 'boolean') {
      isFallbackActive = state.is_fallback;
      if (state.fallback_reason) {
        fallbackMessage = state.fallback_reason;
      }
    }
    applySettingsOpenState(!!state.open, !!state.immediate);
    if (typeof state.voice_volume === 'number' && !isDraggingVoiceSlider) {
      applyLocalVoiceVolume(state.voice_volume);
    }
    if (typeof state.replay_active === 'boolean' && !state.replay_active && isReplayPlaying && !replayTransitionInFlight) {
      isReplayPlaying = false;
    }
    if (typeof state.mic_lock_enabled === 'boolean') {
      micLockEnabled = state.mic_lock_enabled;
    }
    if (typeof state.mic_lock_active === 'boolean') {
      micLockActive = state.mic_lock_active;
    }
    if (typeof state.mic_lock_app === 'string') {
      micLockApp = state.mic_lock_app;
    }
    renderMicLockUI();
    if (typeof state.media_lock_enabled === 'boolean') {
      mediaLockEnabled = state.media_lock_enabled;
    }
    if (typeof state.media_lock_active === 'boolean') {
      mediaLockActive = state.media_lock_active;
    }
    if (typeof state.media_lock_mode === 'string') {
      mediaLockMode = state.media_lock_mode;
    }
    if (typeof state.media_lock_app === 'string') {
      mediaLockApp = state.media_lock_app;
    }
    renderMediaLockUI();
    if (state.fastpath && typeof state.fastpath === 'object') {
      applyFastPathSnapshot(state.fastpath);
    }
    syncSettingsStatusIndicator(
      state.engine_status || currentSettingsStatusKey,
      state.status_label || '',
      state.profile_label || ''
    );
  }

  window.setMicInUseLockState = function(enabled, active, appName = '') {
    micLockEnabled = !!enabled;
    micLockActive = !!(micLockEnabled && active);
    micLockApp = micLockActive ? String(appName || '').trim() : '';
    renderMicLockUI();
    const isIdle = (
      currentSettingsStatusKey === 'WAITING' ||
      currentSettingsStatusKey === 'STANDBY' ||
      currentSettingsStatusKey === 'FALLBACK'
    );
    if (isIdle) {
      syncSettingsStatusIndicator(
        currentSettingsStatusKey,
        micLockActive ? formatMicLockStatusLabel(micLockApp) : ''
      );
    }
  };

  window.setMediaLockState = function(enabled, active, mode = 'none', appName = '') {
    mediaLockEnabled = !!enabled;
    mediaLockActive = !!(mediaLockEnabled && active);
    mediaLockMode = mediaLockActive ? String(mode || 'paused') : 'none';
    mediaLockApp = mediaLockActive ? String(appName || '').trim() : '';
    renderMediaLockUI();
  };

  window.setFastPathState = function(snapshot) {
    applyFastPathSnapshot(snapshot);
  };

  window.setVoiceVolumeState = function(vol) {
    applyLocalVoiceVolume(vol);
  };

  window.setSettingsPanelOpen = function(openState, immediate = false) {
    applySettingsOpenState(openState, immediate);
  };

  async function closeSettingsPanel(syncBackend = true) {
    if (!isSettingsOpen && !syncBackend) {
      return;
    }
    applySettingsOpenState(false);
    if (syncBackend && window.pywebview && window.pywebview.api && window.pywebview.api.set_settings_panel_open) {
      settingsToggleInFlight = true;
      try {
        const state = await window.pywebview.api.set_settings_panel_open(false);
        applySettingsStateSnapshot(state);
      } catch (_) {
      } finally {
        settingsToggleInFlight = false;
      }
    }
  }

  async function toggleSettingsPanel() {
    if (settingsToggleInFlight || isCollapsing) {
      return;
    }
    const container = getDockContainer();
    if (container && container.classList.contains('mini-mode')) {
      applySettingsOpenState(false);
      return;
    }
    if (!(window.pywebview && window.pywebview.api && window.pywebview.api.toggle_settings_panel)) {
      applySettingsOpenState(!isSettingsOpen);
      syncSettingsStatusIndicator(currentSettingsStatusKey, currentSettingsStatusLabel);
      return;
    }

    settingsToggleInFlight = true;
    const wasOpen = isSettingsOpen;
    try {
      if (wasOpen) {
        applySettingsOpenState(false);
        const state = window.pywebview.api.set_settings_panel_open
          ? await window.pywebview.api.set_settings_panel_open(false)
          : await window.pywebview.api.toggle_settings_panel();
        applySettingsStateSnapshot(state);
      } else {
        const state = await window.pywebview.api.toggle_settings_panel();
        applySettingsStateSnapshot(state);
      }
    } catch (_) {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.get_settings_panel_state) {
        try {
          const recovered = await window.pywebview.api.get_settings_panel_state();
          applySettingsStateSnapshot(recovered);
        } catch (__) {
          applySettingsOpenState(false);
        }
      } else {
        applySettingsOpenState(false);
      }
    } finally {
      settingsToggleInFlight = false;
    }
  }

  function isVizActivelySpeaking(viz) {
    return Boolean(viz && (viz.isAckPlaying || viz.isFinalPlaying || viz.duckingTimeout));
  }

  function applyThinkingUI(titleText, orbText) {
    applyVizState('THINKING');

    const title = getStatusTitle();
    if (title) {
      title.textContent = titleText;
      title.className = 'status-thinking';
      title.removeAttribute('title');
    }
    updateStatusOrbText(truncateOrbText(orbText), true);
    syncSettingsStatusIndicator(
      isDeepFocusActive ? 'REASONING_HIGH' : 'THINKING',
      isDeepFocusActive ? 'Razonamiento avanzado' : 'Procesando...'
    );
  }

  function applyVizState(state, options = {}) {
    desiredVizState = state;
    desiredVizOptions = options;
    const viz = getVisualizer();
    if (viz) {
      viz.setState(state, options);
    }
    refreshReplayButtonUI();
  }

  // Notificación cuando el módulo visualizador 3D esté listo
  window.onVisualizerReady = function(viz) {
    visualizerInstance = viz;
    console.log("[Akai app.js] Visualizador 3D conectado exitosamente.");
    if (typeof viz.setVoiceVolume === 'function') {
      viz.setVoiceVolume(currentVoiceVolume);
    }
    syncVoiceVolumeFromBackend();
    if (isDeepFocusActive && typeof viz.setDeepFocusMode === 'function') {
      viz.setDeepFocusMode(true);
    }
    if (desiredVizState && desiredVizState !== 'STANDBY') {
      viz.setState(desiredVizState, desiredVizOptions);
    }
    refreshReplayButtonUI();
  };

  window.setModelLabelsState = function(labels) {
    if (!labels || typeof labels !== 'object') return;
    window.__akaiModelLabels = Object.assign({}, window.__akaiModelLabels || {}, labels);
    const pill = document.getElementById('status-neon-pill');
    if (pill && labels.advanced_badge) {
      pill.textContent = String(labels.advanced_badge).toUpperCase();
    }
    const profileEl = getSettingsProfileLabel();
    if (profileEl) {
      const ml = window.__akaiModelLabels;
      const next = isDeepFocusActive ? ml.profile_high : ml.profile_low;
      if (next) profileEl.textContent = next;
    }
  };

  // Control del Modo de Razonamiento Extendido (Deep Focus) (Spec 014 / Spec 029)
  window.setDeepFocus = function(enabled) {
    isDeepFocusActive = !!enabled;
    const container = getDockContainer();
    if (container) {
      if (isDeepFocusActive) {
        container.classList.add('dock-deep-focus');
      } else {
        container.classList.remove('dock-deep-focus');
      }
    }
    const neonPill = document.getElementById('status-neon-pill');
    if (neonPill) {
      neonPill.setAttribute('aria-hidden', isDeepFocusActive ? 'false' : 'true');
    }
    const viz = getVisualizer();
    if (viz && typeof viz.setDeepFocusMode === 'function') {
      viz.setDeepFocusMode(isDeepFocusActive);
    }
    if (isDeepFocusActive) {
      if (currentSettingsStatusKey === 'WAITING' || currentSettingsStatusKey === 'THINKING' || currentSettingsStatusKey === 'REASONING_HIGH') {
        syncSettingsStatusIndicator('REASONING_HIGH', 'Razonamiento avanzado');
      } else {
        syncSettingsStatusIndicator(currentSettingsStatusKey, currentSettingsStatusLabel);
      }
    } else if (currentSettingsStatusKey === 'REASONING_HIGH') {
      syncSettingsStatusIndicator('WAITING', 'En espera');
    } else {
      syncSettingsStatusIndicator(currentSettingsStatusKey, currentSettingsStatusLabel);
    }
  };

  function getVisualizer() {
    return visualizerInstance || window.akaiVisualizer || null;
  }

  function getDockContainer() {
    return document.getElementById('dock-container');
  }

  function getStatusTitle() {
    return document.getElementById('status-title');
  }

  function getStatusOrbText() {
    return document.getElementById('status-orb-text');
  }

  function getPreviewModule() {
    return document.getElementById('preview-module');
  }

  function getPreviewContent() {
    return document.getElementById('preview-content');
  }

  // Truncamiento defensivo de 110 caracteres (3 líneas completas con -webkit-line-clamp: 3)
  function truncateOrbText(text) {
    if (!text) return '';
    const clean = String(text).trim();
    if (clean.length > 110) {
      return clean.substring(0, 107).trim() + '...';
    }
    return clean;
  }

  function updateStatusOrbText(text, animate = true) {
    const orbText = getStatusOrbText();
    if (!orbText) return;
    const nextText = text ? String(text) : '';
    const changed = (nextText !== lastStatusOrbText);
    orbText.textContent = nextText;
    lastStatusOrbText = nextText;
    if (animate && changed && nextText) {
      orbText.classList.remove('is-text-updating');
      void orbText.offsetWidth;
      orbText.classList.add('is-text-updating');
    } else if (!nextText) {
      orbText.classList.remove('is-text-updating');
    }
  }

  // Truncamiento defensivo para el título de estado (máximo 28 caracteres)
  function truncateTitleText(text, maxChars = 28) {
    if (!text) return '';
    const clean = String(text).trim();
    if (clean.length > maxChars) {
      return clean.substring(0, maxChars - 3).trim() + '...';
    }
    return clean;
  }

  function formatActionOrbText(raw, fallbackText = 'Procesando solicitud...') {
    let text = String(raw || '').trim();
    if (!text) return fallbackText;
    if (text.startsWith('[') && text.endsWith(']') && text.length > 2) {
      text = text.slice(1, -1).trim();
    }
    if (!text) return fallbackText;
    const hasLower = /[a-záéíóúüñ]/.test(text);
    const hasUpper = /[A-ZÁÉÍÓÚÜÑ]/.test(text);
    if (!hasLower && hasUpper) {
      const lower = text.toLowerCase();
      text = lower.charAt(0).toUpperCase() + lower.slice(1);
      text = text
        .replace(/\bpowershell\b/g, 'PowerShell')
        .replace(/\bcpu\b/g, 'CPU')
        .replace(/\bgpu\b/g, 'GPU')
        .replace(/\bram\b/g, 'RAM')
        .replace(/\burl\b/g, 'URL')
        .replace(/\bapi\b/g, 'API')
        .replace(/\bpdf\b/g, 'PDF')
        .replace(/\bwifi\b/g, 'Wi-Fi');
    }
    return text;
  }

  // -- API VISUAL GLOBAL LLAMADA DESDE PYTHON --

  // Estado: Fallback / Contingencia silenciosa de Wake Word
  window.setFallbackStatus = function(isFallback, message = '') {
    isFallbackActive = !!isFallback;
    fallbackMessage = message || '';

    const dockContainer = getDockContainer();
    const statusModule = document.getElementById('status-module');
    const title = getStatusTitle();

    if (isFallbackActive) {
      if (dockContainer) dockContainer.classList.add('fallback-active');
      if (statusModule) {
        statusModule.classList.add('fallback-active');
        statusModule.title = fallbackMessage || 'Modo Fallback [Alexa] - models/oye_akai.onnx ausente';
      }
      if (title && (title.textContent === 'AKAI' || !title.textContent || title.textContent === '[FALLBACK: ALEXA]')) {
        title.textContent = '[FALLBACK: ALEXA]';
        title.className = 'fallback-warning';
        title.title = fallbackMessage || 'Modo Fallback [Alexa] - models/oye_akai.onnx ausente';
      }
    } else {
      if (dockContainer) dockContainer.classList.remove('fallback-active');
      if (statusModule) {
        statusModule.classList.remove('fallback-active');
        statusModule.removeAttribute('title');
      }
      if (title && (title.textContent === '[FALLBACK: ALEXA]' || title.classList.contains('fallback-warning'))) {
        title.textContent = 'AKAI';
        title.className = '';
        title.removeAttribute('title');
      }
    }
    if (isFallbackActive && (currentSettingsStatusKey === 'WAITING' || currentSettingsStatusKey === 'STANDBY' || currentSettingsStatusKey === 'FALLBACK')) {
      syncSettingsStatusIndicator('FALLBACK', 'Modo contingencia [Alexa]');
    } else if (!isFallbackActive && currentSettingsStatusKey === 'FALLBACK') {
      syncSettingsStatusIndicator('WAITING', 'En espera');
    }
  };

  // Estado: Standby / Reposo
  window.setIdle = function() {
    pendingThinkingUpdate = null;
    applyVizState('WAITING');

    const title = getStatusTitle();
    if (title) {
      if (isFallbackActive) {
        title.textContent = '[FALLBACK: ALEXA]';
        title.className = 'fallback-warning';
        title.title = fallbackMessage || 'Modo Fallback [Alexa] - models/oye_akai.onnx ausente';
      } else {
        title.textContent = 'AKAI';
        title.className = '';
        title.removeAttribute('title');
      }
    }
    syncSettingsStatusIndicator('WAITING', 'En espera');
  };

  // Estado: Espera Pasiva (Esfera blanca platino 100% lisa)
  window.setWaiting = function() {
    pendingThinkingUpdate = null;
    applyVizState('WAITING');

    const title = getStatusTitle();
    if (title) {
      if (isFallbackActive) {
        title.textContent = '[FALLBACK: ALEXA]';
        title.className = 'fallback-warning';
        title.title = fallbackMessage || 'Modo Fallback [Alexa] - models/oye_akai.onnx ausente';
      } else {
        title.textContent = 'AKAI';
        title.className = '';
        title.removeAttribute('title');
      }
    }
    syncSettingsStatusIndicator('WAITING', 'En espera');
  };

  // Estado: Escuchando (Transición fluida a rojo activo; soporta lotes continuos Spec 026)
  window.setListening = function(segmentIndex = 1, isRetry = false) {
    pendingThinkingUpdate = null;
    applyVizState('LISTENING');

    const segNum = Number.isFinite(Number(segmentIndex)) ? Math.max(1, Math.floor(Number(segmentIndex))) : 1;
    const retryMode = Boolean(isRetry);

    const title = getStatusTitle();
    if (title) {
      title.textContent = 'ESCUCHANDO';
      title.className = 'status-listening';
      title.removeAttribute('title');
    }

    const orbMsg = (segNum >= 2)
      ? (retryMode ? `Reintentando parte ${segNum}...` : `Escuchando parte ${segNum}...`)
      : 'Te escucho...';
    updateStatusOrbText(orbMsg, true);

    const panelLabel = (segNum >= 2)
      ? (retryMode ? `Reintentando parte ${segNum}...` : `Escuchando parte ${segNum}...`)
      : 'Escuchando...';
    syncSettingsStatusIndicator('LISTENING', panelLabel);
  };

  // Estado: Streaming reactivo en vivo (Tools, PowerShell, Everything)
  window.setStreamingStatus = function(label) {
    const formatted = formatActionOrbText(label, 'Analizando solicitud...');
    if (isVizActivelySpeaking(getVisualizer())) {
      pendingThinkingUpdate = { titleText: 'PROCESANDO', orbText: formatted };
      return;
    }
    pendingThinkingUpdate = null;
    applyThinkingUI('PROCESANDO', formatted);
  };

  // Estado: Procesando general
  window.setProcessing = function(text = 'Procesando solicitud...') {
    const formatted = formatActionOrbText(text, 'Procesando solicitud...');
    if (isVizActivelySpeaking(getVisualizer())) {
      pendingThinkingUpdate = { titleText: 'PROCESANDO', orbText: formatted };
      return;
    }
    pendingThinkingUpdate = null;
    applyThinkingUI('PROCESANDO', formatted);
  };

  function updatePreviewScrollMask() {
    const previewContent = getPreviewContent();
    if (!previewContent) {
      return;
    }
    const scrollTop = previewContent.scrollTop;
    const scrollHeight = previewContent.scrollHeight;
    const clientHeight = previewContent.clientHeight;

    if (scrollHeight <= clientHeight + 4) {
      previewContent.classList.remove('mask-bottom');
      previewContent.classList.add('mask-none');
      return;
    }

    const isAtBottom = (scrollTop + clientHeight) >= (scrollHeight - 6);
    if (isAtBottom) {
      previewContent.classList.remove('mask-bottom');
      previewContent.classList.add('mask-none');
    } else {
      previewContent.classList.remove('mask-none');
      previewContent.classList.add('mask-bottom');
    }
  }

  // Estado: Previsualizador Izquierdo (Muestra contenido enriquecido con tarjetas escalonadas)
  window.setSplitView = function(htmlContent, immediate = false) {
    const container = getDockContainer();
    const previewContent = getPreviewContent();

    if (!htmlContent || !htmlContent.trim()) {
      window.clearSplitView(immediate);
      return;
    }

    if (previewCloseTimer) {
      clearTimeout(previewCloseTimer);
      previewCloseTimer = null;
    }

    if (previewContent) {
      previewContent.innerHTML = htmlContent;
      const cards = previewContent.querySelectorAll('.cards-container .card');
      cards.forEach(function(card, idx) {
        card.style.setProperty('--card-i', String(Math.min(idx, 7)));
      });
      if (window.AkaiMarkdownEnhancer && typeof window.AkaiMarkdownEnhancer.enhance === 'function') {
        window.AkaiMarkdownEnhancer.enhance(previewContent);
      }
      previewContent.scrollTop = 0;
    }
    if (container) {
      container.classList.remove('preview-closing');
      container.classList.add('has-preview');
      if (container.classList.contains('mini-mode')) {
        container.classList.add('has-pending-cards');
      }
    }
    requestAnimationFrame(updatePreviewScrollMask);
    setTimeout(updatePreviewScrollMask, 80);
  };

  // Limpiar y ocultar Previsualizador Izquierdo con salida GPU suave
  window.clearSplitView = function(immediate = false) {
    const container = getDockContainer();
    const previewContent = getPreviewContent();

    if (previewCloseTimer) {
      clearTimeout(previewCloseTimer);
      previewCloseTimer = null;
    }

    if (container) {
      container.classList.remove('has-pending-cards');
      const wasOpen = container.classList.contains('has-preview');
      container.classList.remove('has-preview');
      if (!immediate && wasOpen && !container.classList.contains('mini-mode')) {
        container.classList.add('preview-closing');
        previewCloseTimer = setTimeout(function() {
          previewCloseTimer = null;
          container.classList.remove('preview-closing');
          if (previewContent) {
            previewContent.innerHTML = '';
          }
          if (window.pywebview && window.pywebview.api && window.pywebview.api.sync_dock_hit_region) {
            try {
              window.pywebview.api.sync_dock_hit_region();
            } catch (_) {}
          }
        }, 300);
        return;
      }
      container.classList.remove('preview-closing');
    }
    if (previewContent) {
      previewContent.innerHTML = '';
    }
  };

  // Estado: Timeout de micrófono
  window.setTimeoutFeedback = function() {
    pendingThinkingUpdate = null;
    applyVizState('WAITING');

    const title = getStatusTitle();
    if (title) {
      if (isFallbackActive) {
        title.textContent = '[FALLBACK: ALEXA]';
        title.className = 'fallback-warning';
        title.title = fallbackMessage || 'Modo Fallback [Alexa] - models/oye_akai.onnx ausente';
      } else {
        title.textContent = 'AKAI';
        title.className = '';
        title.removeAttribute('title');
      }
    }

    updateStatusOrbText('Esperando llamado...', true);
    syncSettingsStatusIndicator('WAITING', 'En espera');
  };

  // Estado: Recuperación silenciosa (#D60B0B feedback)
  window.setRecoveryStatus = function(label = '[Restableciendo núcleo...]') {
    const title = getStatusTitle();
    if (title) {
      title.textContent = 'NÚCLEO';
      title.className = 'status-thinking';
      title.removeAttribute('title');
    }
    const formatted = formatActionOrbText(label, 'Restableciendo núcleo...');
    updateStatusOrbText(truncateOrbText(formatted), true);
    syncSettingsStatusIndicator('THINKING', 'Restableciendo núcleo...');
  };

  // Reproducir Voz Sintetizada de Akai y alimentar el visualizador (Dual-Track: ack o final)
  window.playAkaiVoice = function(b64Audio, textoOrbe = '', moduloIzquierdo = null, esperaRespuesta = false, audioType = 'final') {
    const isAck = (audioType === 'ack');
    pendingThinkingUpdate = null;
    const isSubstantiveAudio = (
      typeof b64Audio === 'string' &&
      b64Audio.length > 0 &&
      (audioType === 'final' || audioType === 'startup' || audioType === 'onboarding')
    );

    if (isReplayPlaying) {
      isReplayPlaying = false;
      replaySessionToken += 1;
      const currentViz = getVisualizer();
      if (currentViz && typeof currentViz.stopReplayAudio === 'function') {
        currentViz.stopReplayAudio(false);
      }
    } else {
      replaySessionToken += 1;
    }

    if (isSubstantiveAudio) {
      lastSpokenAudioB64 = b64Audio;
    }

    const title = getStatusTitle();
    if (title) {
      if (isFallbackActive) {
        title.textContent = '[FALLBACK: ALEXA]';
        title.className = 'fallback-warning';
        title.title = fallbackMessage || 'Modo Fallback [Alexa] - models/oye_akai.onnx ausente';
      } else {
        title.textContent = 'AKAI';
        title.className = '';
        title.removeAttribute('title');
      }
    }

    if (textoOrbe) {
      updateStatusOrbText(truncateOrbText(textoOrbe), true);
    }

    // El previsualizador izquierdo SOLO se renderiza en la respuesta final de Gemini (RF-5, RF-8)
    if (!isAck && moduloIzquierdo) {
      window.setSplitView(moduloIzquierdo);
    }

    const viz = getVisualizer();
    if (viz && b64Audio) {
      desiredVizState = 'SPEAKING';
      desiredVizOptions = { espera_respuesta: isAck ? false : Boolean(esperaRespuesta) };
      syncSettingsStatusIndicator('SPEAKING', 'Hablando...');
      viz.playBase64Audio(b64Audio, function() {
        if (isAck) {
          // Si la voz final ya está reproduciéndose o en transición de ducking, evitar parpadeo a THINKING
          if (viz.isFinalPlaying || viz.duckingTimeout) {
            return;
          }
          // Al concluir el acuse (o aviso de encadenamiento), aplicar el estado THINKING diferido o estándar
          const deferredThinking = pendingThinkingUpdate;
          pendingThinkingUpdate = null;
          if (deferredThinking) {
            applyThinkingUI(deferredThinking.titleText, deferredThinking.orbText);
          } else {
            applyThinkingUI(
              'PENSANDO',
              isDeepFocusActive ? 'Analizando en profundidad...' : 'Procesando tu solicitud...'
            );
          }
          if (window.pywebview && window.pywebview.api && window.pywebview.api.on_tts_finished) {
            window.pywebview.api.on_tts_finished('ack');
          }
        } else {
          desiredVizState = esperaRespuesta ? 'LISTENING' : 'WAITING';
          applyVizState(desiredVizState);
          const t = getStatusTitle();
          if (t) {
            if (esperaRespuesta) {
              t.textContent = 'ESCUCHANDO';
              t.className = 'status-listening';
              t.removeAttribute('title');
            } else if (isFallbackActive) {
              t.textContent = '[FALLBACK: ALEXA]';
              t.className = 'fallback-warning';
              t.title = fallbackMessage || 'Modo Fallback [Alexa] - models/oye_akai.onnx ausente';
            } else {
              t.textContent = 'AKAI';
              t.className = '';
              t.removeAttribute('title');
            }
          }
          if (esperaRespuesta) {
            updateStatusOrbText('Te escucho...', true);
          }
          syncSettingsStatusIndicator(
            esperaRespuesta ? 'LISTENING' : 'WAITING',
            esperaRespuesta ? 'Escuchando...' : 'En espera'
          );
          if (window.pywebview && window.pywebview.api && window.pywebview.api.on_tts_finished) {
            window.pywebview.api.on_tts_finished(audioType);
          }
        }
      }, isAck ? false : esperaRespuesta, audioType);
    } else {
      // Si no hay audio o falló la carga
      if (isAck) {
        const deferredThinking = pendingThinkingUpdate;
        pendingThinkingUpdate = null;
        if (deferredThinking) {
          applyThinkingUI(deferredThinking.titleText, deferredThinking.orbText);
        } else {
          applyThinkingUI(
            'PENSANDO',
            isDeepFocusActive ? 'Analizando en profundidad...' : 'Procesando tu solicitud...'
          );
        }
        if (window.pywebview && window.pywebview.api && window.pywebview.api.on_tts_finished) {
          window.pywebview.api.on_tts_finished('ack');
        }
      } else {
        applyVizState(esperaRespuesta ? 'LISTENING' : 'WAITING');
        syncSettingsStatusIndicator(
          esperaRespuesta ? 'LISTENING' : 'WAITING',
          esperaRespuesta ? 'Escuchando...' : 'En espera'
        );
        if (window.pywebview && window.pywebview.api && window.pywebview.api.on_tts_finished) {
          window.pywebview.api.on_tts_finished(audioType);
        }
      }
    }
    refreshReplayButtonUI();
  };

  // Detener audio (Barge-In) blindado en ambos canales
  window.stopAkaiVoice = function() {
    pendingThinkingUpdate = null;
    const wasReplay = isReplayPlaying;
    isReplayPlaying = false;
    replaySessionToken += 1;

    const viz = getVisualizer();
    if (viz) {
      viz.stopVoice();
    }
    ['akai-ack-audio', 'akai-final-audio', 'akai-voice-audio'].forEach(id => {
      const audio = document.getElementById(id);
      if (audio && !audio.paused) {
        try {
          audio.pause();
          audio.currentTime = 0;
        } catch (_) {}
      }
    });
    if (wasReplay) {
      if (desiredVizState === 'SPEAKING') {
        desiredVizState = 'WAITING';
      }
      if (currentSettingsStatusKey === 'SPEAKING') {
        syncSettingsStatusIndicator('WAITING', 'En espera');
      }
    }
    refreshReplayButtonUI();
  };

  // Animación de Emergencia desde la barra de tareas
  window.emergeFromTaskbar = function() {
    isCollapsing = false;
    bumpFlowEpoch();
    clearAllLifecycleTimers();
    const container = getDockContainer();
    if (container) {
      clearTransitionClasses(container);
      container.classList.remove('settings-closing', 'preview-closing');
      void container.offsetWidth; // Forzar reflow para reproducir siempre la animación
      container.classList.add('dock-emerging');
    }
    if (desiredVizState === 'STANDBY') {
      applyVizState('WAITING');
      syncSettingsStatusIndicator('WAITING', 'En espera');
    } else {
      applyVizState(desiredVizState, desiredVizOptions);
    }
  };

  // Animación de Colapso hacia la barra de tareas
  window.collapseToTaskbar = function() {
    if (isCollapsing) return;
    isCollapsing = true;
    const myEpoch = bumpFlowEpoch();
    clearAllLifecycleTimers();

    applySettingsOpenState(false, true);
    window.stopAkaiVoice();

    const container = getDockContainer();
    if (container) {
      clearTransitionClasses(container);
      void container.offsetWidth; // Forzar reflow para reproducir siempre la animación
      container.classList.add('dock-collapsing');
    }

    collapseStandbyTimer = setTimeout(() => {
      collapseStandbyTimer = null;
      if (activeBackendEpoch !== myEpoch) {
        isCollapsing = false;
        return;
      }
      applyVizState('STANDBY'); // Detiene el loop de animación (0 FPS)
      if (window.pywebview && window.pywebview.api && window.pywebview.api.standby_completed) {
        window.pywebview.api.standby_completed();
      }
      isCollapsing = false;
    }, 320);
  };

  // Coreografía en 2 Tiempos: Dock <-> Mini-Widget (Spec 029)
  window.startMinimizeTransition = function(epoch = 0) {
    const myEpoch = bumpFlowEpoch(epoch);
    clearAllLifecycleTimers();
    isCollapsing = false;
    applySettingsOpenState(false, true);
    const container = getDockContainer();
    if (container) {
      clearTransitionClasses(container);
      container.classList.remove('settings-closing', 'preview-closing');
      void container.offsetWidth;
      container.classList.add('dock-minimizing');
    }
    minimizeAnimTimer = setTimeout(() => {
      minimizeAnimTimer = null;
      if (activeBackendEpoch !== myEpoch) return;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.commit_minimize_geometry) {
        window.pywebview.api.commit_minimize_geometry(myEpoch);
      }
    }, 220);
  };

  window.enterMiniMode = function(forSpring = false) {
    applySettingsOpenState(false, true);
    const container = getDockContainer();
    if (container) {
      clearTransitionClasses(container);
      container.classList.remove('settings-closing', 'preview-closing');
      if (forSpring) {
        container.classList.add('mini-pre-spring');
      }
      container.classList.add('mini-mode');
    }
    document.body.classList.add('mini-mode-active');
    const viz = getVisualizer();
    if (viz && typeof viz.setMiniMode === 'function') {
      viz.setMiniMode(true);
    }
  };

  window.finishMiniSpringIn = function(epoch = 0) {
    if (epoch && epoch !== activeBackendEpoch) return;
    if (minimizeAnimTimer) {
      clearTimeout(minimizeAnimTimer);
      minimizeAnimTimer = null;
    }
    const myEpoch = activeBackendEpoch;
    const container = getDockContainer();
    if (!container) return;
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        if (myEpoch && myEpoch !== activeBackendEpoch) return;
        container.classList.remove('mini-pre-spring', 'dock-minimizing', 'mini-exiting');
        void container.offsetWidth;
        container.classList.add('mini-spring-in');
      });
    });
    // Watchdog anti-bloqueo (CL-2)
    setTimeout(() => {
      if (container.classList.contains('mini-pre-spring')) {
        container.classList.remove('mini-pre-spring');
        container.classList.add('mini-spring-in');
      }
    }, 650);
  };

  window.startRestoreTransition = function(epoch = 0) {
    const myEpoch = bumpFlowEpoch(epoch);
    clearAllLifecycleTimers();
    isCollapsing = false;
    const container = getDockContainer();
    if (container) {
      clearTransitionClasses(container);
      void container.offsetWidth;
      container.classList.add('mini-exiting');
    }
    restoreAnimTimer = setTimeout(() => {
      restoreAnimTimer = null;
      if (activeBackendEpoch !== myEpoch) return;
      if (window.pywebview && window.pywebview.api && window.pywebview.api.commit_restore_geometry) {
        window.pywebview.api.commit_restore_geometry(myEpoch);
      }
    }, 200);
  };

  window.exitMiniMode = function(forSpring = false) {
    const container = getDockContainer();
    if (container) {
      clearTransitionClasses(container);
      container.classList.remove('mini-mode');
      container.classList.remove('has-pending-cards');
      if (forSpring) {
        container.classList.add('dock-pre-spring');
      }
    }
    document.body.classList.remove('mini-mode-active');
    const viz = getVisualizer();
    if (viz && typeof viz.setMiniMode === 'function') {
      viz.setMiniMode(false);
    }
  };

  window.finishDockSpringIn = function(epoch = 0) {
    if (epoch && epoch !== activeBackendEpoch) return;
    if (restoreAnimTimer) {
      clearTimeout(restoreAnimTimer);
      restoreAnimTimer = null;
    }
    const myEpoch = activeBackendEpoch;
    const container = getDockContainer();
    if (!container) return;
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        if (myEpoch && myEpoch !== activeBackendEpoch) return;
        container.classList.remove('dock-pre-spring', 'mini-exiting', 'dock-minimizing');
        void container.offsetWidth;
        container.classList.add('dock-spring-in');
      });
    });
    // Watchdog anti-bloqueo (CL-2)
    setTimeout(() => {
      if (container.classList.contains('dock-pre-spring')) {
        container.classList.remove('dock-pre-spring');
        container.classList.add('dock-spring-in');
      }
    }, 650);
  };

  // Event Listeners
  window.addEventListener('pywebviewready', syncVoiceVolumeFromBackend);

  document.addEventListener('DOMContentLoaded', function() {
    syncSettingsStatusIndicator(currentSettingsStatusKey, currentSettingsStatusLabel);
    renderVoiceVolumeUI(currentVoiceVolume);
    syncVoiceVolumeFromBackend();
    refreshReplayButtonUI();
    renderMicLockUI();
    renderMediaLockUI();
    setSettingsPage(0);

    const btnSettingsDock = getSettingsButton();
    if (btnSettingsDock) {
      btnSettingsDock.addEventListener('click', function(e) {
        e.stopPropagation();
        toggleSettingsPanel();
      });
    }

    const btnOpenLogs = document.getElementById('btn-open-logs');
    if (btnOpenLogs) {
      btnOpenLogs.addEventListener('click', function(e) {
        e.stopPropagation();
        if (window.pywebview && window.pywebview.api && window.pywebview.api.open_logs_folder) {
          window.pywebview.api.open_logs_folder();
        }
      });
    }

    const btnOpenConfig = document.getElementById('btn-open-config');
    if (btnOpenConfig) {
      btnOpenConfig.addEventListener('click', function(e) {
        e.stopPropagation();
        if (window.pywebview && window.pywebview.api && window.pywebview.api.open_config_folder) {
          window.pywebview.api.open_config_folder();
        }
      });
    }

    const btnOpenLiveConsole = document.getElementById('btn-open-live-console');
    if (btnOpenLiveConsole) {
      btnOpenLiveConsole.addEventListener('click', function(e) {
        e.stopPropagation();
        applySettingsOpenState(false, true);
        if (window.pywebview && window.pywebview.api && window.pywebview.api.open_live_console) {
          window.pywebview.api.open_live_console();
        }
      });
    }

    const btnOpenRoutinesConsole = document.getElementById('fastpath-routines-summary');
    if (btnOpenRoutinesConsole) {
      btnOpenRoutinesConsole.addEventListener('click', function(e) {
        e.stopPropagation();
        applySettingsOpenState(false, true);
        if (window.pywebview && window.pywebview.api) {
          if (typeof window.pywebview.api.open_routines_console === 'function') {
            window.pywebview.api.open_routines_console();
          } else if (typeof window.pywebview.api.open_live_console === 'function') {
            window.pywebview.api.open_live_console();
          }
        }
      });
    }

    const btnVoiceMute = document.getElementById('btn-voice-mute');
    if (btnVoiceMute) {
      btnVoiceMute.addEventListener('click', function(e) {
        e.stopPropagation();
        hasUserAdjustedVolume = true;
        isDraggingVoiceSlider = false;
        if (wheelCommitTimer) {
          clearTimeout(wheelCommitTimer);
          wheelCommitTimer = null;
        }
        if (currentVoiceVolume > 0) {
          lastAudibleVoiceVolume = currentVoiceVolume;
          hasAudibleVoiceHistory = true;
          commitVoiceVolume(0.0, false);
        } else {
          const restoreVol = (hasAudibleVoiceHistory && lastAudibleVoiceVolume > 0)
            ? lastAudibleVoiceVolume
            : 0.20;
          commitVoiceVolume(restoreVol, false);
        }
      });
    }

    const voiceSlider = document.getElementById('voice-volume-slider');
    if (voiceSlider) {
      voiceSlider.addEventListener('pointerdown', function() {
        isDraggingVoiceSlider = true;
      });
      voiceSlider.addEventListener('mousedown', function() {
        isDraggingVoiceSlider = true;
      });
      voiceSlider.addEventListener('click', function(e) {
        e.stopPropagation();
      });
      voiceSlider.addEventListener('input', function() {
        hasUserAdjustedVolume = true;
        const vol = Number(voiceSlider.value) / 100;
        applyLocalVoiceVolume(vol);
      });
      voiceSlider.addEventListener('change', function() {
        isDraggingVoiceSlider = false;
        hasUserAdjustedVolume = true;
        if (wheelCommitTimer) {
          clearTimeout(wheelCommitTimer);
          wheelCommitTimer = null;
        }
        const vol = Number(voiceSlider.value) / 100;
        commitVoiceVolume(vol, true);
      });
      voiceSlider.addEventListener('wheel', function(e) {
        e.preventDefault();
        e.stopPropagation();
        hasUserAdjustedVolume = true;
        const deltaStep = e.deltaY < 0 ? 5 : -5;
        const currentPct = Math.round(currentVoiceVolume * 100);
        const nextPct = Math.max(0, Math.min(100, currentPct + deltaStep));
        const nextVol = nextPct / 100;
        applyLocalVoiceVolume(nextVol);
        if (wheelCommitTimer) {
          clearTimeout(wheelCommitTimer);
        }
        wheelCommitTimer = setTimeout(function() {
          wheelCommitTimer = null;
          commitVoiceVolume(nextVol, true);
        }, 180);
      }, { passive: false });
    }

    const btnVoiceReplay = document.getElementById('btn-voice-replay');
    if (btnVoiceReplay) {
      btnVoiceReplay.addEventListener('click', function(e) {
        e.stopPropagation();
        const now = Date.now();
        if (now - lastReplayClickAt < 100 || replayTransitionInFlight) {
          return;
        }
        lastReplayClickAt = now;
        if (isReplayPlaying) {
          stopReplayPlayback({ restoreVisual: true, notifyBackend: true });
        } else {
          startReplayPlayback();
        }
      });
    }

    const btnMicLockToggle = document.getElementById('btn-mic-lock-toggle');
    if (btnMicLockToggle) {
      btnMicLockToggle.addEventListener('click', async function(e) {
        e.stopPropagation();
        const now = Date.now();
        if (now - lastMicLockClickAt < 100 || micLockToggleInFlight) {
          return;
        }
        lastMicLockClickAt = now;
        const nextEnabled = !micLockEnabled;
        micLockEnabled = nextEnabled;
        if (!nextEnabled) {
          micLockActive = false;
          micLockApp = '';
        }
        renderMicLockUI();
        if (
          currentSettingsStatusKey === 'WAITING' ||
          currentSettingsStatusKey === 'STANDBY' ||
          currentSettingsStatusKey === 'FALLBACK'
        ) {
          syncSettingsStatusIndicator(currentSettingsStatusKey, '');
        }
        if (!(window.pywebview && window.pywebview.api && window.pywebview.api.set_mic_in_use_lock_enabled)) {
          return;
        }
        micLockToggleInFlight = true;
        try {
          const state = await window.pywebview.api.set_mic_in_use_lock_enabled(nextEnabled);
          applySettingsStateSnapshot(state);
        } catch (_) {
          if (window.pywebview && window.pywebview.api && window.pywebview.api.get_settings_panel_state) {
            try {
              const recovered = await window.pywebview.api.get_settings_panel_state();
              applySettingsStateSnapshot(recovered);
            } catch (_) {}
          }
        } finally {
          micLockToggleInFlight = false;
        }
      });
    }

    const btnMediaLockToggle = document.getElementById('btn-media-lock-toggle');
    if (btnMediaLockToggle) {
      btnMediaLockToggle.addEventListener('click', async function(e) {
        e.stopPropagation();
        const now = Date.now();
        if (now - lastMediaLockClickAt < 180 || mediaLockToggleInFlight) {
          return;
        }
        lastMediaLockClickAt = now;
        const nextEnabled = !mediaLockEnabled;
        mediaLockEnabled = nextEnabled;
        if (!nextEnabled) {
          mediaLockActive = false;
          mediaLockMode = 'none';
          mediaLockApp = '';
        }
        renderMediaLockUI();
        if (!(window.pywebview && window.pywebview.api && window.pywebview.api.set_media_auto_pause_enabled)) {
          return;
        }
        mediaLockToggleInFlight = true;
        try {
          const state = await window.pywebview.api.set_media_auto_pause_enabled(nextEnabled);
          applySettingsStateSnapshot(state);
        } catch (_) {
          if (window.pywebview && window.pywebview.api && window.pywebview.api.get_settings_panel_state) {
            try {
              const recovered = await window.pywebview.api.get_settings_panel_state();
              applySettingsStateSnapshot(recovered);
            } catch (__) {}
          }
        } finally {
          mediaLockToggleInFlight = false;
        }
      });
    }

    const fastPathSwitches = document.querySelectorAll('.fastpath-module-switch');
    fastPathSwitches.forEach(function(btn) {
      btn.addEventListener('click', async function(e) {
        e.stopPropagation();
        const modName = btn.dataset.module;
        if (!modName) {
          return;
        }
        const now = Date.now();
        if (now - lastFastPathClickAt < 100 || fastPathToggleInFlight) {
          return;
        }
        lastFastPathClickAt = now;
        const nextEnabled = !(fastPathEnabledModules[modName] !== false);
        fastPathEnabledModules[modName] = nextEnabled;
        renderFastPathUI();
        if (!(window.pywebview && window.pywebview.api && window.pywebview.api.toggle_fastpath_module)) {
          return;
        }
        fastPathToggleInFlight = true;
        try {
          const state = await window.pywebview.api.toggle_fastpath_module(modName, nextEnabled);
          if (state && state.fastpath) {
            applySettingsStateSnapshot(state);
          } else if (state && state.ok === false && window.pywebview.api.get_settings_panel_state) {
            const recovered = await window.pywebview.api.get_settings_panel_state();
            applySettingsStateSnapshot(recovered);
          }
        } catch (_) {
          if (window.pywebview && window.pywebview.api && window.pywebview.api.get_settings_panel_state) {
            try {
              const recovered = await window.pywebview.api.get_settings_panel_state();
              applySettingsStateSnapshot(recovered);
            } catch (__) {}
          }
        } finally {
          fastPathToggleInFlight = false;
        }
      });
    });

    const btnPrevSettingsPage = document.getElementById('btn-settings-prev-page');
    if (btnPrevSettingsPage) {
      btnPrevSettingsPage.addEventListener('click', function(e) {
        e.stopPropagation();
        if (currentSettingsPage <= 0) {
          return;
        }
        setSettingsPage(currentSettingsPage - 1);
      });
    }

    const btnNextSettingsPage = document.getElementById('btn-settings-next-page');
    if (btnNextSettingsPage) {
      btnNextSettingsPage.addEventListener('click', function(e) {
        e.stopPropagation();
        setSettingsPage(currentSettingsPage + 1);
      });
    }

    const settingsPaginationDots = document.getElementById('settings-pagination-dots');
    if (settingsPaginationDots) {
      settingsPaginationDots.addEventListener('click', function(e) {
        const dot = e.target.closest('.settings-page-dot');
        if (!dot) {
          return;
        }
        e.stopPropagation();
        const targetPage = Number(dot.dataset.page);
        if (Number.isFinite(targetPage)) {
          setSettingsPage(targetPage);
        }
      });
    }

    const settingsFutureSlots = document.getElementById('settings-future-slots');
    if (settingsFutureSlots) {
      settingsFutureSlots.addEventListener('wheel', function(e) {
        if (e.target && e.target.id === 'voice-volume-slider') {
          return;
        }
        if (e.deltaY === 0) {
          return;
        }
        e.preventDefault();
        e.stopPropagation();
        const now = Date.now();
        if (now - lastSettingsWheelAt < 140) {
          return;
        }
        lastSettingsWheelAt = now;
        if (e.deltaY < 0) {
          setSettingsPage(currentSettingsPage + 1);
        } else {
          setSettingsPage(currentSettingsPage - 1);
        }
      }, { passive: false });
    }

    const btnExpand = document.getElementById('btn-expand-dock');
    if (btnExpand) {
      btnExpand.addEventListener('click', function() {
        if (window.pywebview && window.pywebview.api && window.pywebview.api.expand_to_large) {
          window.pywebview.api.expand_to_large();
        }
      });
    }

    const btnMinimizeDock = document.getElementById('btn-minimize-dock');
    if (btnMinimizeDock) {
      btnMinimizeDock.addEventListener('click', function(e) {
        e.stopPropagation();
        if (window.pywebview && window.pywebview.api && window.pywebview.api.minimize_to_mini) {
          window.pywebview.api.minimize_to_mini();
        }
      });
    }

    const btnCloseDock = document.getElementById('btn-close-dock');
    if (btnCloseDock) {
      btnCloseDock.addEventListener('click', function(e) {
        e.stopPropagation();
        if (window.pywebview && window.pywebview.api && window.pywebview.api.request_standby) {
          window.pywebview.api.request_standby();
        } else {
          window.collapseToTaskbar();
        }
      });
    }

    const miniDragHandle = document.getElementById('mini-drag-handle');
    let wasDraggingMini = false;
    let dragEndTime = 0;

    if (miniDragHandle) {
      miniDragHandle.addEventListener('mousedown', function(e) {
        e.stopPropagation();
        e.preventDefault();
        wasDraggingMini = true;
        if (window.pywebview && window.pywebview.api && window.pywebview.api.start_drag_mini) {
          window.pywebview.api.start_drag_mini();
        }
      });
    }

    window.addEventListener('mouseup', function(e) {
      if (wasDraggingMini) {
        wasDraggingMini = false;
        dragEndTime = Date.now();
      }
    });

    const previewContent = getPreviewContent();
    if (previewContent) {
      previewContent.addEventListener('scroll', updatePreviewScrollMask, { passive: true });
      previewContent.addEventListener('click', function(e) {
        const link = e.target.closest('a');
        if (link) {
          e.preventDefault();
          const href = link.getAttribute('href');
          if (href && window.pywebview && window.pywebview.api && window.pywebview.api.open_file_or_url) {
            window.pywebview.api.open_file_or_url(href);
          }
        }
      });
      updatePreviewScrollMask();
    }

    const visualizerModule = document.getElementById('visualizer-module');
    if (visualizerModule) {
      visualizerModule.addEventListener('click', function(e) {
        const container = getDockContainer();
        if (container && container.classList.contains('mini-mode')) {
          if (miniDragHandle && (e.target === miniDragHandle || miniDragHandle.contains(e.target))) {
            return;
          }
          // Bloquear restauración accidental si se estaba arrastrando o se acaba de soltar el botón hace menos de 400ms
          if (wasDraggingMini || (Date.now() - dragEndTime < 400)) {
            return;
          }
          if (window.pywebview && window.pywebview.api && window.pywebview.api.restore_from_mini) {
            window.pywebview.api.restore_from_mini();
          }
        }
      });
    }
  });

  // Atajo de teclado físico: Escape cierra el panel modular si está abierto; si no, cierre de emergencia
  window.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
      if (isSettingsOpen) {
        e.preventDefault();
        e.stopPropagation();
        closeSettingsPanel(true);
        return;
      }
      if (window.pywebview && window.pywebview.api && window.pywebview.api.close_all) {
        window.pywebview.api.close_all();
      }
    }
  });

})();
