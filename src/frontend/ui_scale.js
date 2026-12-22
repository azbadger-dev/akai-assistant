(function () {
  'use strict';

  const ALLOWED_PCTS = [50, 75, 100, 125, 150, 175];

  let lastConfirmedState = {
    requested_scale: 1.0,
    effective_scale: 1.0,
    is_clamped: false,
    max_allowed_scale: 1.75,
  };

  let isDragging = false;
  let pendingCommit = false;
  let suppressNextChange = false;
  let commitInFlight = false;
  let queuedScale = null;
  let wheelDebounceTimer = null;

  function hasApi(name) {
    return Boolean(window.pywebview && window.pywebview.api && typeof window.pywebview.api[name] === 'function');
  }

  function snapPct(rawValue) {
    const parsed = Number(rawValue);
    if (!Number.isFinite(parsed)) {
      return 100;
    }
    let best = 100;
    let bestDist = Infinity;
    for (let i = 0; i < ALLOWED_PCTS.length; i += 1) {
      const candidate = ALLOWED_PCTS[i];
      const dist = Math.abs(parsed - candidate);
      if (dist < bestDist) {
        bestDist = dist;
        best = candidate;
      }
    }
    return best;
  }

  function scaleToPct(scaleVal) {
    const num = Number(scaleVal);
    if (!Number.isFinite(num)) {
      return 100;
    }
    return snapPct(Math.round(num * 100));
  }

  function pctToTrackRatio(pct) {
    const clamped = Math.max(50, Math.min(175, pct));
    return ((clamped - 50) / 125) * 100 + '%';
  }

  function getElements() {
    return {
      row: document.getElementById('ui-scale-control'),
      slider: document.getElementById('ui-scale-slider'),
      badge: document.getElementById('ui-scale-badge'),
      resetBtn: document.getElementById('btn-ui-scale-reset'),
      settingsBtn: document.getElementById('btn-settings-dock'),
      settingsModule: document.getElementById('settings-module'),
      dockContainer: document.getElementById('dock-container'),
    };
  }

  function renderVisual(sliderPct, state, isPreview) {
    const els = getElements();
    if (!els.slider || !els.badge || !els.row) {
      return;
    }

    const reqPct = snapPct(sliderPct);
    const effPct = state ? scaleToPct(state.effective_scale) : reqPct;
    const isClamped = Boolean(!isPreview && state && state.is_clamped && effPct < reqPct);

    els.slider.value = String(reqPct);
    els.slider.style.setProperty('--scale-pct', pctToTrackRatio(reqPct));
    els.slider.setAttribute('aria-valuenow', String(reqPct));
    els.slider.setAttribute('aria-valuetext', isClamped ? effPct + '% máximo' : reqPct + '%');

    els.row.classList.toggle('is-dragging', Boolean(isDragging));
    els.row.classList.toggle('is-clamped', isClamped);

    if (isPreview) {
      els.badge.textContent = reqPct + '%';
      els.row.title = 'Vista previa de escala: ' + reqPct + '% (suelta para aplicar)';
    } else if (isClamped) {
      els.badge.textContent = effPct + '% · máx';
      els.row.title = 'Solicitado ' + reqPct + '% · Acotado a ' + effPct + '% por tamaño de pantalla';
    } else {
      els.badge.textContent = effPct + '%';
      els.row.title = 'Escala global de la interfaz (' + effPct + '%)';
    }
  }

  function applyConfirmedState(rawState) {
    if (rawState && typeof rawState === 'object') {
      const req = Number(rawState.requested_scale);
      const eff = Number(rawState.effective_scale);
      const maxAllowed = Number(rawState.max_allowed_scale);
      lastConfirmedState = {
        requested_scale: Number.isFinite(req) ? scaleToPct(req) / 100 : lastConfirmedState.requested_scale,
        effective_scale: Number.isFinite(eff) ? scaleToPct(eff) / 100 : lastConfirmedState.effective_scale,
        is_clamped: Boolean(rawState.is_clamped),
        max_allowed_scale: Number.isFinite(maxAllowed) ? scaleToPct(maxAllowed) / 100 : lastConfirmedState.max_allowed_scale,
      };
    }
    if (!isDragging) {
      renderVisual(scaleToPct(lastConfirmedState.requested_scale), lastConfirmedState, false);
    }
  }

  function cancelPendingDrag() {
    if (!isDragging) {
      return;
    }
    isDragging = false;
    pendingCommit = false;
    const els = getElements();
    if (els.row) {
      els.row.classList.remove('is-dragging');
    }
    renderVisual(scaleToPct(lastConfirmedState.requested_scale), lastConfirmedState, false);
  }

  function drainQueuedScale() {
    if (queuedScale !== null) {
      const nextScale = queuedScale;
      queuedScale = null;
      if (nextScale !== lastConfirmedState.requested_scale) {
        commitScale(nextScale);
      }
    }
  }

  async function commitScale(targetScale) {
    const cleanScale = snapPct(Math.round(Number(targetScale) * 100)) / 100;
    if (!hasApi('set_ui_scale')) {
      applyConfirmedState({
        requested_scale: cleanScale,
        effective_scale: cleanScale,
        is_clamped: false,
        max_allowed_scale: 1.75,
      });
      return;
    }

    if (commitInFlight) {
      queuedScale = cleanScale;
      return;
    }

    commitInFlight = true;
    try {
      const res = await window.pywebview.api.set_ui_scale(cleanScale);
      if (res && res.ok) {
        applyConfirmedState(res);
      } else {
        await hydrateFromBackend();
      }
    } catch (_) {
      await hydrateFromBackend();
    } finally {
      commitInFlight = false;
      drainQueuedScale();
    }
  }

  async function resetScale() {
    cancelPendingDrag();
    if (wheelDebounceTimer) {
      clearTimeout(wheelDebounceTimer);
      wheelDebounceTimer = null;
    }
    if (!hasApi('reset_ui_scale')) {
      commitScale(1.0);
      return;
    }
    if (commitInFlight) {
      queuedScale = 1.0;
      return;
    }
    commitInFlight = true;
    try {
      const res = await window.pywebview.api.reset_ui_scale();
      if (res && res.ok) {
        applyConfirmedState(res);
      } else {
        await hydrateFromBackend();
      }
    } catch (_) {
      await hydrateFromBackend();
    } finally {
      commitInFlight = false;
      drainQueuedScale();
    }
  }

  async function hydrateFromBackend() {
    if (!hasApi('get_ui_scale_state')) {
      applyConfirmedState(lastConfirmedState);
      return;
    }
    try {
      const res = await window.pywebview.api.get_ui_scale_state();
      if (res && res.ok) {
        applyConfirmedState(res);
      }
    } catch (_) {}
  }

  window.setUiScaleState = function (state) {
    applyConfirmedState(state);
  };

  function bindUiScaleControls() {
    const els = getElements();
    if (!els.slider || !els.row) {
      return;
    }

    const beginDrag = function (e) {
      e.stopPropagation();
      if (wheelDebounceTimer) {
        clearTimeout(wheelDebounceTimer);
        wheelDebounceTimer = null;
      }
      isDragging = true;
      pendingCommit = false;
      els.row.classList.add('is-dragging');
    };

    els.slider.addEventListener('pointerdown', beginDrag);
    els.slider.addEventListener('mousedown', beginDrag);

    els.slider.addEventListener('input', function (e) {
      e.stopPropagation();
      const pct = snapPct(els.slider.value);
      if (isDragging) {
        pendingCommit = true;
        renderVisual(pct, lastConfirmedState, true);
      } else {
        suppressNextChange = true;
        setTimeout(function () {
          suppressNextChange = false;
        }, 0);
        renderVisual(pct, lastConfirmedState, true);
        commitScale(pct / 100);
      }
    });

    els.slider.addEventListener('change', function (e) {
      e.stopPropagation();
      if (suppressNextChange) {
        suppressNextChange = false;
        return;
      }
      const pct = snapPct(els.slider.value);
      const wasDragging = isDragging;
      isDragging = false;
      pendingCommit = false;
      els.row.classList.remove('is-dragging');
      if (wasDragging || pct !== scaleToPct(lastConfirmedState.requested_scale)) {
        commitScale(pct / 100);
      } else {
        renderVisual(scaleToPct(lastConfirmedState.requested_scale), lastConfirmedState, false);
      }
    });

    els.slider.addEventListener('wheel', function (e) {
      if (e.deltaY === 0) {
        return;
      }
      e.preventDefault();
      e.stopPropagation();
      if (isDragging) {
        return;
      }
      const currentPct = snapPct(els.slider.value);
      const idx = ALLOWED_PCTS.indexOf(currentPct);
      const step = e.deltaY < 0 ? 1 : -1;
      const nextIdx = Math.max(0, Math.min(ALLOWED_PCTS.length - 1, idx + step));
      const nextPct = ALLOWED_PCTS[nextIdx];
      if (nextPct === currentPct) {
        return;
      }
      renderVisual(nextPct, lastConfirmedState, true);
      if (wheelDebounceTimer) {
        clearTimeout(wheelDebounceTimer);
      }
      wheelDebounceTimer = setTimeout(function () {
        wheelDebounceTimer = null;
        commitScale(nextPct / 100);
      }, 180);
    }, { passive: false });

    window.addEventListener('pointerup', function () {
      if (!isDragging) {
        return;
      }
      setTimeout(function () {
        if (!isDragging) {
          return;
        }
        if (pendingCommit && document.hasFocus()) {
          const pct = snapPct(els.slider.value);
          isDragging = false;
          pendingCommit = false;
          els.row.classList.remove('is-dragging');
          commitScale(pct / 100);
        } else {
          cancelPendingDrag();
        }
      }, 30);
    });

    els.slider.addEventListener('pointercancel', cancelPendingDrag);
    window.addEventListener('pointercancel', cancelPendingDrag);
    window.addEventListener('blur', cancelPendingDrag);
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) {
        cancelPendingDrag();
      }
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        cancelPendingDrag();
      }
    });

    if (els.resetBtn) {
      els.resetBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        resetScale();
      });
    }

    if (els.settingsBtn) {
      els.settingsBtn.addEventListener('click', function () {
        cancelPendingDrag();
        hydrateFromBackend();
      });
    }

    if (els.dockContainer && typeof MutationObserver === 'function') {
      const observer = new MutationObserver(function () {
        if (!els.dockContainer.classList.contains('settings-open')) {
          cancelPendingDrag();
        }
      });
      observer.observe(els.dockContainer, { attributes: true, attributeFilter: ['class'] });
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    bindUiScaleControls();
    applyConfirmedState(lastConfirmedState);
    if (window.pywebview && window.pywebview.api) {
      hydrateFromBackend();
    } else {
      window.addEventListener('pywebviewready', hydrateFromBackend, { once: true });
    }
  });
})();
