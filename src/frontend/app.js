// ==========================================================================
// AKAI OS ASSISTANT — CONTROLADOR DEL DOCK COMPACTO (app.js)
// Puente resiliente entre UI y backend Python (PyWebView API)
// ==========================================================================

(function() {
  let visualizerInstance = null;
  let isCollapsing = false;
  let desiredVizState = 'STANDBY';
  let desiredVizOptions = {};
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

    if (isFallbackActive && (effectiveKey === 'WAITING' || effectiveKey === 'STANDBY' || effectiveKey === 'FALLBACK')) {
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
      if (effectiveKey === 'FALLBACK') {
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
      profileEl.textContent = profileLabelOverride || (isDeepFocusActive ? 'Avanzado · Neon' : 'Base · Hydrogen');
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

  function applySettingsOpenState(openState) {
    isSettingsOpen = !!openState;
    const container = getDockContainer();
    const btn = getSettingsButton();
    if (container) {
      if (isSettingsOpen && !container.classList.contains('mini-mode')) {
        container.classList.add('settings-open');
      } else {
        container.classList.remove('settings-open');
        isSettingsOpen = false;
        const settingsModule = document.getElementById('settings-module');
        if (settingsModule && document.activeElement && settingsModule.contains(document.activeElement)) {
          try {
            document.activeElement.blur();
          } catch (_) {}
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
    if (typeof state.reasoning_mode === 'string') {
      isDeepFocusActive = (state.reasoning_mode === 'HIGH');
      const container = getDockContainer();
      if (container) {
        container.classList.toggle('dock-deep-focus', isDeepFocusActive);
      }
    }
    if (typeof state.is_fallback === 'boolean') {
      isFallbackActive = state.is_fallback;
      if (state.fallback_reason) {
        fallbackMessage = state.fallback_reason;
      }
    }
    applySettingsOpenState(!!state.open);
    if (typeof state.voice_volume === 'number' && !isDraggingVoiceSlider) {
      applyLocalVoiceVolume(state.voice_volume);
    }
    if (typeof state.replay_active === 'boolean' && !state.replay_active && isReplayPlaying && !replayTransitionInFlight) {
      isReplayPlaying = false;
    }
    syncSettingsStatusIndicator(
      state.engine_status || currentSettingsStatusKey,
      state.status_label || '',
      state.profile_label || ''
    );
  }

  window.setVoiceVolumeState = function(vol) {
    applyLocalVoiceVolume(vol);
  };

  window.setSettingsPanelOpen = function(openState) {
    applySettingsOpenState(openState);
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

  // Control del Modo de Razonamiento Extendido (Deep Focus) (Spec 014)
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

  // Truncamiento defensivo de 60 caracteres (con elipsis a los 57)
  function truncateOrbText(text) {
    if (!text) return '';
    const clean = String(text).trim();
    if (clean.length > 60) {
      return clean.substring(0, 57).trim() + '...';
    }
    return clean;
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
    applyVizState('LISTENING');

    const segNum = Number.isFinite(Number(segmentIndex)) ? Math.max(1, Math.floor(Number(segmentIndex))) : 1;
    const retryMode = Boolean(isRetry);

    const title = getStatusTitle();
    if (title) {
      if (segNum >= 2) {
        title.textContent = truncateTitleText(
          retryMode ? `ESCUCHANDO (REINTENTO ${segNum})...` : `ESCUCHANDO (PARTE ${segNum})...`
        );
      } else {
        title.textContent = 'ESCUCHANDO...';
      }
      title.className = 'status-listening';
    }

    const orbText = getStatusOrbText();
    if (orbText) orbText.textContent = '';

    const panelLabel = (segNum >= 2)
      ? (retryMode ? `Reintentando parte ${segNum}...` : `Escuchando parte ${segNum}...`)
      : 'Escuchando...';
    syncSettingsStatusIndicator('LISTENING', panelLabel);
  };

  // Estado: Streaming reactivo en vivo (Tools, PowerShell, Everything)
  window.setStreamingStatus = function(label) {
    applyVizState('THINKING');

    const title = getStatusTitle();
    if (title) {
      title.textContent = truncateTitleText(label || 'PENSANDO...');
      title.className = 'status-thinking';
    }
    syncSettingsStatusIndicator(
      isDeepFocusActive ? 'REASONING_HIGH' : 'THINKING',
      isDeepFocusActive ? 'Razonamiento avanzado' : 'Procesando...'
    );
  };

  // Estado: Procesando general
  window.setProcessing = function(text = 'PROCESANDO...') {
    applyVizState('THINKING');

    const title = getStatusTitle();
    if (title) {
      title.textContent = truncateTitleText(text || 'PROCESANDO...');
      title.className = 'status-thinking';
    }
    syncSettingsStatusIndicator(
      isDeepFocusActive ? 'REASONING_HIGH' : 'THINKING',
      isDeepFocusActive ? 'Razonamiento avanzado' : 'Procesando...'
    );
  };

  // Estado: Previsualizador Izquierdo (Muestra contenido enriquecido)
  window.setSplitView = function(htmlContent) {
    const container = getDockContainer();
    const previewContent = getPreviewContent();

    if (!htmlContent || !htmlContent.trim()) {
      window.clearSplitView();
      return;
    }

    if (previewContent) {
      previewContent.innerHTML = htmlContent;
    }
    if (container) {
      container.classList.add('has-preview');
      if (container.classList.contains('mini-mode')) {
        container.classList.add('has-pending-cards');
      }
    }
  };

  // Limpiar y ocultar Previsualizador Izquierdo
  window.clearSplitView = function() {
    const container = getDockContainer();
    const previewContent = getPreviewContent();

    if (container) {
      container.classList.remove('has-preview');
      container.classList.remove('has-pending-cards');
    }
    if (previewContent) {
      previewContent.innerHTML = '';
    }
  };

  // Estado: Timeout de micrófono
  window.setTimeoutFeedback = function() {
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

    const orbText = getStatusOrbText();
    if (orbText) orbText.textContent = 'Esperando llamado...';
    syncSettingsStatusIndicator('WAITING', 'En espera');
  };

  // Estado: Recuperación silenciosa (#D60B0B feedback)
  window.setRecoveryStatus = function(label = '[Restableciendo núcleo...]') {
    const title = getStatusTitle();
    if (title) {
      title.textContent = label;
      title.className = 'status-thinking';
    }
    syncSettingsStatusIndicator('THINKING', 'Restableciendo núcleo...');
  };

  // Reproducir Voz Sintetizada de Akai y alimentar el visualizador (Dual-Track: ack o final)
  window.playAkaiVoice = function(b64Audio, textoOrbe = '', moduloIzquierdo = null, esperaRespuesta = false, audioType = 'final') {
    const isAck = (audioType === 'ack');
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

    const orbText = getStatusOrbText();
    if (orbText && textoOrbe) {
      orbText.textContent = truncateOrbText(textoOrbe);
    }

    // El previsualizador izquierdo SOLO se renderiza en la respuesta final de Gemini (RF-5, RF-8)
    if (!isAck && moduloIzquierdo) {
      window.setSplitView(moduloIzquierdo);
    }

    const viz = getVisualizer();
    if (viz && b64Audio) {
      desiredVizState = 'SPEAKING';
      syncSettingsStatusIndicator('SPEAKING', 'Hablando...');
      viz.playBase64Audio(b64Audio, function() {
        if (isAck) {
          // Si la voz final ya está reproduciéndose o en transición de ducking, evitar parpadeo a THINKING
          if (viz.isFinalPlaying || viz.duckingTimeout) {
            return;
          }
          // Al concluir el acuse de forma natural, retornar a THINKING mientras Gemini procesa
          applyVizState('THINKING');
          const t = getStatusTitle();
          if (t) {
            t.textContent = 'PENSANDO...';
            t.className = 'status-thinking';
          }
          const o = getStatusOrbText();
          if (o) {
            o.textContent = '';
          }
          syncSettingsStatusIndicator(
            isDeepFocusActive ? 'REASONING_HIGH' : 'THINKING',
            isDeepFocusActive ? 'Razonamiento avanzado' : 'Procesando...'
          );
          if (window.pywebview && window.pywebview.api && window.pywebview.api.on_tts_finished) {
            window.pywebview.api.on_tts_finished('ack');
          }
        } else {
          desiredVizState = esperaRespuesta ? 'LISTENING' : 'WAITING';
          applyVizState(desiredVizState);
          const t = getStatusTitle();
          if (t) {
            if (esperaRespuesta) {
              t.textContent = 'ESCUCHANDO...';
              t.className = 'status-listening';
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
        applyVizState('THINKING');
        const o = getStatusOrbText();
        if (o) {
          o.textContent = '';
        }
        syncSettingsStatusIndicator(
          isDeepFocusActive ? 'REASONING_HIGH' : 'THINKING',
          isDeepFocusActive ? 'Razonamiento avanzado' : 'Procesando...'
        );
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
    const container = getDockContainer();
    if (container) {
      container.classList.remove('dock-collapsing');
      container.classList.remove('dock-emerging');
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

    applySettingsOpenState(false);
    window.stopAkaiVoice();

    const container = getDockContainer();
    if (container) {
      container.classList.remove('dock-emerging');
      container.classList.remove('dock-collapsing');
      void container.offsetWidth; // Forzar reflow para reproducir siempre la animación
      container.classList.add('dock-collapsing');
    }

    setTimeout(() => {
      applyVizState('STANDBY'); // Detiene el loop de animación (0 FPS)
      if (window.pywebview && window.pywebview.api && window.pywebview.api.standby_completed) {
        window.pywebview.api.standby_completed();
      }
      isCollapsing = false;
    }, 320);
  };

  // Modo Mini-Visualizador (88 × 88 px) (T8)
  window.enterMiniMode = function() {
    applySettingsOpenState(false);
    const container = getDockContainer();
    if (container) {
      container.classList.add('mini-mode');
    }
    document.body.classList.add('mini-mode-active');
    const viz = getVisualizer();
    if (viz && typeof viz.setMiniMode === 'function') {
      viz.setMiniMode(true);
    }
  };

  window.exitMiniMode = function() {
    const container = getDockContainer();
    if (container) {
      container.classList.remove('mini-mode');
      container.classList.remove('has-pending-cards');
    }
    document.body.classList.remove('mini-mode-active');
    const viz = getVisualizer();
    if (viz && typeof viz.setMiniMode === 'function') {
      viz.setMiniMode(false);
    }
  };

  // Event Listeners
  window.addEventListener('pywebviewready', syncVoiceVolumeFromBackend);

  document.addEventListener('DOMContentLoaded', function() {
    syncSettingsStatusIndicator(currentSettingsStatusKey, currentSettingsStatusLabel);
    renderVoiceVolumeUI(currentVoiceVolume);
    syncVoiceVolumeFromBackend();
    refreshReplayButtonUI();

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
        applySettingsOpenState(false);
        if (window.pywebview && window.pywebview.api && window.pywebview.api.open_live_console) {
          window.pywebview.api.open_live_console();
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
