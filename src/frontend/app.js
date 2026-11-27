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

  function applyVizState(state, options = {}) {
    desiredVizState = state;
    desiredVizOptions = options;
    const viz = getVisualizer();
    if (viz) {
      viz.setState(state, options);
    }
  }

  // Notificación cuando el módulo visualizador 3D esté listo
  window.onVisualizerReady = function(viz) {
    visualizerInstance = viz;
    console.log("[Akai app.js] Visualizador 3D conectado exitosamente.");
    if (isDeepFocusActive && typeof viz.setDeepFocusMode === 'function') {
      viz.setDeepFocusMode(true);
    }
    if (desiredVizState && desiredVizState !== 'STANDBY') {
      viz.setState(desiredVizState, desiredVizOptions);
    }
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
  };

  // Estado: Escuchando (Transición fluida a rojo activo)
  window.setListening = function() {
    applyVizState('LISTENING');

    const title = getStatusTitle();
    if (title) {
      title.textContent = 'ESCUCHANDO...';
      title.className = 'status-listening';
    }

    const orbText = getStatusOrbText();
    if (orbText) orbText.textContent = '';
  };

  // Estado: Streaming reactivo en vivo (Tools, PowerShell, Everything)
  window.setStreamingStatus = function(label) {
    applyVizState('THINKING');

    const title = getStatusTitle();
    if (title) {
      title.textContent = truncateTitleText(label || 'PENSANDO...');
      title.className = 'status-thinking';
    }
  };

  // Estado: Procesando general
  window.setProcessing = function(text = 'PROCESANDO...') {
    applyVizState('THINKING');

    const title = getStatusTitle();
    if (title) {
      title.textContent = truncateTitleText(text || 'PROCESANDO...');
      title.className = 'status-thinking';
    }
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
  };

  // Estado: Recuperación silenciosa (#D60B0B feedback)
  window.setRecoveryStatus = function(label = '[Restableciendo núcleo...]') {
    const title = getStatusTitle();
    if (title) {
      title.textContent = label;
      title.className = 'status-thinking';
    }
  };

  // Reproducir Voz Sintetizada de Akai y alimentar el visualizador (Dual-Track: ack o final)
  window.playAkaiVoice = function(b64Audio, textoOrbe = '', moduloIzquierdo = null, esperaRespuesta = false, audioType = 'final') {
    const isAck = (audioType === 'ack');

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
        if (window.pywebview && window.pywebview.api && window.pywebview.api.on_tts_finished) {
          window.pywebview.api.on_tts_finished('ack');
        }
      } else {
        applyVizState(esperaRespuesta ? 'LISTENING' : 'WAITING');
        if (window.pywebview && window.pywebview.api && window.pywebview.api.on_tts_finished) {
          window.pywebview.api.on_tts_finished(audioType);
        }
      }
    }
  };

  // Detener audio (Barge-In) blindado en ambos canales
  window.stopAkaiVoice = function() {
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
    } else {
      applyVizState(desiredVizState, desiredVizOptions);
    }
  };

  // Animación de Colapso hacia la barra de tareas
  window.collapseToTaskbar = function() {
    if (isCollapsing) return;
    isCollapsing = true;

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
  document.addEventListener('DOMContentLoaded', function() {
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

  // Atajo de teclado físico: Escape cierra la aplicación de emergencia
  window.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.close_all) {
        window.pywebview.api.close_all();
      }
    }
  });

})();
