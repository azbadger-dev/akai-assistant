(function () {
  'use strict';

  const MODES = ['auto', 'high', 'low'];
  const DEFAULT_MODE = 'auto';

  const PROFILES = Object.freeze({
    high: Object.freeze({
      useBloom: true, bloomScale: 1.0, normalDetail: 16, miniDetail: 6, maxDpr: 2,
      showParticles: true, particleCount: 1200, idleFpsCap: 0, speakingFpsCap: 0,
      pointsSizeNormal: 0.08, pointsSizeMini: 0.095,
    }),
    low: Object.freeze({
      useBloom: true, bloomScale: 0.5, normalDetail: 12, miniDetail: 5, maxDpr: 1,
      showParticles: true, particleCount: 500, idleFpsCap: 60, speakingFpsCap: 60,
      pointsSizeNormal: 0.08, pointsSizeMini: 0.095,
    }),
  });

  const SOFTWARE_TOKENS = ['swiftshader', 'llvmpipe', 'microsoft basic render', 'vmware', 'virtualbox', 'mesa offscreen'];
  const WARP_RE = /\bwarp\b/;
  const DEDICATED_RE = /(nvidia|geforce|\brtx\b|\bgtx\b|quadro|radeon\s+rx\b|radeon\s+pro\b|intel(?:\(r\))?\s+arc(?:\(tm\))?\s+[ab](?:\d|\b))/;
  const INTEGRATED_RE = /(intel(?:\(r\))?\s+(?:uhd|hd|iris|graphics\b)|radeon(?:\(tm\))?\s+(?:vega|graphics\b|(?:610|660|680|740|760|780|860|880|890)m\b)|\badreno\b|\bmali\b)/;

  const REASON_LABELS = {
    gpu_software: 'renderizador por software',
    gpu_integrated: 'gráficos integrados',
    gpu_dedicated: 'GPU dedicada',
    gpu_unknown: 'GPU no identificada',
    fps_degraded: 'ajuste automático por fluidez (<35 FPS)',
    user_high: 'selección manual',
    user_low: 'selección manual',
  };

  let configuredMode = DEFAULT_MODE;
  let lastDiagnostics = { mode: DEFAULT_MODE, effectiveQuality: 'high', reason: 'gpu_unknown' };
  let hydratedOnce = false;
  let setInFlight = false;
  let queuedMode = null;

  function hasApi(name) {
    return Boolean(window.pywebview && window.pywebview.api && typeof window.pywebview.api[name] === 'function');
  }

  function sanitizeMode(raw) {
    if (typeof raw !== 'string') return DEFAULT_MODE;
    const clean = raw.trim().toLowerCase();
    return MODES.indexOf(clean) !== -1 ? clean : DEFAULT_MODE;
  }

  function getProfile(effectiveQuality) {
    return effectiveQuality === 'low' ? PROFILES.low : PROFILES.high;
  }

  function classifyGpuRenderer(rendererStr, vendorStr) {
    const text = ((vendorStr || '') + ' ' + (rendererStr || '')).trim().toLowerCase();
    if (!text) return { profile: 'high', reason: 'gpu_unknown' };
    for (let i = 0; i < SOFTWARE_TOKENS.length; i += 1) {
      if (text.indexOf(SOFTWARE_TOKENS[i]) !== -1) return { profile: 'low', reason: 'gpu_software' };
    }
    if (WARP_RE.test(text)) return { profile: 'low', reason: 'gpu_software' };
    if (DEDICATED_RE.test(text)) return { profile: 'high', reason: 'gpu_dedicated' };
    if (INTEGRATED_RE.test(text)) return { profile: 'low', reason: 'gpu_integrated' };
    return { profile: 'high', reason: 'gpu_unknown' };
  }

  function detectGpuProfile(glContext) {
    if (!glContext || typeof glContext.getExtension !== 'function') {
      return { profile: 'high', reason: 'gpu_unknown' };
    }
    try {
      const dbg = glContext.getExtension('WEBGL_debug_renderer_info');
      if (!dbg) return { profile: 'high', reason: 'gpu_unknown' };
      return classifyGpuRenderer(
        glContext.getParameter(dbg.UNMASKED_RENDERER_WEBGL),
        glContext.getParameter(dbg.UNMASKED_VENDOR_WEBGL)
      );
    } catch (_) {
      return { profile: 'high', reason: 'gpu_unknown' };
    }
  }

  function resolveEffectiveProfile(rawMode, gpuInfoOrGl, sessionDegradedReason) {
    const mode = sanitizeMode(rawMode);
    if (mode === 'low') return { mode: 'low', effectiveQuality: 'low', reason: 'user_low', profile: PROFILES.low };
    if (mode === 'high') return { mode: 'high', effectiveQuality: 'high', reason: 'user_high', profile: PROFILES.high };
    if (sessionDegradedReason) {
      return { mode: 'auto', effectiveQuality: 'low', reason: sessionDegradedReason, profile: PROFILES.low };
    }
    const detected = (gpuInfoOrGl && typeof gpuInfoOrGl.profile === 'string')
      ? gpuInfoOrGl
      : detectGpuProfile(gpuInfoOrGl);
    const eff = detected.profile === 'low' ? 'low' : 'high';
    return { mode: 'auto', effectiveQuality: eff, reason: detected.reason || 'gpu_unknown', profile: getProfile(eff) };
  }

  function createFpsMonitor(options) {
    const opts = options && typeof options === 'object' ? options : {};
    const thresholdFps = Number.isFinite(opts.thresholdFps) ? opts.thresholdFps : 35;
    const windowMs = Number.isFinite(opts.windowMs) ? opts.windowMs : 3000;
    const minSamples = Number.isFinite(opts.minSamples) ? opts.minSamples : 30;
    const maxDtMs = Number.isFinite(opts.maxDtMs) ? opts.maxDtMs : 500;
    const onDegrade = typeof opts.onDegrade === 'function' ? opts.onDegrade : null;

    let samples = [];
    let windowTotalMs = 0;
    let degraded = false;

    function reset() {
      samples = [];
      windowTotalMs = 0;
      degraded = false;
    }

    function recordFrame(dtMs) {
      if (degraded || !Number.isFinite(dtMs) || dtMs <= 0 || dtMs > maxDtMs) return false;
      samples.push(dtMs);
      windowTotalMs += dtMs;
      while (samples.length > 1 && (windowTotalMs - samples[0]) >= windowMs) {
        windowTotalMs -= samples.shift();
      }
      if (windowTotalMs >= windowMs && samples.length >= minSamples) {
        const avgFps = (samples.length * 1000) / windowTotalMs;
        if (avgFps < thresholdFps) {
          degraded = true;
          if (onDegrade) onDegrade('fps_degraded');
          return true;
        }
      }
      return false;
    }

    return {
      recordFrame: recordFrame,
      reset: reset,
      isDegraded: function () { return degraded; },
      getStats: function () {
        return { avgFps: windowTotalMs > 0 ? (samples.length * 1000) / windowTotalMs : 0, samples: samples.length, windowTotalMs: windowTotalMs, degraded: degraded };
      },
    };
  }

  function getControls() {
    return {
      row: document.getElementById('visualizer-quality-control'),
      autoBtn: document.getElementById('btn-viz-quality-auto'),
      highBtn: document.getElementById('btn-viz-quality-high'),
      lowBtn: document.getElementById('btn-viz-quality-low'),
      vizContainer: document.getElementById('visualizer-container'),
    };
  }

  function buildTooltip(mode, effectiveQuality, reason) {
    const effLabel = effectiveQuality === 'low' ? 'Ligero activo' : 'Alto activo';
    if (mode === 'auto') {
      const detail = REASON_LABELS[reason] ? ' (' + REASON_LABELS[reason] + ')' : '';
      return 'Calidad del orbe: Auto · ' + effLabel + detail;
    }
    return 'Calidad del orbe: ' + effLabel;
  }

  function setContainerState(state, isDeepFocus, effectiveQuality) {
    const container = document.getElementById('visualizer-container');
    if (!container) return;
    if (state) container.setAttribute('data-viz-state', String(state));
    if (typeof isDeepFocus === 'boolean') container.classList.toggle('is-deep-focus', isDeepFocus);
    if (effectiveQuality === 'low' || effectiveQuality === 'high') {
      container.classList.toggle('viz-quality-low', effectiveQuality === 'low');
    }
  }

  function syncDomState(info) {
    if (info && typeof info === 'object') {
      lastDiagnostics = {
        mode: sanitizeMode(info.mode || configuredMode),
        effectiveQuality: info.effectiveQuality === 'low' ? 'low' : 'high',
        reason: info.reason || lastDiagnostics.reason || 'gpu_unknown',
      };
      configuredMode = lastDiagnostics.mode;
    }
    const els = getControls();
    const mapping = [[els.autoBtn, 'auto'], [els.highBtn, 'high'], [els.lowBtn, 'low']];
    for (let i = 0; i < mapping.length; i += 1) {
      const btn = mapping[i][0];
      if (!btn) continue;
      const isActive = mapping[i][1] === configuredMode;
      btn.classList.toggle('is-active', isActive);
      btn.setAttribute('aria-pressed', isActive ? 'true' : 'false');
    }
    if (els.row) {
      els.row.title = buildTooltip(lastDiagnostics.mode, lastDiagnostics.effectiveQuality, lastDiagnostics.reason);
      els.row.setAttribute('data-effective-quality', lastDiagnostics.effectiveQuality);
    }
    if (els.vizContainer) {
      els.vizContainer.classList.toggle('viz-quality-low', lastDiagnostics.effectiveQuality === 'low');
    }
  }

  function applyModeLocally(rawMode) {
    const mode = sanitizeMode(rawMode);
    configuredMode = mode;
    const viz = window.akaiVisualizer;
    if (viz && typeof viz.setQualityMode === 'function') {
      const diag = viz.setQualityMode(mode, { persist: false });
      syncDomState(diag);
      return diag;
    }
    const fallback = resolveEffectiveProfile(mode, null, null);
    syncDomState(fallback);
    return fallback;
  }

  function persistMode(mode) {
    if (!hasApi('set_visualizer_quality')) return;
    if (setInFlight) { queuedMode = mode; return; }
    setInFlight = true;
    Promise.resolve(window.pywebview.api.set_visualizer_quality(mode))
      .then(function (resp) {
        if (resp && typeof resp === 'object' && resp.mode && queuedMode === null) {
          const confirmed = sanitizeMode(resp.mode);
          if (confirmed !== configuredMode) applyModeLocally(confirmed);
        }
      })
      .catch(function () {})
      .finally(function () {
        setInFlight = false;
        if (queuedMode !== null) {
          const next = queuedMode;
          queuedMode = null;
          persistMode(next);
        }
      });
  }

  function selectMode(rawMode) {
    const mode = sanitizeMode(rawMode);
    applyModeLocally(mode);
    persistMode(mode);
  }

  function hydrateFromBackend() {
    if (hydratedOnce || !hasApi('get_visualizer_quality_state')) return;
    hydratedOnce = true;
    Promise.resolve(window.pywebview.api.get_visualizer_quality_state())
      .then(function (payload) {
        if (payload && typeof payload === 'object') window.setVisualizerQualityState(payload);
      })
      .catch(function () { hydratedOnce = false; });
  }

  function bindEvents() {
    const els = getControls();
    const btns = [[els.autoBtn, 'auto'], [els.highBtn, 'high'], [els.lowBtn, 'low']];
    for (let i = 0; i < btns.length; i += 1) {
      const btn = btns[i][0];
      const mode = btns[i][1];
      if (!btn || btn.dataset.vqBound === '1') continue;
      btn.dataset.vqBound = '1';
      btn.addEventListener('click', function (ev) { ev.stopPropagation(); selectMode(mode); });
      btn.addEventListener('keydown', function (ev) {
        if (ev.key === 'ArrowRight' || ev.key === 'ArrowLeft') {
          ev.preventDefault();
          const nextIdx = (i + (ev.key === 'ArrowRight' ? 1 : -1) + btns.length) % btns.length;
          if (btns[nextIdx][0]) btns[nextIdx][0].focus();
          selectMode(btns[nextIdx][1]);
        }
      });
    }
    syncDomState(lastDiagnostics);
    hydrateFromBackend();
  }

  window.setVisualizerQualityState = function (payload) {
    if (!payload || typeof payload !== 'object') return;
    hydratedOnce = true;
    applyModeLocally(sanitizeMode(payload.mode));
  };

  window.AkaiVisualizerQuality = {
    MODES: MODES.slice(),
    PROFILES: PROFILES,
    sanitizeMode: sanitizeMode,
    getProfile: getProfile,
    getConfiguredMode: function () { return configuredMode; },
    classifyGpuRenderer: classifyGpuRenderer,
    detectGpuProfile: detectGpuProfile,
    resolveEffectiveProfile: resolveEffectiveProfile,
    createFpsMonitor: createFpsMonitor,
    setContainerState: setContainerState,
    syncDomState: syncDomState,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
  window.addEventListener('pywebviewready', hydrateFromBackend);
})();
