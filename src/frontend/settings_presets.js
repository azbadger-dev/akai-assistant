(function () {
  'use strict';

  let activePreset = 'efficient';
  let switchInFlight = false;

  function hasApi(name) {
    return Boolean(window.pywebview && window.pywebview.api && typeof window.pywebview.api[name] === 'function');
  }

  function applyPresetUI(preset) {
    activePreset = preset === 'maximum' ? 'maximum' : 'efficient';
    const effBtn = document.getElementById('btn-preset-efficient');
    const maxBtn = document.getElementById('btn-preset-maximum');
    if (effBtn) {
      const isEff = activePreset === 'efficient';
      effBtn.classList.toggle('is-active', isEff);
      effBtn.setAttribute('aria-pressed', String(isEff));
    }
    if (maxBtn) {
      const isMax = activePreset === 'maximum';
      maxBtn.classList.toggle('is-active', isMax);
      maxBtn.setAttribute('aria-pressed', String(isMax));
    }
  }

  function showRestartPrompt(preset) {
    const prompt = document.getElementById('preset-restart-prompt');
    const desc = document.getElementById('preset-restart-desc');
    if (!prompt) return;
    if (desc) {
      const label = preset === 'maximum' ? 'Máximo' : 'Eficiente';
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
    const normalized = targetPreset === 'maximum' ? 'maximum' : 'efficient';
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
        applyPresetUI(res.preset || normalized);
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
        applyPresetUI(res.preset);
      }
    } catch (_) {}
  }

  window.setConsumptionPresetState = function (preset) {
    applyPresetUI(preset);
  };

  function bindPresetControls() {
    const effBtn = document.getElementById('btn-preset-efficient');
    const maxBtn = document.getElementById('btn-preset-maximum');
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
