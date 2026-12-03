"""
Generador de Biblioteca y Suite de Audición de Voces para Akai OS Assistant.
Sintetiza las 28 voces candidatas (Multilingües, Latinoamericanas y Español Peninsular e Hispano)
con Edge-TTS (doble muestra: Saludo cálido + Spanglish/Corto) y genera un reproductor
interactivo Glassmorphism autocontenido.
"""

import asyncio
import base64
import os
import webbrowser
import edge_tts

SAMPLE_PHRASE = "Hola, soy Akai. Estoy sincronizada con tus procesos y lista para lo que necesites hoy."
SAMPLE_PHRASE_TECH = "Listo, modo normal activado. Abriendo Visual Studio Code, son las 6:32 PM."

VOICES_METADATA = [
    {
        "id": "fr-FR-VivienneMultilingualNeural",
        "name": "Vivienne (Multilingüe)",
        "region": "Francia / Internacional",
        "category": "Multilingües Neuronales",
        "badge": "Previa · Retirada GA",
        "badge_type": "fallback",
        "description": "Voz sofisticada, cálida y con buena dicción (Spec 012). Retirada del catálogo oficial GA; cambia a acento francés en frases cortas.",
        "flag": "🇫🇷"
    },
    {
        "id": "en-US-AvaMultilingualNeural",
        "name": "Ava (Multilingüe)",
        "region": "EE. UU. / Internacional",
        "category": "Multilingües Neuronales",
        "badge": "Oficial GA",
        "badge_type": "active",
        "description": "Tono moderno, juvenil, natural y muy claro en español.",
        "flag": "🇺🇸"
    },
    {
        "id": "en-US-EmmaMultilingualNeural",
        "name": "Emma (Multilingüe)",
        "region": "EE. UU. / Internacional",
        "category": "Multilingües Neuronales",
        "badge": "Oficial GA",
        "badge_type": "active",
        "description": "Dicción expresiva, suave, cálida y empática.",
        "flag": "🇺🇸"
    },
    {
        "id": "pt-BR-ThalitaMultilingualNeural",
        "name": "Thalita (Multilingüe)",
        "region": "Brasil / Internacional",
        "category": "Multilingües Neuronales",
        "badge": "Nueva · Oficial GA",
        "badge_type": "new",
        "description": "Multilingüe neuronal oficial GA (nueva en biblioteca). Tono cálido, amigable y dicción moderna tipo HD.",
        "flag": "🇧🇷"
    },
    {
        "id": "de-DE-SeraphinaMultilingualNeural",
        "name": "Seraphina (Multilingüe)",
        "region": "Alemania / Internacional",
        "category": "Multilingües Neuronales",
        "badge": "Retirada GA",
        "badge_type": "fallback",
        "description": "Tono sobrio, maduro, fluido y altamente refinado (retirada del catálogo oficial GA).",
        "flag": "🇩🇪"
    },
    {
        "id": "es-PA-MargaritaNeural",
        "name": "Margarita",
        "region": "Panamá",
        "category": "Español Latinoamericano",
        "badge": "Local Panamá",
        "badge_type": "panama",
        "description": "Acento panameño auténtico, cálido, fresco y cercano.",
        "flag": "🇵🇦"
    },
    {
        "id": "es-US-PalomaNeural",
        "name": "Paloma",
        "region": "EE. UU. (Latina Neutra)",
        "category": "Español Latinoamericano",
        "badge": "Oficial en Spec 009",
        "badge_type": "legacy",
        "description": "Voz latina neutra, altamente comprensible, ágil y sin modismos marcados.",
        "flag": "🌎"
    },
    {
        "id": "es-CL-CatalinaNeural",
        "name": "Catalina",
        "region": "Chile",
        "category": "Español Latinoamericano",
        "badge": "Voz Oficial Actual",
        "badge_type": "active",
        "description": "Tono chileno neutralizado, ágil y resolutivo.",
        "flag": "🇨🇱"
    },
    {
        "id": "es-MX-DaliaNeural",
        "name": "Dalia",
        "region": "México",
        "category": "Español Latinoamericano",
        "badge": "Respaldo 1 · GA",
        "badge_type": "candidate",
        "description": "Acento neutro mexicano suave, entonación natural, dulce y profesional.",
        "flag": "🇲🇽"
    },
    {
        "id": "es-CO-SalomeNeural",
        "name": "Salomé",
        "region": "Colombia",
        "category": "Español Latinoamericano",
        "badge": "Candidata",
        "badge_type": "candidate",
        "description": "Dicción bogotana impecable, cristalina y de pronunciación precisa.",
        "flag": "🇨🇴"
    },
    {
        "id": "es-CR-MariaNeural",
        "name": "María",
        "region": "Costa Rica",
        "category": "Español Latinoamericano",
        "badge": "Candidata",
        "badge_type": "candidate",
        "description": "Tono tico suave, pausado, amigable y natural.",
        "flag": "🇨🇷"
    },
    {
        "id": "es-AR-ElenaNeural",
        "name": "Elena",
        "region": "Argentina",
        "category": "Español Latinoamericano",
        "badge": "Candidata",
        "badge_type": "candidate",
        "description": "Cadencia rioplatense fluida y bien modulada.",
        "flag": "🇦🇷"
    },
    {
        "id": "es-EC-AndreaNeural",
        "name": "Andrea",
        "region": "Ecuador",
        "category": "Español Latinoamericano",
        "badge": "Candidata",
        "badge_type": "candidate",
        "description": "Equilibrada, limpia y con entonación estable.",
        "flag": "🇪🇨"
    },
    {
        "id": "es-PE-CamilaNeural",
        "name": "Camila",
        "region": "Perú",
        "category": "Español Latinoamericano",
        "badge": "Candidata",
        "badge_type": "candidate",
        "description": "Acento limeño neutro, formal, claro y articulado.",
        "flag": "🇵🇪"
    },
    {
        "id": "es-PR-KarinaNeural",
        "name": "Karina",
        "region": "Puerto Rico",
        "category": "Español Latinoamericano",
        "badge": "Candidata",
        "badge_type": "candidate",
        "description": "Entonación caribeña melódica, dinámica y viva.",
        "flag": "🇵🇷"
    },
    {
        "id": "es-UY-ValentinaNeural",
        "name": "Valentina",
        "region": "Uruguay",
        "category": "Español Latinoamericano",
        "badge": "Candidata",
        "badge_type": "candidate",
        "description": "Voz suave, pausada, reflexiva y cercana.",
        "flag": "🇺🇾"
    },
    {
        "id": "es-VE-PaolaNeural",
        "name": "Paola",
        "region": "Venezuela",
        "category": "Español Latinoamericano",
        "badge": "Candidata",
        "badge_type": "candidate",
        "description": "Tono venezolano enérgico, claro y expresivo.",
        "flag": "🇻🇪"
    },
    {
        "id": "es-BO-SofiaNeural",
        "name": "Sofía",
        "region": "Bolivia",
        "category": "Español Latinoamericano",
        "badge": "Nueva · Oficial GA",
        "badge_type": "new",
        "description": "Acento andino-boliviano suave, claro, amigable y bien articulado.",
        "flag": "🇧🇴"
    },
    {
        "id": "es-SV-LorenaNeural",
        "name": "Lorena",
        "region": "El Salvador",
        "category": "Español Latinoamericano",
        "badge": "Nueva · Oficial GA",
        "badge_type": "new",
        "description": "Tono centroamericano cálido, equilibrado y de ritmo natural.",
        "flag": "🇸🇻"
    },
    {
        "id": "es-GT-MartaNeural",
        "name": "Marta",
        "region": "Guatemala",
        "category": "Español Latinoamericano",
        "badge": "Nueva · Oficial GA",
        "badge_type": "new",
        "description": "Entonación guatemalteca pausada, nítida y serena.",
        "flag": "🇬🇹"
    },
    {
        "id": "es-HN-KarlaNeural",
        "name": "Karla",
        "region": "Honduras",
        "category": "Español Latinoamericano",
        "badge": "Nueva · Oficial GA",
        "badge_type": "new",
        "description": "Voz cálida, expresiva y de cadencia fluida.",
        "flag": "🇭🇳"
    },
    {
        "id": "es-NI-YolandaNeural",
        "name": "Yolanda",
        "region": "Nicaragua",
        "category": "Español Latinoamericano",
        "badge": "Nueva · Oficial GA",
        "badge_type": "new",
        "description": "Tono nicaragüense claro, cercano y conversacional.",
        "flag": "🇳🇮"
    },
    {
        "id": "es-PY-TaniaNeural",
        "name": "Tania",
        "region": "Paraguay",
        "category": "Español Latinoamericano",
        "badge": "Nueva · Oficial GA",
        "badge_type": "new",
        "description": "Cadencia paraguaya dulce, suave y estable.",
        "flag": "🇵🇾"
    },
    {
        "id": "es-CU-BelkysNeural",
        "name": "Belkys",
        "region": "Cuba",
        "category": "Español Latinoamericano",
        "badge": "Nueva · Oficial GA",
        "badge_type": "new",
        "description": "Tono caribeño expresivo, cálido y directo.",
        "flag": "🇨🇺"
    },
    {
        "id": "es-DO-RamonaNeural",
        "name": "Ramona",
        "region": "República Dominicana",
        "category": "Español Latinoamericano",
        "badge": "Nueva · Oficial GA",
        "badge_type": "new",
        "description": "Voz dominicana viva, cercana y de pronunciación marcada.",
        "flag": "🇩🇴"
    },
    {
        "id": "es-ES-ElviraNeural",
        "name": "Elvira",
        "region": "España",
        "category": "Español Peninsular e Hispano",
        "badge": "Fallback Previo",
        "badge_type": "fallback",
        "description": "Castellano peninsular con distinción 'c/z'.",
        "flag": "🇪🇸"
    },
    {
        "id": "es-ES-XimenaNeural",
        "name": "Ximena",
        "region": "España",
        "category": "Español Peninsular e Hispano",
        "badge": "Candidata",
        "badge_type": "candidate",
        "description": "Castellano peninsular alternativo, más juvenil, fresco y conversacional.",
        "flag": "🇪🇸"
    },
    {
        "id": "es-GQ-TeresaNeural",
        "name": "Teresa",
        "region": "Guinea Ecuatorial",
        "category": "Español Peninsular e Hispano",
        "badge": "Nueva · Oficial GA",
        "badge_type": "new",
        "description": "Español hispano-africano muy articulado, sobrio y de dicción precisa.",
        "flag": "🇬🇶"
    }
]

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Biblioteca de Voces — Akai OS Assistant</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #090508;
      --card-bg: rgba(22, 11, 17, 0.75);
      --card-border: rgba(214, 11, 11, 0.18);
      --card-hover: rgba(214, 11, 11, 0.35);
      --accent: #D60B0B;
      --accent-glow: rgba(214, 11, 11, 0.35);
      --text: #F5EBF0;
      --text-muted: #9D8A94;
      --badge-active: #2ECC71;
      --badge-panama: #3498DB;
      --badge-candidate: #E67E22;
      --badge-fallback: #9B59B6;
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }

    body {
      background-color: var(--bg);
      background-image: 
        radial-gradient(circle at 15% 15%, rgba(214, 11, 11, 0.12) 0%, transparent 40%),
        radial-gradient(circle at 85% 75%, rgba(138, 7, 7, 0.08) 0%, transparent 45%);
      color: var(--text);
      font-family: 'Plus Jakarta Sans', sans-serif;
      min-height: 100vh;
      padding: 40px 24px;
      line-height: 1.5;
    }

    .container {
      max-width: 1200px;
      margin: 0 auto;
    }

    header {
      text-align: center;
      margin-bottom: 40px;
      padding-bottom: 24px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }

    .logo-badge {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: rgba(214, 11, 11, 0.15);
      border: 1px solid var(--accent);
      color: #FFF;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 1.5px;
      text-transform: uppercase;
      padding: 6px 14px;
      border-radius: 20px;
      margin-bottom: 16px;
      box-shadow: 0 0 15px var(--accent-glow);
    }

    .logo-badge::before {
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--accent);
      box-shadow: 0 0 8px var(--accent);
    }

    h1 {
      font-size: 32px;
      font-weight: 700;
      margin-bottom: 12px;
      letter-spacing: -0.5px;
    }

    .subtitle {
      color: var(--text-muted);
      font-size: 15px;
      max-width: 680px;
      margin: 0 auto 20px;
    }

    .phrase-box {
      background: rgba(0, 0, 0, 0.45);
      border: 1px dashed rgba(214, 11, 11, 0.3);
      border-radius: 12px;
      padding: 14px 20px;
      display: inline-block;
      font-size: 14px;
      color: #FFCCD5;
      font-style: italic;
    }

    .phrase-box span {
      font-style: normal;
      font-weight: 600;
      color: var(--text-muted);
      margin-right: 8px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
    }

    .category-title {
      font-size: 18px;
      font-weight: 700;
      color: #FFF;
      margin: 36px 0 18px;
      display: flex;
      align-items: center;
      gap: 10px;
      border-left: 3px solid var(--accent);
      padding-left: 12px;
    }

    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
      gap: 18px;
    }

    .voice-card {
      background: var(--card-bg);
      backdrop-filter: blur(16px);
      -webkit-backdrop-filter: blur(16px);
      border: 1px solid var(--card-border);
      border-radius: 16px;
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 14px;
      transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1);
      position: relative;
      overflow: hidden;
    }

    .voice-card:hover {
      border-color: var(--card-hover);
      transform: translateY(-2px);
      box-shadow: 0 10px 25px rgba(0, 0, 0, 0.5), 0 0 20px rgba(214, 11, 11, 0.15);
    }

    .voice-card.is-playing {
      border-color: var(--accent);
      box-shadow: 0 0 25px rgba(214, 11, 11, 0.35);
    }

    .voice-card.is-playing::before {
      content: "";
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      height: 2px;
      background: linear-gradient(90deg, transparent, var(--accent), transparent);
      animation: scan 2s linear infinite;
    }

    @keyframes scan {
      0% { transform: translateX(-100%); }
      100% { transform: translateX(100%); }
    }

    .card-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
    }

    .voice-info {
      display: flex;
      align-items: center;
      gap: 10px;
    }

    .flag-icon {
      font-size: 24px;
      line-height: 1;
    }

    .voice-title-group h3 {
      font-size: 17px;
      font-weight: 700;
      color: #FFF;
      line-height: 1.2;
    }

    .voice-region {
      font-size: 12px;
      color: var(--text-muted);
      font-weight: 500;
    }

    .badge {
      font-size: 10px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.8px;
      padding: 4px 8px;
      border-radius: 8px;
      white-space: nowrap;
    }

    .badge-active {
      background: rgba(46, 204, 113, 0.15);
      border: 1px solid rgba(46, 204, 113, 0.4);
      color: #2ECC71;
    }

    .badge-panama {
      background: rgba(52, 152, 219, 0.15);
      border: 1px solid rgba(52, 152, 219, 0.4);
      color: #5DADE2;
    }

    .badge-candidate {
      background: rgba(230, 126, 34, 0.15);
      border: 1px solid rgba(230, 126, 34, 0.4);
      color: #F39C12;
    }

    .badge-legacy {
      background: rgba(142, 68, 173, 0.15);
      border: 1px solid rgba(142, 68, 173, 0.4);
      color: #BB8FCE;
    }

    .badge-fallback {
      background: rgba(231, 76, 60, 0.15);
      border: 1px solid rgba(231, 76, 60, 0.4);
      color: #E74C3C;
    }

    .badge-new {
      background: rgba(26, 188, 156, 0.15);
      border: 1px solid rgba(26, 188, 156, 0.45);
      color: #1ABC9C;
    }

    .voice-desc {
      font-size: 13px;
      color: #C0B0B8;
      line-height: 1.45;
    }

    .voice-id-tag {
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      color: #8C7B84;
      background: rgba(0, 0, 0, 0.35);
      padding: 4px 8px;
      border-radius: 6px;
      display: inline-block;
      width: fit-content;
    }

    .samples-stack {
      display: flex;
      flex-direction: column;
      gap: 10px;
      margin-top: 4px;
    }

    .sample-label {
      font-family: 'JetBrains Mono', monospace;
      font-size: 10px;
      text-transform: uppercase;
      letter-spacing: 0.7px;
      color: var(--text-muted);
      width: 106px;
      flex-shrink: 0;
    }

    .controls-row {
      display: flex;
      align-items: center;
      gap: 10px;
    }

    .play-btn {
      background: var(--accent);
      color: #FFF;
      border: none;
      width: 38px;
      height: 38px;
      border-radius: 50%;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 15px;
      transition: all 0.2s ease;
      flex-shrink: 0;
      box-shadow: 0 4px 12px var(--accent-glow);
    }

    .play-btn:hover {
      transform: scale(1.06);
      background: #E81A1A;
    }

    .play-btn:active {
      transform: scale(0.95);
    }

    .progress-bar-container {
      flex: 1;
      height: 6px;
      background: rgba(255, 255, 255, 0.08);
      border-radius: 3px;
      overflow: hidden;
      cursor: pointer;
      position: relative;
    }

    .progress-fill {
      height: 100%;
      width: 0%;
      background: var(--accent);
      border-radius: 3px;
      transition: width 0.1s linear;
    }

    .time-label {
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      color: var(--text-muted);
      width: 34px;
      text-align: right;
    }

    .phrases-grid {
      display: flex;
      flex-direction: column;
      gap: 8px;
      align-items: center;
    }

    footer {
      text-align: center;
      margin-top: 60px;
      padding-top: 24px;
      border-top: 1px solid rgba(255, 255, 255, 0.08);
      font-size: 13px;
      color: var(--text-muted);
    }

    footer strong {
      color: var(--accent);
    }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="logo-badge">Akai OS Assistant — Suite de Audición</div>
      <h1>Biblioteca Oficial de Voces Candidatas</h1>
      <p class="subtitle">
        Escucha y compara las <!-- TOTAL_VOICES --> identidades vocales neuronales para seleccionar tu voz principal definitiva
        y la terna de contingencia (fallback silencioso) de Akai. Incluye las 10 voces oficiales GA nuevas.
      </p>
      <div class="phrases-grid">
        <div class="phrase-box">
          <span>SALUDO:</span>
          "Hola, soy Akai. Estoy sincronizada con tus procesos y lista para lo que necesites hoy."
        </div>
        <div class="phrase-box">
          <span>SPANGLISH / CORTO:</span>
          "Listo, modo normal activado. Abriendo Visual Studio Code, son las 6:32 PM."
        </div>
      </div>
    </header>

    <!-- CONTENT_PLACEHOLDER -->

    <footer>
      Akai OS Assistant &bull; Motor <strong>Microsoft Edge-TTS</strong> &bull; Zero-Bloatware
    </footer>
  </div>

  <script>
    let currentAudio = null;
    let currentCard = null;
    let currentFill = null;
    let currentBtn = null;
    let currentTimeLabel = null;

    function togglePlay(btn, audioId) {
      const audio = document.getElementById(audioId);
      const card = btn.closest('.voice-card');
      const row = btn.closest('.controls-row');
      const fill = row.querySelector('.progress-fill');
      const timeLabel = row.querySelector('.time-label');

      if (currentAudio && currentAudio !== audio) {
        currentAudio.pause();
        currentAudio.currentTime = 0;
        if (currentBtn) currentBtn.innerHTML = '&#9658;';
        if (currentCard) currentCard.classList.remove('is-playing');
        if (currentFill) currentFill.style.width = '0%';
        if (currentTimeLabel) currentTimeLabel.textContent = '0:00';
      }

      if (audio.paused) {
        audio.play();
        btn.innerHTML = '&#10074;&#10074;';
        card.classList.add('is-playing');
        currentAudio = audio;
        currentCard = card;
        currentFill = fill;
        currentBtn = btn;
        currentTimeLabel = timeLabel;

        audio.ontimeupdate = () => {
          if (audio.duration) {
            const pct = (audio.currentTime / audio.duration) * 100;
            fill.style.width = pct + '%';
            const totalSecs = Math.floor(audio.currentTime);
            const mins = Math.floor(totalSecs / 60);
            const secs = String(totalSecs % 60).padStart(2, '0');
            timeLabel.textContent = mins + ':' + secs;
          }
        };

        audio.onended = () => {
          btn.innerHTML = '&#9658;';
          card.classList.remove('is-playing');
          fill.style.width = '0%';
          timeLabel.textContent = '0:00';
          currentAudio = null;
        };
      } else {
        audio.pause();
        btn.innerHTML = '&#9658;';
        card.classList.remove('is-playing');
      }
    }
  </script>
</body>
</html>
"""

async def _synth_with_retry(text: str, voice_id: str, max_attempts: int = 3) -> bytes:
    """Sintetiza un fragmento de voz con reintentos ante cierres tempranos del servicio."""
    delays = (0.25, 0.5)
    last_err: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            communicate = edge_tts.Communicate(
                text,
                voice=voice_id,
                connect_timeout=8,
                receive_timeout=15,
            )
            b = bytearray()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    b.extend(chunk["data"])
            if len(b) > 0:
                return bytes(b)
            raise RuntimeError("Buffer de audio vacío")
        except Exception as e:
            last_err = e
            if attempt < max_attempts:
                await asyncio.sleep(delays[min(attempt - 1, len(delays) - 1)])
    raise last_err if last_err else RuntimeError("Fallo desconocido en síntesis")


async def synthesize_all():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(script_dir, "biblioteca_voces")
    audios_dir = os.path.join(output_dir, "audios")
    os.makedirs(audios_dir, exist_ok=True)

    total_voices = len(VOICES_METADATA)
    print("=" * 70)
    print(f"  AKAI OS ASSISTANT - GENERADOR DE BIBLIOTECA DE {total_voices} VOCES")
    print("=" * 70)
    print(f"Directorio de salida: {output_dir}\n")

    audio_base64_map: dict[str, dict[str, str]] = {}
    semaphore = asyncio.Semaphore(4)

    async def process_voice(idx: int, v: dict) -> tuple[int, str, str, dict[str, str], str]:
        voice_id = v["id"]
        voice_name = v["name"]
        mp3_warm = os.path.join(audios_dir, f"{idx:02d}_{voice_id}_saludo.mp3")
        mp3_tech = os.path.join(audios_dir, f"{idx:02d}_{voice_id}_spanglish.mp3")
        entry = {"warm": "", "tech": ""}

        async with semaphore:
            try:
                warm_bytes, tech_bytes = await asyncio.gather(
                    _synth_with_retry(SAMPLE_PHRASE, voice_id),
                    _synth_with_retry(SAMPLE_PHRASE_TECH, voice_id),
                )
                with open(mp3_warm, "wb") as f:
                    f.write(warm_bytes)
                with open(mp3_tech, "wb") as f:
                    f.write(tech_bytes)
                entry["warm"] = base64.b64encode(warm_bytes).decode("utf-8")
                entry["tech"] = base64.b64encode(tech_bytes).decode("utf-8")
                status = f"OK ({len(warm_bytes):,} + {len(tech_bytes):,} bytes)"
            except Exception as e:
                status = f"ERROR ({e})"
        return idx, voice_id, voice_name, entry, status

    results = await asyncio.gather(
        *(process_voice(idx, v) for idx, v in enumerate(VOICES_METADATA, 1))
    )
    for idx, voice_id, voice_name, entry, status in sorted(results, key=lambda x: x[0]):
        audio_base64_map[voice_id] = entry
        print(f"[{idx:02d}/{total_voices}] {voice_name} ({voice_id}) -> {status}")

    # Generar contenido HTML agrupado por categorías
    categories = [
        "Multilingües Neuronales",
        "Español Latinoamericano",
        "Español Peninsular e Hispano"
    ]

    content_html = ""

    for cat in categories:
        cat_voices = [v for v in VOICES_METADATA if v["category"] == cat]
        if not cat_voices:
            continue

        content_html += f'<div class="category-title">{cat}</div>\n'
        content_html += '<div class="grid">\n'

        for v in cat_voices:
            voice_id = v["id"]
            audio_pair = audio_base64_map.get(voice_id, {"warm": "", "tech": ""})
            audio_id_warm = f"audio_{voice_id.replace('-', '_')}_warm"
            audio_id_tech = f"audio_{voice_id.replace('-', '_')}_tech"

            badge_class = f"badge-{v.get('badge_type', 'candidate')}"
            badge_text = v.get("badge", "Candidata")

            content_html += f"""
        <div class="voice-card">
          <div class="card-header">
            <div class="voice-info">
              <span class="flag-icon">{v['flag']}</span>
              <div class="voice-title-group">
                <h3>{v['name']}</h3>
                <span class="voice-region">{v['region']}</span>
              </div>
            </div>
            <span class="badge {badge_class}">{badge_text}</span>
          </div>

          <p class="voice-desc">{v['description']}</p>
          <div class="voice-id-tag">{voice_id}</div>

          <audio id="{audio_id_warm}" preload="none">
            <source src="data:audio/mp3;base64,{audio_pair['warm']}" type="audio/mp3">
          </audio>
          <audio id="{audio_id_tech}" preload="none">
            <source src="data:audio/mp3;base64,{audio_pair['tech']}" type="audio/mp3">
          </audio>

          <div class="samples-stack">
            <div class="controls-row">
              <span class="sample-label">Saludo</span>
              <button class="play-btn" onclick="togglePlay(this, '{audio_id_warm}')">&#9658;</button>
              <div class="progress-bar-container">
                <div class="progress-fill"></div>
              </div>
              <div class="time-label">0:00</div>
            </div>
            <div class="controls-row">
              <span class="sample-label">Spanglish / Corto</span>
              <button class="play-btn" onclick="togglePlay(this, '{audio_id_tech}')">&#9658;</button>
              <div class="progress-bar-container">
                <div class="progress-fill"></div>
              </div>
              <div class="time-label">0:00</div>
            </div>
          </div>
        </div>
"""
        content_html += '</div>\n'

    full_html = (
        HTML_TEMPLATE
        .replace("<!-- TOTAL_VOICES -->", str(total_voices))
        .replace("<!-- CONTENT_PLACEHOLDER -->", content_html)
    )
    index_html_path = os.path.join(output_dir, "index.html")

    with open(index_html_path, "w", encoding="utf-8") as f:
        f.write(full_html)

    print("\n" + "=" * 70)
    print("  ¡BIBLIOTECA GENERADA CON ÉXITO!")
    print("=" * 70)
    print(f"Página HTML: {index_html_path}")
    print(f"Archivos MP3: {audios_dir}")
    print("=" * 70 + "\n")

    # Abrir en el navegador predeterminado
    try:
        webbrowser.open(f"file://{os.path.abspath(index_html_path)}")
        print("[+] Abriendo biblioteca de voces en tu navegador predeterminado...")
    except Exception as e:
        print(f"[-] No se pudo abrir automáticamente: {e}")

if __name__ == "__main__":
    asyncio.run(synthesize_all())
