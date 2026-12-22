(function () {
  'use strict';

  const EFFORT_ORDER = { none: 0, low: 1, medium: 2, high: 3, xhigh: 4, max: 5 };
  let catalog = null;
  let enableLightingMcp = false;
  let isValidFlag = true;
  let onChangeCb = null;
  let validationSeq = 0;

  function el(id) { return document.getElementById(id); }

  function hasApi(name) {
    return Boolean(window.pywebview && window.pywebview.api && typeof window.pywebview.api[name] === 'function');
  }

  function formatEffortLabel(effort) {
    const low = String(effort || '').trim().toLowerCase();
    return low === 'xhigh' ? 'XHigh' : (low ? low.charAt(0).toUpperCase() + low.slice(1) : '');
  }

  function getFamilies() {
    if (!catalog || !Array.isArray(catalog.families)) return [];
    return catalog.families.slice().sort(function (a, b) {
      return (b.power_rank || 0) - (a.power_rank || 0);
    });
  }

  function findFamily(familyKey) {
    const key = String(familyKey || '').trim().toLowerCase();
    return getFamilies().find(function (f) { return f.family_key === key; }) || null;
  }

  function findEntryById(modelId) {
    const target = String(modelId || '').trim().toLowerCase();
    const fams = getFamilies();
    for (let i = 0; i < fams.length; i += 1) {
      const effs = Array.isArray(fams[i].efforts) ? fams[i].efforts : [];
      for (let j = 0; j < effs.length; j += 1) {
        if (String(effs[j].id || '').toLowerCase() === target) {
          return { family: fams[i], effort: effs[j] };
        }
      }
    }
    return null;
  }

  function fillFamilySelect(selectId, selectedKey) {
    const node = el(selectId);
    if (!node) return '';
    const fams = getFamilies();
    node.innerHTML = '';
    fams.forEach(function (fam) {
      const opt = document.createElement('option');
      opt.value = fam.family_key;
      opt.textContent = fam.short_name || fam.display_name;
      node.appendChild(opt);
    });
    const chosen = fams.some(function (f) { return f.family_key === selectedKey; })
      ? selectedKey
      : (fams[0] ? fams[0].family_key : '');
    node.value = chosen;
    return chosen;
  }

  function fillEffortSelect(selectId, familyKey, preferredEffort) {
    const node = el(selectId);
    if (!node) return '';
    const fam = findFamily(familyKey);
    node.innerHTML = '';
    if (!fam || !Array.isArray(fam.efforts) || !fam.efforts.length) return '';
    const effs = fam.efforts.slice().sort(function (a, b) {
      return (EFFORT_ORDER[a.effort] ?? 99) - (EFFORT_ORDER[b.effort] ?? 99);
    });
    effs.forEach(function (eff) {
      const opt = document.createElement('option');
      opt.value = eff.id;
      opt.setAttribute('data-effort', eff.effort);
      opt.textContent = formatEffortLabel(eff.effort);
      node.appendChild(opt);
    });
    const pref = String(preferredEffort || '').trim().toLowerCase();
    const match = effs.find(function (e) { return e.effort === pref; }) || effs[0];
    node.value = match.id;
    return match.effort;
  }

  function getSelectedMeta(effortSelectId) {
    const node = el(effortSelectId);
    if (!node || !node.value) return { id: '', effort: '' };
    const found = findEntryById(node.value);
    if (found) return { id: found.effort.id, effort: found.effort.effort };
    const opt = node.options[node.selectedIndex];
    return { id: node.value, effort: opt ? (opt.getAttribute('data-effort') || '') : '' };
  }

  function renderMcpSwitch() {
    const sw = el('switch-custom-mcp');
    if (!sw) return;
    sw.classList.toggle('is-active', Boolean(enableLightingMcp));
    sw.setAttribute('aria-checked', String(Boolean(enableLightingMcp)));
  }

  function renderSummaries(summaries) {
    if (!summaries || typeof summaries !== 'object') return;
    [['efficient', 'preset-desc-efficient'], ['maximum', 'preset-desc-maximum'], ['custom', 'preset-desc-custom']].forEach(function (pair) {
      const node = el(pair[1]);
      if (node && summaries[pair[0]] && summaries[pair[0]].desc) {
        node.textContent = String(summaries[pair[0]].desc);
      }
    });
  }

  function applyBanner(res) {
    const banner = el('custom-validation-banner');
    if (!banner) return;
    banner.classList.remove('is-error', 'is-warning');
    if (!res || res.relation === 'greater') {
      banner.hidden = true;
      banner.textContent = '';
      return;
    }
    if (!res.ok) {
      banner.hidden = false;
      banner.classList.add('is-error');
      banner.textContent = res.error || 'El modelo Avanzado debe ser igual o superior al modelo Base.';
      return;
    }
    if (res.warning) {
      banner.hidden = false;
      banner.classList.add('is-warning');
      banner.textContent = res.warning;
      return;
    }
    banner.hidden = true;
    banner.textContent = '';
  }

  function validateLocally(baseId, advId) {
    const b = findEntryById(baseId);
    const a = findEntryById(advId);
    if (!b || !a) {
      return { ok: false, relation: 'invalid_model', error: 'Uno de los modelos seleccionados no está disponible.', warning: null };
    }
    const bRank = b.family.power_rank || 0;
    const aRank = a.family.power_rank || 0;
    const bEff = EFFORT_ORDER[b.effort.effort] ?? 99;
    const aEff = EFFORT_ORDER[a.effort.effort] ?? 99;
    if (aRank > bRank || (aRank === bRank && aEff > bEff)) {
      return { ok: true, relation: 'greater', error: null, warning: null };
    }
    if (aRank === bRank && aEff === bEff) {
      return {
        ok: true,
        relation: 'equal',
        error: null,
        warning: 'Base y Avanzado usan el mismo modelo y esfuerzo; es válido, pero no habrá escalamiento en turnos complejos.',
      };
    }
    return {
      ok: false,
      relation: 'lower',
      error: 'El modelo Avanzado (' + a.family.short_name + ' ' + formatEffortLabel(a.effort.effort) +
        ') no puede ser inferior al Base (' + b.family.short_name + ' ' + formatEffortLabel(b.effort.effort) + ').',
      warning: null,
    };
  }

  function updateLocalSummaryPreview() {
    const base = getSelectedMeta('select-base-effort');
    const adv = getSelectedMeta('select-adv-effort');
    const b = findEntryById(base.id);
    const a = findEntryById(adv.id);
    const node = el('preset-desc-custom');
    if (node && b && a) {
      const mcpTxt = enableLightingMcp ? 'MCP de iluminación activo' : 'MCP de iluminación apagado';
      node.textContent = 'Base: ' + b.family.short_name + ' ' + formatEffortLabel(b.effort.effort) +
        ' · Avanzado: ' + a.family.short_name + ' ' + formatEffortLabel(a.effort.effort) + ' · ' + mcpTxt + '.';
    }
  }

  async function runValidation() {
    const payload = getPayload();
    const local = validateLocally(payload.base_model, payload.advanced_model);
    isValidFlag = Boolean(local.ok);
    applyBanner(local);
    updateLocalSummaryPreview();
    if (typeof onChangeCb === 'function') onChangeCb(isValidFlag);

    if (!hasApi('validate_custom_models')) return local;
    const seq = ++validationSeq;
    try {
      const remote = await window.pywebview.api.validate_custom_models(payload);
      if (seq !== validationSeq || !remote || typeof remote !== 'object') return local;
      isValidFlag = Boolean(remote.ok);
      applyBanner(remote);
      if (typeof onChangeCb === 'function') onChangeCb(isValidFlag);
      return remote;
    } catch (_) {
      return local;
    }
  }

  function getPayload() {
    const base = getSelectedMeta('select-base-effort');
    const adv = getSelectedMeta('select-adv-effort');
    return {
      base_model: base.id,
      base_effort: base.effort,
      advanced_model: adv.id,
      advanced_effort: adv.effort,
      enable_lighting_mcp: Boolean(enableLightingMcp),
    };
  }

  function populateDropdowns(customModels) {
    const fams = getFamilies();
    if (!fams.length) return;
    const bFound = customModels && findEntryById(customModels.base_model);
    const aFound = customModels && findEntryById(customModels.advanced_model);

    const defBaseFam = fams.length > 1 ? fams[fams.length - 1].family_key : fams[0].family_key;
    const defAdvFam = fams[0].family_key;

    const baseKey = fillFamilySelect('select-base-family', bFound ? bFound.family.family_key : defBaseFam);
    fillEffortSelect('select-base-effort', baseKey, bFound ? bFound.effort.effort : 'high');

    const advKey = fillFamilySelect('select-adv-family', aFound ? aFound.family.family_key : defAdvFam);
    fillEffortSelect('select-adv-effort', advKey, aFound ? aFound.effort.effort : 'high');

    if (customModels && typeof customModels.enable_lighting_mcp === 'boolean') {
      enableLightingMcp = customModels.enable_lighting_mcp;
    }
    renderMcpSwitch();
  }

  async function refreshModels() {
    if (!hasApi('refresh_models_catalog')) return;
    const btn = el('btn-refresh-models');
    const status = el('custom-refresh-status');
    const prev = getPayload();
    if (btn) { btn.disabled = true; btn.textContent = 'Actualizando...'; }
    if (status) { status.hidden = false; status.textContent = 'Consultando modelos disponibles...'; }
    try {
      const res = await window.pywebview.api.refresh_models_catalog();
      if (res && res.catalog) {
        catalog = res.catalog;
        populateDropdowns(Object.assign({}, res.custom_models || {}, prev));
      }
      if (res && res.preset_summary) renderSummaries(res.preset_summary);
      if (status) {
        status.hidden = false;
        status.textContent = res && res.ok
          ? 'Lista actualizada desde agy models.'
          : (res && res.error ? res.error + ' Se conserva la lista local.' : 'Se conservó la lista local.');
      }
      await runValidation();
    } catch (_) {
      if (status) { status.hidden = false; status.textContent = 'No se pudo actualizar; se conserva la lista local.'; }
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = 'Actualizar lista'; }
    }
  }

  function hydrate(nextCatalog, customModels, summaries, onValidationChange) {
    onChangeCb = onValidationChange || onChangeCb;
    if (nextCatalog && typeof nextCatalog === 'object') catalog = nextCatalog;
    renderSummaries(summaries);
    populateDropdowns(customModels || null);
    runValidation();
  }

  function setPanelVisible(visible) {
    const panel = el('custom-models-panel');
    if (panel) panel.hidden = !visible;
    if (visible) runValidation();
  }

  function bind(onValidationChange) {
    onChangeCb = onValidationChange || onChangeCb;
    const bf = el('select-base-family');
    const be = el('select-base-effort');
    const af = el('select-adv-family');
    const ae = el('select-adv-effort');
    const sw = el('switch-custom-mcp');
    const refBtn = el('btn-refresh-models');

    if (bf) {
      bf.addEventListener('change', function () {
        const cur = getSelectedMeta('select-base-effort');
        fillEffortSelect('select-base-effort', bf.value, cur.effort || 'high');
        runValidation();
      });
    }
    if (af) {
      af.addEventListener('change', function () {
        const cur = getSelectedMeta('select-adv-effort');
        fillEffortSelect('select-adv-effort', af.value, cur.effort || 'high');
        runValidation();
      });
    }
    if (be) be.addEventListener('change', runValidation);
    if (ae) ae.addEventListener('change', runValidation);
    if (sw) {
      sw.addEventListener('click', function () {
        enableLightingMcp = !enableLightingMcp;
        renderMcpSwitch();
        updateLocalSummaryPreview();
      });
    }
    if (refBtn) refBtn.addEventListener('click', refreshModels);
  }

  window.AkaiOnboardingModels = {
    bind: bind,
    getPayload: getPayload,
    hydrate: hydrate,
    isValid: function () { return isValidFlag; },
    refresh: refreshModels,
    renderSummaries: renderSummaries,
    setPanelVisible: setPanelVisible,
  };
})();
