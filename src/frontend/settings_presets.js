(function () {
  'use strict';

  const ALLOWED_PRESETS = ['efficient', 'maximum', 'custom'];
  let activePreset = 'efficient';
  let switchInFlight = false;

  function hasApi(name) {
    return Boolean(window.pywebview && window.pywebview.api && typeof window.pywebview.api[name] === 'function');
  }

  function normalizePreset(preset) {
    const clean = String(preset || '').trim().toLowerCase();
    return ALLOWED_PRESETS.indexOf(clean) !== -1 ? clean : 'efficient';
  }

  function applyPresetTooltips(labels) {
    const tooltips = labels && labels.preset_tooltips;
    if (!tooltips || typeof tooltips !== 'object') return;
    [
      ['btn-preset-efficient', 'efficient'],
      ['btn-preset-maximum', 'maximum'],
      ['btn-preset-custom', 'custom'],
    ].forEach(function (pair) {
      const btn = document.getElementById(pair[0]);
      if (btn && tooltips[pair[1]]) btn.title = String(tooltips[pair[1]]);
    });
  }

  function applyPresetUI(preset, labels) {
    activePreset = normalizePreset(preset);
    [
      ['btn-preset-efficient', 'efficient'],
      ['btn-preset-maximum', 'maximum'],
      ['btn-preset-custom', 'custom'],
    ].forEach(function (pair) {
      const btn = document.getElementById(pair[0]);
      if (!btn) return;
      const isAct = activePreset === pair[1];
      btn.classList.toggle('is-active', isAct);
      btn.setAttribute('aria-pressed', String(isAct));
    });
    const editBtn = document.getElementById('btn-preset-edit');
    if (editBtn) editBtn.hidden = activePreset !== 'custom';
    if (labels && typeof labels === 'object') {
      applyPresetTooltips(labels);
      if (typeof window.setModelLabelsState === 'function') {
        window.setModelLabelsState(labels);
      }
    }
  }

  function openCustomInOnboarding() {
    if (!hasApi('open_onboarding')) return;
    try {
      window.pywebview.api.open_onboarding('preset', true);
    } catch (_) {
      window.pywebview.api.open_onboarding();
    }
  }

  function showRestartPrompt(preset) {
    const prompt = document.getElementById('preset-restart-prompt');
    const desc = document.getElementById('preset-restart-desc');
    if (!prompt) return;
    if (desc) {
      const label = preset === 'maximum' ? 'Máximo' : (preset === 'custom' ? 'Custom' : 'Eficiente');
      desc.textContent =
        'Preset "' + label + '" guardado. Reinicia Akai para aplicar los modelos y herramientas por completo.';
    }
    prompt.hidden = false;
  }

  function hideRestartPrompt() {
    const prompt = document.getElementById('preset-restart-prompt');
    if (prompt) prompt.hidden = true;
  }

  async function selectConsumptionPreset(targetPreset) {
    const normalized = normalizePreset(targetPreset);
    if (normalized === 'custom') {
      openCustomInOnboarding();
      return;
    }
    if (switchInFlight || normalized === activePreset) return;

    applyPresetUI(normalized);
    if (!hasApi('set_consumption_preset')) {
      showRestartPrompt(normalized);
      return;
    }

    switchInFlight = true;
    try {
      const res = await window.pywebview.api.set_consumption_preset(normalized);
      if (res && res.ok) {
        applyPresetUI(res.preset || normalized, res.labels);
        if (res.restart_required) {
          showRestartPrompt(res.preset || normalized);
        }
      } else {
        await hydratePresetFromBackend();
      }
    } catch (_) {
      await hydratePresetFromBackend();
    } finally {
      switchInFlight = false;
    }
  }

  async function hydratePresetFromBackend() {
    if (!hasApi('get_consumption_preset')) return;
    try {
      const res = await window.pywebview.api.get_consumption_preset();
      if (res && res.ok && res.preset) {
        applyPresetUI(res.preset, res.labels);
      }
    } catch (_) {}
  }

  window.setConsumptionPresetState = function (preset, labels) {
    applyPresetUI(preset, labels);
  };

  function bindPresetControls() {
    const effBtn = document.getElementById('btn-preset-efficient');
    const maxBtn = document.getElementById('btn-preset-maximum');
    const cusBtn = document.getElementById('btn-preset-custom');
    const editBtn = document.getElementById('btn-preset-edit');
    const openOnboardingBtn = document.getElementById('btn-open-onboarding');
    const restartNowBtn = document.getElementById('btn-preset-restart-now');
    const restartLaterBtn = document.getElementById('btn-preset-restart-later');
    const settingsBtn = document.getElementById('btn-settings-dock');

    if (effBtn) {
      effBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        selectConsumptionPreset('efficient');
      });
    }
    if (maxBtn) {
      maxBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        selectConsumptionPreset('maximum');
      });
    }
    if (cusBtn) {
      cusBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        openCustomInOnboarding();
      });
    }
    if (editBtn) {
      editBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        openCustomInOnboarding();
      });
    }
    if (openOnboardingBtn) {
      openOnboardingBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        if (hasApi('open_onboarding')) {
          window.pywebview.api.open_onboarding();
        }
      });
    }
    if (restartNowBtn) {
      restartNowBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        hideRestartPrompt();
        if (hasApi('restart_akai_from_ui')) {
          window.pywebview.api.restart_akai_from_ui();
        }
      });
    }
    if (restartLaterBtn) {
      restartLaterBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        hideRestartPrompt();
      });
    }
    if (settingsBtn) {
      settingsBtn.addEventListener('click', function () {
        hydratePresetFromBackend();
      });
    }
  }

  document.addEventListener('DOMContentLoaded', function () {
    bindPresetControls();
    if (window.pywebview && window.pywebview.api) {
      hydratePresetFromBackend();
    } else {
      window.addEventListener('pywebviewready', hydratePresetFromBackend, { once: true });
    }
  });
})();
