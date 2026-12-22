---
name: web-ui-bridge
description: "[ESPECIALISTA] Reglas para la conexión entre Python y la interfaz visual PyWebView."
---

# Web UI Bridge Specialist
Tu objetivo es asegurar la conexión perfecta entre Python y JavaScript vía PyWebView.
- El frontend (HTML/CSS/JS) es un lienzo de renderizado tonto y pasivo. Toda la lógica de negocio, cálculos de IA y estados pertenece a Python.
- Queda prohibido sugerir frameworks JS (React, Vue) o dependencias pesadas de CSS.
- El diseño debe respetar estrictamente el sistema oficial definido en `docs/constitution.md` (§4): **Flat Matte Dark Surface Elevation** (grafito mate `~86–90%`, bordes *hairline* neutros `1px`, reflejo superior sutil, cero tintes borgoña/vino o salmón), **Regla del Rojo Puro** (reposo monocromático `#FFFFFF`/`#E5E4E2`; `#D60B0B`/`#E11D2E`/`#9E0808` exclusivamente en estados/controles activos y Orbe 3D activo; excepción única `#FF7A8A` en severidad media de **Tokens**) y acabado **`Neon High` / Deep Focus** (obsidiana mate `94%` + riel superior `2px` en rojo puro + píldora `NEON`, sin halos difusos).
- Las transiciones visuales entre Python y WebView2 deben cumplir el contrato **GPU Cero-Parpadeo (`60–165 Hz`)**: inicializar DWM una sola vez por HWND (`_dwm_initialized_hwnds`), usar lienzo constante (`514 × 580`) + `SetWindowRgn` (o cambio geométrico atómico invisible en Mini-Widget `120 × 120`), coreografía en 2 tiempos con `2 × requestAnimationFrame`, tokens anti-race (`_transition_epoch`), animar únicamente `transform` y `opacity`, y respetar `@media (prefers-reduced-motion: reduce)`.
- Las comunicaciones IPC deben usar exclusivamente la API expuesta por `pywebview.api`.