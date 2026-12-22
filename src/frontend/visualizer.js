import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { createNoise3D } from 'simplex-noise';

class AkaiVisualizer {
  constructor(containerId) {
    this.container = document.getElementById(containerId);
    if (!this.container) {
      console.warn(`[AkaiVisualizer] Contenedor #${containerId} no encontrado.`);
      return;
    }

    this.width = this.container.clientWidth || 210;
    this.height = this.container.clientHeight || 210;

    this.state = 'STANDBY'; // 'STANDBY', 'WAITING', 'LISTENING', 'THINKING', 'SPEAKING'
    this.nextStateAfterSpeaking = 'WAITING';
    this.isRunning = false;
    this.rafId = null;

    // Colores objetivo actuales e interpolados (Spec 029: Platino puro en reposo / Rojo puro en activos)
    // WAITING: Blanco y platino neutro (#FFFFFF -> #E5E4E2) en sRGB explícito (Three.js 0.160 ColorManagement)
    this.colorWaitingTop = new THREE.Color(0xffffff);
    this.colorWaitingBottom = new THREE.Color(0xe5e4e2);

    // LISTENING: Rojo carmesí vivo equilibrado (#FF6E72 -> #D6141A)
    this.colorListeningTop = new THREE.Color(0xff6e72);
    this.colorListeningBottom = new THREE.Color(0xd6141a);

    // THINKING: Rojo carmesí brillante saturado (#FF5258 -> #C40E14)
    this.colorThinkingTop = new THREE.Color(0xff5258);
    this.colorThinkingBottom = new THREE.Color(0xc40e14);

    // DEEP FOCUS: Carmesí intenso con corona luminosa (#FF474D -> #B30A10)
    this.isDeepFocus = false;
    this.colorDeepFocusTop = new THREE.Color(0xff474d);
    this.colorDeepFocusBottom = new THREE.Color(0xb30a10);

    // SPEAKING Base: Rojo carmesí dinámico vivo (#FF666A -> #CC1016)
    this.colorSpeakingTop = new THREE.Color(0xff666a);
    this.colorSpeakingBottom = new THREE.Color(0xcc1016);

    this.currentColorTop = this.colorWaitingTop.clone();
    this.currentColorBottom = this.colorWaitingBottom.clone();
    this.targetColorTop = this.colorWaitingTop.clone();
    this.targetColorBottom = this.colorWaitingBottom.clone();

    this.currentRotSpeed = 0.0025;
    this.targetRotSpeed = 0.0025;

    this.baseBloom = 0.55;
    this.targetBloom = 0.55;
    this.bloomPulseTimer = 0;

    // Web Audio bindings (Dual-Channel con Audio Ducking de 120 ms - Spec 018)
    this.audioCtx = null;
    this.analyser = null;
    this.dataArray = null;
    this.ackAudio = null;
    this.ackSourceNode = null;
    this.ackGainNode = null;
    this.isAckPlaying = false;
    this.finalAudio = null;
    this.finalSourceNode = null;
    this.finalGainNode = null;
    this.isFinalPlaying = false;
    this.audioElement = null; // Compatibilidad con referencias legacy
    this.duckingTimeout = null;
    this.audioInitialized = false;
    this.masterVoiceGainNode = null;
    this.voiceVolume = 1.0;
    this.isPreviewPlaying = false;
    this.previewReturnState = 'WAITING';
    this._previewCleanup = null;
    this.isReplayPlaying = false;
    this.replayReturnState = 'WAITING';
    this._replayCleanup = null;

    this.smoothedBass = 0;
    this.smoothedMid = 0;
    this.noiseTime = 0;

    this._vq = window.AkaiVisualizerQuality || null;
    this.qualityMode = this._vq ? this._vq.getConfiguredMode() : 'auto';
    this.effectiveQuality = 'high';
    this.qualityReason = 'gpu_unknown';
    this._sessionDegradedReason = null;
    this._detectedGpu = { profile: 'high', reason: 'gpu_unknown' };
    this._hadDeformation = false;
    this._colorsDirty = true;
    this._lastCrownActive = false;
    this._lastFrameTime = 0;
    this._stats = { framesRendered: 0, positionUploads: 0, colorUploads: 0, composerRenders: 0, directRenders: 0 };
    this._fpsMonitor = this._vq ? this._vq.createFpsMonitor({ onDegrade: (r) => this._handleAutoDegrade(r) }) : null;
    this.composer = null;
    this.renderPass = null;
    this.bloomPass = null;
    this.activeParticleCount = 1200;
    this.qualityProfile = this._vq ? this._vq.getProfile('high') : { useBloom: true, bloomScale: 1.0, normalDetail: 16, miniDetail: 6, maxDpr: 2, showParticles: true, particleCount: 1200, idleFpsCap: 0, speakingFpsCap: 0, pointsSizeNormal: 0.08, pointsSizeMini: 0.095 };

    this.initScene();
    this.initGeometry();
    this.initNoise();
    this.initParticles();
    this.initAudio();
    this._syncContainerVisualState();
    if (this._vq) this._vq.syncDomState(this.getQualityDiagnostics());

    console.log('[AkaiVisualizer] Inicializado en modo 3D WebGL.');
  }

  initScene() {
    this.scene = new THREE.Scene();
    this.scene.background = null;
    this.camera = new THREE.PerspectiveCamera(45, this.width / this.height, 0.1, 1000);
    this.camera.position.set(0, 0, 13.5);

    this.renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'high-performance' });
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.0;
    this.renderer.setClearColor(0x000000, 0);
    if (this.renderer.domElement) this.renderer.domElement.style.background = 'transparent';
    this.container.innerHTML = '';
    this.container.appendChild(this.renderer.domElement);

    const d = this._vq ? this._vq.detectGpuProfile(this.renderer.getContext()) : { profile: 'high', reason: 'gpu_unknown' };
    this._detectedGpu = d;
    if (this._vq) {
      const r = this._vq.resolveEffectiveProfile(this.qualityMode, d, this._sessionDegradedReason);
      this.qualityMode = r.mode; this.effectiveQuality = r.effectiveQuality; this.qualityReason = r.reason; this.qualityProfile = r.profile;
    }

    const dpr = Math.min(window.devicePixelRatio || 1, this.qualityProfile.maxDpr);
    // setPixelRatio DEBE llamarse antes de setSize en monitores HiDPI
    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(this.width, this.height);
    if (this.qualityProfile.useBloom) this._ensureBloomComposer(dpr);
  }

  _ensureBloomComposer(dpr) {
    if (this.composer) return true;
    try {
      const ratio = dpr || Math.min(window.devicePixelRatio || 1, this.qualityProfile.maxDpr);
      this.composer = new EffectComposer(this.renderer);
      this.composer.setPixelRatio(ratio);
      this.composer.setSize(this.width, this.height);
      this.renderPass = new RenderPass(this.scene, this.camera, null, new THREE.Color(0, 0, 0), 0);
      this.renderPass.clearAlpha = 0;
      this.composer.addPass(this.renderPass);
      this.bloomPass = new UnrealBloomPass(new THREE.Vector2(this.width, this.height), this.targetBloom, 0.4, 0.08);
      if (this.bloomPass.basic) this.bloomPass.basic.transparent = true;
      if (this.bloomPass.blendMaterial) {
        this.bloomPass.blendMaterial.blending = THREE.CustomBlending;
        this.bloomPass.blendMaterial.blendSrc = THREE.OneFactor;
        this.bloomPass.blendMaterial.blendDst = THREE.OneFactor;
        this.bloomPass.blendMaterial.blendSrcAlpha = THREE.OneFactor;
        this.bloomPass.blendMaterial.blendDstAlpha = THREE.OneFactor;
        this.bloomPass.blendMaterial.fragmentShader = `
          uniform float opacity;
          uniform sampler2D tDiffuse;
          varying vec2 vUv;
          void main() {
              vec4 texel = texture2D( tDiffuse, vUv );
              float bloomAlpha = clamp(max(texel.r, max(texel.g, texel.b)), 0.0, 1.0);
              gl_FragColor = vec4( texel.rgb, bloomAlpha );
          }
        `;
        this.bloomPass.blendMaterial.transparent = true;
        this.bloomPass.blendMaterial.needsUpdate = true;
      }
      this.composer.addPass(this.bloomPass);
      this._applyComposerSize(ratio);
      return true;
    } catch (err) {
      console.warn('[AkaiVisualizer] Fallback a render directo sin Bloom:', err);
      this.composer = null;
      this.renderPass = null;
      this.bloomPass = null;
      return false;
    }
  }

  _applyComposerSize(dpr) {
    if (!this.composer) return;
    this.composer.setPixelRatio(dpr);
    this.composer.setSize(this.width, this.height);
    if (this.bloomPass) {
      const bs = this.qualityProfile.bloomScale || 1.0;
      this.bloomPass.setSize(
        Math.max(16, Math.round(this.width * dpr * bs)),
        Math.max(16, Math.round(this.height * dpr * bs))
      );
    }
  }

  initGeometry() {
    this.baseRadius = 4;
    this.baseDetail = this.isMini ? this.qualityProfile.miniDetail : this.qualityProfile.normalDetail;
    this.geometry = new THREE.IcosahedronGeometry(this.baseRadius, this.baseDetail);

    this.originalPositions = this.geometry.attributes.position.array.slice();
    this.vertexCount = this.geometry.attributes.position.count;

    this.colorAttributeArray = new Float32Array(this.vertexCount * 3);
    this.geometry.setAttribute('color', new THREE.BufferAttribute(this.colorAttributeArray, 3));

    this.visualizerGroup = new THREE.Group();

    this.coreMaterial = new THREE.MeshBasicMaterial({ color: 0x0c0c0e, transparent: true, opacity: 0.88, depthWrite: true, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 });
    this.coreMesh = new THREE.Mesh(this.geometry, this.coreMaterial);
    this.visualizerGroup.add(this.coreMesh);
    this.wireframeMaterial = new THREE.MeshBasicMaterial({ wireframe: true, vertexColors: true, transparent: true, opacity: 0.95 });
    this.wireframeMesh = new THREE.Mesh(this.geometry, this.wireframeMaterial);
    this.visualizerGroup.add(this.wireframeMesh);
    this.pointsMaterial = new THREE.PointsMaterial({ size: this.isMini ? this.qualityProfile.pointsSizeMini : this.qualityProfile.pointsSizeNormal, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending });
    this.pointsMesh = new THREE.Points(this.geometry, this.pointsMaterial);
    this.visualizerGroup.add(this.pointsMesh);

    this.scene.add(this.visualizerGroup);
  }

  initParticles() {
    this.particleCount = 1200;
    this.particleGeometry = new THREE.BufferGeometry();
    this.particlePositions = new Float32Array(this.particleCount * 3);
    this.particleColors = new Float32Array(this.particleCount * 3);
    this.particleNormalizedY = new Float32Array(this.particleCount);
    this.particleSparkle = new Float32Array(this.particleCount);

    for (let i = 0; i < this.particleCount; i++) {
      const i3 = i * 3;
      const u = Math.random();
      const v = Math.random();
      const theta = u * 2.0 * Math.PI;
      const phi = Math.acos(2.0 * v - 1.0);
      const r = 4.5 + Math.random() * 2.0;

      const sinPhi = Math.sin(phi);
      const px = r * sinPhi * Math.cos(theta);
      const py = r * Math.cos(phi);
      const pz = r * sinPhi * Math.sin(theta);

      this.particlePositions[i3] = px;
      this.particlePositions[i3 + 1] = py;
      this.particlePositions[i3 + 2] = pz;

      this.particleNormalizedY[i] = THREE.MathUtils.clamp((py / r + 1.0) * 0.5, 0, 1);
      this.particleSparkle[i] = 0.7 + Math.random() * 0.5;
    }

    this.particleGeometry.setAttribute('position', new THREE.BufferAttribute(this.particlePositions, 3));
    this.particleGeometry.setAttribute('color', new THREE.BufferAttribute(this.particleColors, 3));

    this.particleMaterial = new THREE.PointsMaterial({ size: 0.045, vertexColors: true, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending });

    this.ambientParticles = new THREE.Points(this.particleGeometry, this.particleMaterial);
    this.activeParticleCount = Math.min(this.particleCount, this.qualityProfile.particleCount || this.particleCount);
    this.particleGeometry.setDrawRange(0, this.activeParticleCount);
    this.ambientParticles.visible = !this.isMini && !!this.qualityProfile.showParticles;
    this.scene.add(this.ambientParticles);

    this.updateParticleColors();
  }

  initNoise() {
    this.noise3D = createNoise3D();
    this.clock = new THREE.Clock();
    this.tempColor = new THREE.Color();
  }

  initAudio() {
    if (this.audioInitialized) return;
    try {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      this.audioCtx = new AudioContextClass();
      this.analyser = this.audioCtx.createAnalyser();
      this.analyser.fftSize = 512;
      this.analyser.smoothingTimeConstant = 0.8;
      this.dataArray = new Uint8Array(this.analyser.frequencyBinCount);

      // Ganancia maestra exclusiva para voz de Akai (post-analyser / pre-fader para reactividad constante - Spec 024)
      this.masterVoiceGainNode = this.audioCtx.createGain();
      this.masterVoiceGainNode.gain.setValueAtTime(
        this._linearToPerceptualGain(this.voiceVolume),
        this.audioCtx.currentTime
      );
      this.masterVoiceGainNode.connect(this.audioCtx.destination);

      // Canal 1: Instant ACK (RAM Banco)
      this.ackAudio = document.getElementById('akai-ack-audio');
      if (!this.ackAudio) {
        this.ackAudio = new Audio();
        this.ackAudio.id = 'akai-ack-audio';
        this.ackAudio.crossOrigin = 'anonymous';
        document.body.appendChild(this.ackAudio);
      }
      this.ackSourceNode = this.audioCtx.createMediaElementSource(this.ackAudio);
      this.ackGainNode = this.audioCtx.createGain();
      this.ackGainNode.gain.setValueAtTime(1.0, this.audioCtx.currentTime);
      this.ackSourceNode.connect(this.ackGainNode);
      this.ackGainNode.connect(this.analyser);
      this.ackGainNode.connect(this.masterVoiceGainNode);

      // Canal 2: Final Speech (Deep Brain / Fast Path)
      this.finalAudio = document.getElementById('akai-final-audio') || document.getElementById('akai-voice-audio');
      if (!this.finalAudio) {
        this.finalAudio = new Audio();
        this.finalAudio.id = 'akai-final-audio';
        this.finalAudio.crossOrigin = 'anonymous';
        document.body.appendChild(this.finalAudio);
      }
      this.audioElement = this.finalAudio; // Compatibilidad legacy
      this.finalSourceNode = this.audioCtx.createMediaElementSource(this.finalAudio);
      this.finalGainNode = this.audioCtx.createGain();
      this.finalGainNode.gain.setValueAtTime(1.0, this.audioCtx.currentTime);
      this.finalSourceNode.connect(this.finalGainNode);
      this.finalGainNode.connect(this.analyser);
      this.finalGainNode.connect(this.masterVoiceGainNode);

      this.audioInitialized = true;
    } catch (e) {
      console.warn('[AkaiVisualizer] Error inicializando Web Audio API dual-channel:', e);
    }
  }

  getAudioFrequencies() {
    if (!this.analyser || !this.dataArray || this.state !== 'SPEAKING' || this.voiceVolume <= 0) {
      return { bass: 0, mid: 0 };
    }

    this.analyser.getByteFrequencyData(this.dataArray);

    let bassSum = 0;
    const bassCount = 20;
    for (let i = 0; i < bassCount; i++) {
      bassSum += this.dataArray[i];
    }
    let bass = bassSum / (bassCount * 255);

    let midSum = 0;
    const midStart = 20;
    const midEnd = 120;
    const midCount = midEnd - midStart;
    for (let i = midStart; i < midEnd; i++) {
      midSum += this.dataArray[i];
    }
    let mid = midSum / (midCount * 255);

    // Puerta de ruido
    const bassGate = 0.04;
    const midGate = 0.03;
    bass = bass > bassGate ? (bass - bassGate) / (1 - bassGate) : 0;
    mid = mid > midGate ? (mid - midGate) / (1 - midGate) : 0;

    bass = Math.pow(bass, 1.25);
    mid = Math.pow(mid, 1.15);

    return { bass, mid };
  }

  setState(newState, options = {}) {
    this.state = newState;
    this._syncContainerVisualState();

    if (newState === 'STANDBY') {
      this.stopAnimation();
      return;
    }

    if (!this.isRunning) {
      this.startAnimation();
    }

    if (newState === 'WAITING') {
      this.targetColorTop.copy(this.colorWaitingTop);
      this.targetColorBottom.copy(this.colorWaitingBottom);
      this.targetRotSpeed = 0.0025;
      this.targetBloom = 0.55;
    } else if (newState === 'LISTENING') {
      this.targetColorTop.copy(this.colorListeningTop);
      this.targetColorBottom.copy(this.colorListeningBottom);
      this.targetRotSpeed = 0.0035;
      this.targetBloom = 0.80;
    } else if (newState === 'THINKING') {
      this.targetColorTop.copy(this.colorThinkingTop);
      this.targetColorBottom.copy(this.colorThinkingBottom);
      this.targetRotSpeed = 0.0030;
      this.targetBloom = this.isDeepFocus ? 0.92 : 0.75;
    } else if (newState === 'SPEAKING') {
      this.targetColorTop.copy(this.colorSpeakingTop);
      this.targetColorBottom.copy(this.colorSpeakingBottom);
      this.targetRotSpeed = 0.0040;
      this.targetBloom = 0.70;
      if (options.espera_respuesta !== undefined) {
        this.nextStateAfterSpeaking = options.espera_respuesta ? 'LISTENING' : 'WAITING';
      }
    }
  }

  updateParticleColors() {
    const colors = this.particleGeometry.attributes.color.array;
    const count = this.activeParticleCount || this.particleCount;
    for (let i = 0; i < count; i++) {
      const i3 = i * 3;
      const normY = this.particleNormalizedY[i];
      this.tempColor.lerpColors(this.currentColorBottom, this.currentColorTop, normY);
      const spk = this.particleSparkle[i];
      colors[i3] = this.tempColor.r * spk;
      colors[i3 + 1] = this.tempColor.g * spk;
      colors[i3 + 2] = this.tempColor.b * spk;
    }
    this.particleGeometry.attributes.color.needsUpdate = true;
  }

  startAnimation() {
    if (this.isRunning) return;
    this.isRunning = true;
    this._lastFrameTime = 0;
    this.clock.start();
    const loop = (now) => {
      if (!this.isRunning) return;
      const cap = this.state === 'SPEAKING' ? this.qualityProfile.speakingFpsCap : this.qualityProfile.idleFpsCap;
      if (cap > 0 && this._lastFrameTime > 0 && (now - this._lastFrameTime) < (1000 / cap - 1)) {
        this.rafId = requestAnimationFrame(loop);
        return;
      }
      const rawDtMs = this._lastFrameTime > 0 ? (now - this._lastFrameTime) : 0;
      this._lastFrameTime = now;
      if (this._fpsMonitor && this.qualityMode === 'auto' && this.effectiveQuality === 'high' && !document.hidden && rawDtMs > 0) {
        this._fpsMonitor.recordFrame(rawDtMs);
      }
      this.renderFrame();
      this.rafId = requestAnimationFrame(loop);
    };
    this.rafId = requestAnimationFrame(loop);
  }

  stopAnimation() {
    this.isRunning = false;
    if (this.rafId) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    this.resetSpherePositions();
    this.renderer.clear();
  }

  resetSpherePositions() {
    const positions = this.geometry.attributes.position.array;
    for (let i = 0; i < positions.length; i++) {
      positions[i] = this.originalPositions[i];
    }
    this.geometry.attributes.position.needsUpdate = true;
    this._hadDeformation = false;
  }

  renderFrame() {
    const delta = Math.min(this.clock.getDelta(), 0.1);
    const pTopR = this.currentColorTop.r, pTopG = this.currentColorTop.g, pTopB = this.currentColorTop.b;
    const pBotR = this.currentColorBottom.r, pBotG = this.currentColorBottom.g, pBotB = this.currentColorBottom.b;

    this.currentColorTop.lerp(this.targetColorTop, 0.08);
    this.currentColorBottom.lerp(this.targetColorBottom, 0.08);
    this.currentRotSpeed = THREE.MathUtils.lerp(this.currentRotSpeed, this.targetRotSpeed, 0.08);

    const colorDelta = Math.abs(this.currentColorTop.r - pTopR) + Math.abs(this.currentColorTop.g - pTopG) + Math.abs(this.currentColorTop.b - pTopB)
      + Math.abs(this.currentColorBottom.r - pBotR) + Math.abs(this.currentColorBottom.g - pBotG) + Math.abs(this.currentColorBottom.b - pBotB);
    let colorMoved = colorDelta >= 0.0008;
    if (!colorMoved && colorDelta > 0) {
      this.currentColorTop.copy(this.targetColorTop);
      this.currentColorBottom.copy(this.targetColorBottom);
      colorMoved = true;
    }

    const freqs = this.getAudioFrequencies();
    this.smoothedBass = THREE.MathUtils.lerp(this.smoothedBass, freqs.bass, 0.14);
    this.smoothedMid = THREE.MathUtils.lerp(this.smoothedMid, freqs.mid, 0.14);
    if (this.smoothedBass < 0.001) this.smoothedBass = 0;
    if (this.smoothedMid < 0.001) this.smoothedMid = 0;
    this.noiseTime += (0.2 + this.smoothedMid * 1.5) * delta;

    if (this.state === 'THINKING') {
      this.bloomPulseTimer += delta * 4;
      const basePulse = this.isDeepFocus ? 0.92 : 0.75;
      const ampPulse = this.isDeepFocus ? 0.12 : 0.20;
      if (this.bloomPass) this.bloomPass.strength = basePulse + Math.sin(this.bloomPulseTimer) * ampPulse;
    } else if (this.state === 'SPEAKING') {
      const speechIntensity = THREE.MathUtils.clamp(this.smoothedBass * 1.6 + this.smoothedMid * 0.6, 0, 1);
      if (this.isDeepFocus) {
        this.targetColorTop.setRGB(1.0, (71 + speechIntensity * 28) / 255, (77 + speechIntensity * 24) / 255, THREE.SRGBColorSpace);
        this.targetColorBottom.setHex(0xb30a10);
        if (this.bloomPass) this.bloomPass.strength = 0.88 + this.smoothedBass * 0.35;
      } else {
        this.targetColorTop.setRGB(1.0, (92 + speechIntensity * 30) / 255, (96 + speechIntensity * 26) / 255, THREE.SRGBColorSpace);
        this.targetColorBottom.setHex(0xcc1016);
        if (this.bloomPass) this.bloomPass.strength = 0.70 + this.smoothedBass * 0.40;
      }
    } else if (this.bloomPass) {
      this.bloomPass.strength = THREE.MathUtils.lerp(this.bloomPass.strength, this.targetBloom, 0.08);
    }

    const noiseAmplitude = (this.state === 'SPEAKING') ? (this.smoothedBass * 0.38) : 0;
    const audioActivity = (this.state === 'SPEAKING') ? THREE.MathUtils.clamp(this.smoothedBass * 2.2, 0, 1) : 0;
    const crownActive = (this.state !== 'WAITING' && this.state !== 'STANDBY');
    const needDeform = (noiseAmplitude > 0) || this._hadDeformation;
    const needColor = this._colorsDirty || colorMoved || (audioActivity > 0) || (crownActive !== this._lastCrownActive) || this._hadDeformation;

    if (needDeform || needColor) {
      const positions = this.geometry.attributes.position.array;
      const colors = this.geometry.attributes.color.array;
      for (let i = 0; i < this.vertexCount; i++) {
        const i3 = i * 3;
        const ox = this.originalPositions[i3], oy = this.originalPositions[i3 + 1], oz = this.originalPositions[i3 + 2];
        const ux = ox * 0.25, uy = oy * 0.25, uz = oz * 0.25;
        let n = 0;
        if (noiseAmplitude > 0) n = this.noise3D(ux * 1.15, uy * 1.15, uz * 1.15 + this.noiseTime);
        if (needDeform) {
          const scale = 1.0 + n * noiseAmplitude;
          positions[i3] = ox * scale;
          positions[i3 + 1] = oy * scale;
          positions[i3 + 2] = oz * scale;
        }
        if (needColor) {
          const valorY = THREE.MathUtils.clamp((uy + 1.0) * 0.5, 0, 1);
          this.tempColor.lerpColors(this.currentColorBottom, this.currentColorTop, valorY);
          const dynamicBloom = THREE.MathUtils.lerp(0.85, 1.25, (n + 1.0) * 0.5) + this.smoothedBass * 0.15;
          const crownLift = crownActive ? Math.pow(valorY, 3.0) * 0.16 : 0;
          const brightness = THREE.MathUtils.lerp(1.0, dynamicBloom, audioActivity) + crownLift;
          colors[i3] = this.tempColor.r * brightness;
          colors[i3 + 1] = this.tempColor.g * brightness;
          colors[i3 + 2] = this.tempColor.b * brightness;
        }
      }
      if (needDeform) {
        this.geometry.attributes.position.needsUpdate = true;
        this._stats.positionUploads += 1;
      }
      if (needColor) {
        this.geometry.attributes.color.needsUpdate = true;
        this._stats.colorUploads += 1;
        if (this.ambientParticles && this.ambientParticles.visible) this.updateParticleColors();
      }
    }
    this._hadDeformation = noiseAmplitude > 0;
    this._colorsDirty = false;
    this._lastCrownActive = crownActive;

    const rotScale = Math.min(delta * 60, 3.0);
    this.visualizerGroup.rotation.y += this.currentRotSpeed * rotScale;
    if (this.ambientParticles && this.ambientParticles.visible) {
      this.ambientParticles.rotation.y -= 0.0012 * rotScale;
      this.ambientParticles.rotation.x += 0.0006 * rotScale;
    }

    if (this.qualityProfile.useBloom && this.composer) {
      this.composer.render();
      this._stats.composerRenders += 1;
    } else {
      this.renderer.render(this.scene, this.camera);
      this._stats.directRenders += 1;
    }
    this._stats.framesRendered += 1;
  }

  _b64ToObjectUrl(b64Audio) {
    if (!b64Audio || typeof b64Audio !== 'string') {
      throw new Error('Base64 audio vacío o inválido');
    }
    const byteCharacters = atob(b64Audio);
    const byteNumbers = new Array(byteCharacters.length);
    for (let i = 0; i < byteCharacters.length; i++) {
      byteNumbers[i] = byteCharacters.charCodeAt(i);
    }
    const byteArray = new Uint8Array(byteNumbers);
    const blob = new Blob([byteArray], { type: 'audio/mp3' });
    return URL.createObjectURL(blob);
  }

  playBase64Audio(b64Audio, onFinished, esperaRespuesta = false, audioType = 'final') {
    this.initAudio();
    if (this.isPreviewPlaying || this._previewCleanup) {
      this.stopPreviewAudio(false);
    }
    if (this.isReplayPlaying || this._replayCleanup) {
      this.stopReplayAudio(false);
    }
    if (!this.finalAudio && !this.audioElement) {
      if (onFinished) onFinished();
      return;
    }

    try {
      if (this.audioCtx && this.audioCtx.state === 'suspended') {
        this.audioCtx.resume().catch(() => {});
      }

      if (audioType === 'ack') {
        this._playAckAudio(b64Audio, onFinished);
      } else {
        // audioType === 'final'
        if (this.isAckPlaying && this.ackAudio && !this.ackAudio.paused) {
          // Curva de desvanecimiento suave (Audio Ducking) de 120 ms (RF-21, RF-22)
          console.log('[AkaiVisualizer] Audio Ducking activado: atenuando acuse en 120 ms para iniciar respuesta final...');
          if (this.duckingTimeout) {
            clearTimeout(this.duckingTimeout);
            this.duckingTimeout = null;
          }

          if (this.ackGainNode && this.audioCtx) {
            const now = this.audioCtx.currentTime;
            this.ackGainNode.gain.setValueAtTime(this.ackGainNode.gain.value, now);
            this.ackGainNode.gain.linearRampToValueAtTime(0.001, now + 0.120);
          }

          this.duckingTimeout = setTimeout(() => {
            this.duckingTimeout = null;
            try {
              if (this.ackAudio) {
                this.ackAudio.pause();
                this.ackAudio.currentTime = 0;
              }
            } catch (_) {}
            this.isAckPlaying = false;
            if (this.ackGainNode && this.audioCtx) {
              this.ackGainNode.gain.setValueAtTime(1.0, this.audioCtx.currentTime);
            }
            this._playFinalAudio(b64Audio, onFinished, esperaRespuesta);
          }, 120);
        } else {
          this._playFinalAudio(b64Audio, onFinished, esperaRespuesta);
        }
      }
    } catch (e) {
      console.error('[AkaiVisualizer] Error procesando audio Base64:', e);
      if (onFinished) onFinished();
    }
  }

  _playAckAudio(b64Audio, onFinished) {
    try {
      const objectUrl = this._b64ToObjectUrl(b64Audio);

      if (this.ackGainNode && this.audioCtx) {
        this.ackGainNode.gain.setValueAtTime(1.0, this.audioCtx.currentTime);
      }

      this.ackAudio.src = objectUrl;
      this.isAckPlaying = true;

      let finished = false;
      const finishHandler = () => {
        if (finished) return;
        finished = true;
        this.isAckPlaying = false;
        this.ackAudio.removeEventListener('ended', finishHandler);
        this.ackAudio.removeEventListener('error', errorHandler);
        URL.revokeObjectURL(objectUrl);
        if (onFinished) onFinished();
      };

      const errorHandler = (err) => {
        console.warn('[AkaiVisualizer] Error en reproducción de acuse:', err);
        finishHandler();
      };

      this.ackAudio.addEventListener('ended', finishHandler);
      this.ackAudio.addEventListener('error', errorHandler);

      this.setState('SPEAKING', { espera_respuesta: false });
      const playPromise = this.ackAudio.play();
      if (playPromise !== undefined) {
        playPromise.catch(e => {
          console.warn('[AkaiVisualizer] Ack play() fue rechazado:', e);
          finishHandler();
        });
      }
    } catch (e) {
      console.error('[AkaiVisualizer] Error decodificando audio de acuse:', e);
      this.isAckPlaying = false;
      if (onFinished) onFinished();
    }
  }

  _playFinalAudio(b64Audio, onFinished, esperaRespuesta = false) {
    try {
      const objectUrl = this._b64ToObjectUrl(b64Audio);

      const targetAudio = this.finalAudio || this.audioElement;
      if (this.finalGainNode && this.audioCtx) {
        this.finalGainNode.gain.setValueAtTime(1.0, this.audioCtx.currentTime);
      }

      targetAudio.src = objectUrl;
      this.isFinalPlaying = true;

      let finished = false;
      const finishHandler = () => {
        if (finished) return;
        finished = true;
        this.isFinalPlaying = false;
        targetAudio.removeEventListener('ended', finishHandler);
        targetAudio.removeEventListener('error', errorHandler);
        URL.revokeObjectURL(objectUrl);
        this.setState(this.nextStateAfterSpeaking);
        if (onFinished) onFinished();
      };

      const errorHandler = (err) => {
        console.warn('[AkaiVisualizer] Error en elemento de audio final:', err);
        finishHandler();
      };

      targetAudio.addEventListener('ended', finishHandler);
      targetAudio.addEventListener('error', errorHandler);

      this.setState('SPEAKING', { espera_respuesta: esperaRespuesta });
      const playPromise = targetAudio.play();
      if (playPromise !== undefined) {
        playPromise.catch(e => {
          console.warn('[AkaiVisualizer] Final audio play() fue rechazado:', e);
          finishHandler();
        });
      }
    } catch (e) {
      console.error('[AkaiVisualizer] Error decodificando audio final:', e);
      this.isFinalPlaying = false;
      if (onFinished) onFinished();
    }
  }

  _linearToPerceptualGain(v) {
    const num = Number(v);
    if (!Number.isFinite(num)) return 1.0;
    const clamped = Math.max(0, Math.min(1, num));
    return clamped * clamped;
  }

  setVoiceVolume(volume) {
    const num = Number(volume);
    const clamped = Number.isFinite(num) ? Math.max(0, Math.min(1, num)) : 1.0;
    this.voiceVolume = clamped;
    const perceptualGain = this._linearToPerceptualGain(clamped);

    if (this.masterVoiceGainNode && this.audioCtx) {
      const now = this.audioCtx.currentTime;
      const gainParam = this.masterVoiceGainNode.gain;
      try {
        if (typeof gainParam.cancelScheduledValues === 'function') {
          gainParam.cancelScheduledValues(now);
        }
        if (this.audioCtx.state === 'running' && typeof gainParam.setTargetAtTime === 'function') {
          gainParam.setTargetAtTime(perceptualGain, now, 0.015);
        } else {
          gainParam.setValueAtTime(perceptualGain, now);
        }
      } catch (_) {
        try {
          gainParam.setValueAtTime(perceptualGain, now);
        } catch (__) {}
      }
    }

    if (clamped <= 0 && (this.isPreviewPlaying || this._previewCleanup)) {
      this.stopPreviewAudio(true);
    }
  }

  stopPreviewAudio(restoreState = true) {
    if (this._previewCleanup) {
      const cleanup = this._previewCleanup;
      this._previewCleanup = null;
      cleanup(restoreState);
      return;
    }
    const wasPreview = this.isPreviewPlaying;
    if (wasPreview && this.ackAudio && !this.ackAudio.paused) {
      try {
        this.ackAudio.pause();
        this.ackAudio.currentTime = 0;
      } catch (_) {}
    }
    this.isPreviewPlaying = false;
    if (wasPreview && restoreState && !this.isAckPlaying && !this.isFinalPlaying && !this.duckingTimeout) {
      const targetState = (this.previewReturnState && this.previewReturnState !== 'SPEAKING')
        ? this.previewReturnState
        : 'WAITING';
      this.setState(targetState);
    }
  }

  playVolumePreview(b64Audio) {
    if (
      !b64Audio ||
      this.isAckPlaying ||
      this.isFinalPlaying ||
      this.isReplayPlaying ||
      this.duckingTimeout ||
      this.voiceVolume <= 0 ||
      this.state === 'LISTENING' ||
      this.state === 'THINKING'
    ) {
      return;
    }

    this.initAudio();
    if (!this.ackAudio) {
      return;
    }

    try {
      if (this.audioCtx && this.audioCtx.state === 'suspended') {
        this.audioCtx.resume().catch(() => {});
      }

      if (this.isPreviewPlaying || this._previewCleanup) {
        this.stopPreviewAudio(false);
      } else {
        this.previewReturnState = (this.state && this.state !== 'SPEAKING') ? this.state : 'WAITING';
      }

      const objectUrl = this._b64ToObjectUrl(b64Audio);

      if (this.ackGainNode && this.audioCtx) {
        this.ackGainNode.gain.setValueAtTime(1.0, this.audioCtx.currentTime);
      }

      this.ackAudio.src = objectUrl;
      this.isPreviewPlaying = true;

      let cleaned = false;
      const cleanup = (restoreState = true) => {
        if (cleaned) return;
        cleaned = true;
        if (this._previewCleanup === cleanup) {
          this._previewCleanup = null;
        }
        this.isPreviewPlaying = false;
        this.ackAudio.removeEventListener('ended', onEnded);
        this.ackAudio.removeEventListener('error', onError);
        if (!this.ackAudio.paused) {
          try {
            this.ackAudio.pause();
            this.ackAudio.currentTime = 0;
          } catch (_) {}
        }
        try {
          URL.revokeObjectURL(objectUrl);
        } catch (_) {}
        if (restoreState && !this.isAckPlaying && !this.isFinalPlaying && !this.duckingTimeout) {
          const targetState = (this.previewReturnState && this.previewReturnState !== 'SPEAKING')
            ? this.previewReturnState
            : 'WAITING';
          this.setState(targetState);
        }
      };

      const onEnded = () => cleanup(true);
      const onError = () => cleanup(true);

      this._previewCleanup = cleanup;
      this.ackAudio.addEventListener('ended', onEnded);
      this.ackAudio.addEventListener('error', onError);

      this.setState('SPEAKING');
      const playPromise = this.ackAudio.play();
      if (playPromise !== undefined) {
        playPromise.catch(err => {
          console.warn('[AkaiVisualizer] Preview play() fue rechazado:', err);
          cleanup(true);
        });
      }
    } catch (e) {
      console.warn('[AkaiVisualizer] Error reproduciendo muestra de volumen:', e);
      this.isPreviewPlaying = false;
      if (!this.isAckPlaying && !this.isFinalPlaying && !this.duckingTimeout) {
        const targetState = (this.previewReturnState && this.previewReturnState !== 'SPEAKING')
          ? this.previewReturnState
          : 'WAITING';
        this.setState(targetState);
      }
    }
  }

  stopReplayAudio(restoreState = true) {
    if (this._replayCleanup) {
      const cleanup = this._replayCleanup;
      this._replayCleanup = null;
      cleanup(restoreState, false, true);
      return;
    }
    const wasReplay = this.isReplayPlaying;
    const targetAudio = this.finalAudio || this.audioElement;
    if (wasReplay && targetAudio && !targetAudio.paused) {
      try {
        targetAudio.pause();
        targetAudio.currentTime = 0;
      } catch (_) {}
    }
    this.isReplayPlaying = false;
    if (wasReplay && restoreState && !this.isAckPlaying && !this.isFinalPlaying && !this.duckingTimeout) {
      const targetState = (this.replayReturnState && this.replayReturnState !== 'SPEAKING')
        ? this.replayReturnState
        : 'WAITING';
      this.setState(targetState);
    }
  }

  playReplayAudio(b64Audio, onFinished) {
    if (
      !b64Audio ||
      this.isAckPlaying ||
      this.isFinalPlaying ||
      this.duckingTimeout
    ) {
      if (typeof onFinished === 'function') onFinished(false);
      return false;
    }

    this.initAudio();
    const targetAudio = this.finalAudio || this.audioElement;
    if (!targetAudio) {
      if (typeof onFinished === 'function') onFinished(false);
      return false;
    }

    try {
      if (this.audioCtx && this.audioCtx.state === 'suspended') {
        this.audioCtx.resume().catch(() => {});
      }

      const baseState = this.isPreviewPlaying ? this.previewReturnState : this.state;
      if (this.isPreviewPlaying || this._previewCleanup) {
        this.stopPreviewAudio(false);
      }
      if (this.isReplayPlaying || this._replayCleanup) {
        this.stopReplayAudio(false);
      } else {
        this.replayReturnState = (baseState && baseState !== 'SPEAKING') ? baseState : 'WAITING';
      }

      const objectUrl = this._b64ToObjectUrl(b64Audio);

      if (this.finalGainNode && this.audioCtx) {
        this.finalGainNode.gain.setValueAtTime(1.0, this.audioCtx.currentTime);
      }

      targetAudio.src = objectUrl;
      this.isReplayPlaying = true;

      let cleaned = false;
      const cleanup = (restoreState = true, notify = false, ok = true) => {
        if (cleaned) return;
        cleaned = true;
        if (this._replayCleanup === cleanup) {
          this._replayCleanup = null;
        }
        this.isReplayPlaying = false;
        targetAudio.removeEventListener('ended', onEnded);
        targetAudio.removeEventListener('error', onError);
        if (!targetAudio.paused) {
          try {
            targetAudio.pause();
            targetAudio.currentTime = 0;
          } catch (_) {}
        }
        try {
          URL.revokeObjectURL(objectUrl);
        } catch (_) {}
        if (restoreState && !this.isAckPlaying && !this.isFinalPlaying && !this.duckingTimeout) {
          const targetState = (this.replayReturnState && this.replayReturnState !== 'SPEAKING')
            ? this.replayReturnState
            : 'WAITING';
          this.setState(targetState);
        }
        if (notify && typeof onFinished === 'function') {
          onFinished(ok);
        }
      };

      const onEnded = () => cleanup(true, true, true);
      const onError = (err) => {
        console.warn('[AkaiVisualizer] Error reproduciendo replay:', err);
        cleanup(true, true, false);
      };

      this._replayCleanup = cleanup;
      targetAudio.addEventListener('ended', onEnded);
      targetAudio.addEventListener('error', onError);

      this.setState('SPEAKING', { espera_respuesta: false });
      const playPromise = targetAudio.play();
      if (playPromise !== undefined) {
        playPromise.catch(err => {
          console.warn('[AkaiVisualizer] Replay play() fue rechazado:', err);
          cleanup(true, true, false);
        });
      }
      return true;
    } catch (e) {
      console.warn('[AkaiVisualizer] Error decodificando audio de replay:', e);
      this.isReplayPlaying = false;
      if (!this.isAckPlaying && !this.isFinalPlaying && !this.duckingTimeout) {
        const targetState = (this.replayReturnState && this.replayReturnState !== 'SPEAKING')
          ? this.replayReturnState
          : 'WAITING';
        this.setState(targetState);
      }
      if (typeof onFinished === 'function') onFinished(false);
      return false;
    }
  }

  stopVoice() {
    if (this.isPreviewPlaying || this._previewCleanup) {
      this.stopPreviewAudio(false);
    }
    this.isPreviewPlaying = false;

    if (this.isReplayPlaying || this._replayCleanup) {
      this.stopReplayAudio(false);
    }
    this.isReplayPlaying = false;

    if (this.duckingTimeout) {
      clearTimeout(this.duckingTimeout);
      this.duckingTimeout = null;
    }

    if (this.ackAudio && !this.ackAudio.paused) {
      try {
        this.ackAudio.pause();
        this.ackAudio.currentTime = 0;
      } catch (_) {}
    }
    this.isAckPlaying = false;

    const targetAudio = this.finalAudio || this.audioElement;
    if (targetAudio && !targetAudio.paused) {
      try {
        targetAudio.pause();
        targetAudio.currentTime = 0;
      } catch (_) {}
    }
    this.isFinalPlaying = false;

    if (this.audioCtx) {
      try {
        if (this.ackGainNode) this.ackGainNode.gain.setValueAtTime(1.0, this.audioCtx.currentTime);
        if (this.finalGainNode) this.finalGainNode.gain.setValueAtTime(1.0, this.audioCtx.currentTime);
      } catch (_) {}
    }

    this.setState('WAITING');
  }

  _syncContainerVisualState() {
    if (this._vq) {
      this._vq.setContainerState(this.state, this.isDeepFocus, this.effectiveQuality);
    } else if (this.container) {
      this.container.setAttribute('data-viz-state', this.state);
      this.container.classList.toggle('is-deep-focus', !!this.isDeepFocus);
      this.container.classList.toggle('viz-quality-low', this.effectiveQuality === 'low');
    }
    if (this.container) {
      this.container.classList.toggle('viz-no-bloom', !(this.qualityProfile.useBloom && this.composer));
    }
  }

  _rebuildGeometry() {
    const oldGeo = this.geometry;
    const detail = this.isMini ? this.qualityProfile.miniDetail : this.qualityProfile.normalDetail;
    this.baseDetail = detail;
    this.geometry = new THREE.IcosahedronGeometry(this.baseRadius, detail);
    this.pointsMaterial.size = this.isMini ? this.qualityProfile.pointsSizeMini : this.qualityProfile.pointsSizeNormal;
    if (this.ambientParticles) {
      this.activeParticleCount = Math.min(this.particleCount, this.qualityProfile.particleCount || this.particleCount);
      if (this.particleGeometry) this.particleGeometry.setDrawRange(0, this.activeParticleCount);
      this.ambientParticles.visible = !this.isMini && !!this.qualityProfile.showParticles;
    }
    this.originalPositions = this.geometry.attributes.position.array.slice();
    this.vertexCount = this.geometry.attributes.position.count;
    this.colorAttributeArray = new Float32Array(this.vertexCount * 3);
    this.geometry.setAttribute('color', new THREE.BufferAttribute(this.colorAttributeArray, 3));
    this.coreMesh.geometry = this.geometry;
    this.wireframeMesh.geometry = this.geometry;
    this.pointsMesh.geometry = this.geometry;
    this._colorsDirty = true;
    this._hadDeformation = false;
    if (oldGeo) oldGeo.dispose();
  }

  _handleAutoDegrade(reason) {
    if (this.qualityMode !== 'auto' || this.effectiveQuality !== 'high') return;
    this._sessionDegradedReason = reason || 'fps_degraded';
    this.setQualityMode('auto', { persist: false });
  }

  setQualityMode(mode, opts = {}) {
    if (this._vq) {
      if (opts.resetDegraded && this._fpsMonitor) { this._sessionDegradedReason = null; this._fpsMonitor.reset(); }
      const r = this._vq.resolveEffectiveProfile(mode, this._detectedGpu, this._sessionDegradedReason);
      this.qualityMode = r.mode; this.effectiveQuality = r.effectiveQuality; this.qualityReason = r.reason; this.qualityProfile = r.profile;
    }
    const dpr = Math.min(window.devicePixelRatio || 1, this.qualityProfile.maxDpr);
    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(this.width, this.height);
    if (this.qualityProfile.useBloom && this._ensureBloomComposer(dpr)) {
      this._applyComposerSize(dpr);
    }
    this._rebuildGeometry();
    this._lastFrameTime = 0;
    this._syncContainerVisualState();
    const diag = this.getQualityDiagnostics();
    if (this._vq) this._vq.syncDomState(diag);
    return diag;
  }

  getQualityDiagnostics() {
    return {
      mode: this.qualityMode,
      effectiveQuality: this.effectiveQuality,
      reason: this.qualityReason,
      vertexCount: this.vertexCount || 0,
      usesComposer: Boolean(this.qualityProfile.useBloom && this.composer),
      bloomScale: this.qualityProfile.bloomScale || 1.0,
      particlesVisible: Boolean(this.ambientParticles && this.ambientParticles.visible),
      activeParticleCount: (this.ambientParticles && this.ambientParticles.visible) ? (this.activeParticleCount || 0) : 0,
      idleFpsCap: this.qualityProfile.idleFpsCap || 0,
      speakingFpsCap: this.qualityProfile.speakingFpsCap || 0,
      dpr: this.renderer ? this.renderer.getPixelRatio() : 1,
      isMini: Boolean(this.isMini),
      state: this.state,
      stats: { ...this._stats }
    };
  }

  setMiniMode(isMini) {
    this.isMini = !!isMini;
    const size = this.isMini ? 88 : 210;
    this.width = size;
    this.height = size;
    const dpr = Math.min(window.devicePixelRatio || 1, this.qualityProfile.maxDpr);
    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(size, size);
    if (this.composer && this.qualityProfile.useBloom) this._applyComposerSize(dpr);
    this.camera.aspect = 1;
    this.camera.updateProjectionMatrix();
    this._rebuildGeometry();
    this._syncContainerVisualState();
  }

  setDeepFocusMode(enabled) {
    this.isDeepFocus = !!enabled;
    if (this.isDeepFocus) {
      this.colorThinkingTop.copy(this.colorDeepFocusTop);
      this.colorThinkingBottom.copy(this.colorDeepFocusBottom);
      this.targetBloom = 0.92;
    } else {
      this.colorThinkingTop.setHex(0xff5258);
      this.colorThinkingBottom.setHex(0xc40e14);
      this.targetBloom = 0.75;
    }
    if (this.state === 'THINKING') {
      this.targetColorTop.copy(this.colorThinkingTop);
      this.targetColorBottom.copy(this.colorThinkingBottom);
    }
    this._syncContainerVisualState();
  }
}

// Inicializar globalmente cuando Three.js esté listo
window.initThreeVisualizer = function(containerId) {
  try {
    const viz = new AkaiVisualizer(containerId);
    window.akaiVisualizer = viz;
    return viz;
  } catch (err) {
    console.error('[AkaiVisualizer] Error instanciando Three.js visualizer:', err);
    window.__visualizerInitError = err.toString() + "\n" + (err.stack || '');
    return null;
  }
};
