// ==========================================================================
// AKAI OS ASSISTANT — CONTROLADOR DE LA VENTANA GRANDE (expanded.js)
// Spec 008: Arrastre Win32, Redimensionamiento, Colapso y Markdown
// ==========================================================================

(function() {
  const expandedWindow = document.getElementById('expanded-window');
  const expandedScrollArea = document.getElementById('expanded-scroll-area');
  const expandedContent = document.getElementById('expanded-content');
  const btnCollapse = document.getElementById('btn-collapse');
  const dragHandle = document.getElementById('drag-handle');
  const resizeHandles = document.querySelectorAll('.resize-handle');

  // Desvanecimiento inteligente de scroll (Smart Scroll Masking)
  function updateScrollMask() {
    if (!expandedScrollArea) return;
    const scrollTop = expandedScrollArea.scrollTop;
    const scrollHeight = expandedScrollArea.scrollHeight;
    const clientHeight = expandedScrollArea.clientHeight;

    // Si el contenido cabe completamente sin scroll
    if (scrollHeight <= clientHeight + 4) {
      expandedScrollArea.className = 'custom-scroll mask-none';
      return;
    }

    const isAtTop = scrollTop <= 4;
    const isAtBottom = (scrollTop + clientHeight) >= (scrollHeight - 6);

    if (isAtTop) {
      // Full arriba: nítido arriba, fade-out abajo
      expandedScrollArea.className = 'custom-scroll mask-bottom';
    } else if (isAtBottom) {
      // Full abajo: fade-out arriba, nítido abajo
      expandedScrollArea.className = 'custom-scroll mask-top';
    } else {
      // En medio: fade-out en ambos lados
      expandedScrollArea.className = 'custom-scroll mask-both';
    }
  }

  // Actualizar contenido en caliente (RF-19)
  window.updateExpandedContent = function(htmlContent) {
    if (!expandedContent) return;
    if (htmlContent && htmlContent.trim()) {
      expandedContent.innerHTML = htmlContent;
    }
    if (expandedScrollArea) {
      expandedScrollArea.scrollTop = 0;
    }
    requestAnimationFrame(updateScrollMask);
  };

  // Animaciones de ciclo de vida (RF-30)
  window.collapseToTaskbar = function() {
    if (expandedWindow) {
      expandedWindow.classList.remove('window-collapsing');
      void expandedWindow.offsetWidth;
      expandedWindow.classList.add('window-collapsing');
    }
  };

  window.emergeFromTaskbar = function() {
    if (expandedWindow) {
      expandedWindow.classList.remove('window-collapsing');
      void expandedWindow.offsetWidth;
    }
  };

  // Sincronización del Modo Deep Focus en Ventana Grande (Spec 014)
  window.setDeepFocus = function(enabled) {
    if (expandedWindow) {
      if (enabled) {
        expandedWindow.classList.add('dock-deep-focus');
      } else {
        expandedWindow.classList.remove('dock-deep-focus');
      }
    }
  };

  // 1. Arrastre nativo Win32 exclusivo desde el tirador de tres puntos (RF-15)
  if (dragHandle) {
    dragHandle.addEventListener('mousedown', function(e) {
      // Solo botón izquierdo del ratón
      if (e.button !== 0) return;
      e.preventDefault();
      if (window.pywebview && window.pywebview.api && window.pywebview.api.start_drag_expanded) {
        window.pywebview.api.start_drag_expanded();
      }
    });
  }

  // 2. Redimensionamiento nativo Win32 por los 8 bordes y esquinas perimetrales (RF-16)
  resizeHandles.forEach(function(handle) {
    handle.addEventListener('mousedown', function(e) {
      if (e.button !== 0) return;
      e.preventDefault();
      const dir = handle.getAttribute('data-dir');
      if (dir && window.pywebview && window.pywebview.api && window.pywebview.api.start_resize_expanded) {
        window.pywebview.api.start_resize_expanded(dir);
      }
    });
  });

  // 2b. Delegación de clics en enlaces y archivos en Ventana Grande
  if (expandedContent) {
    expandedContent.addEventListener('click', function(e) {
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

  // 3. Botón de colapso a Dock Compacto (RF-17)
  if (btnCollapse) {
    btnCollapse.addEventListener('click', function(e) {
      e.preventDefault();
      if (window.pywebview && window.pywebview.api && window.pywebview.api.collapse_to_dock) {
        window.pywebview.api.collapse_to_dock();
      }
    });
  }

  // 4. Cierre de emergencia global con tecla Escape (RF-31)
  window.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.close_all) {
        window.pywebview.api.close_all();
      }
    }
  });

  // 5. Escuchar eventos de scroll y resize para el desvanecimiento dinámico
  if (expandedScrollArea) {
    expandedScrollArea.addEventListener('scroll', updateScrollMask, { passive: true });
  }
  window.addEventListener('resize', updateScrollMask);
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', updateScrollMask);
  } else {
    updateScrollMask();
  }

  console.log("[Akai expanded.js] Controlador de ventana grande inicializado.");
})();
