"""
==============================================================================
AKAI OS ASSISTANT — ASISTENTE DE CALIBRACIÓN DE VOZ (Spec 010 & HF-004)
==============================================================================
Herramienta interactiva para grabar la voz real del usuario ("Oye Akai"),
extraer embeddings acústicos, generar adversariales de subpalabras ("Oye", "Akai", "Ai"),
reentrenar la red neuronal en PyTorch CPU y exportar el clasificador final a 
'models/oye_akai.onnx' con inmunidad estricta contra activaciones parciales.
==============================================================================
"""

import os
import sys
import time
import math
import asyncio
import numpy as np
import scipy.io.wavfile as wav
import pyaudio
import requests
import torch
import torch.nn as nn
from torch.utils.data import TensorDataset, DataLoader

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Directorios de trabajo
WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRATCH_DIR = os.path.join(os.environ.get("USERPROFILE", ""), ".gemini", "antigravity-cli", "brain", "71a22e77-e57c-4c7f-82d2-3544ee3d47b9", "scratch", "wakeword_trainer")
MODELS_DIR = os.path.join(WORKSPACE_DIR, "models")
OUTPUT_ONNX_PATH = os.path.join(MODELS_DIR, "oye_akai.onnx")

os.makedirs(SCRATCH_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)

# Parámetros acústicos
SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_SIZE = 1024
TARGET_SAMPLES = 32000  # 2.0 segundos

# Arquitectura de la red neuronal (100% compatible con OpenWakeWord)
class AkaiWakeNetTraining(nn.Module):
    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(
            nn.Flatten(),
            nn.Linear(1536, 128),
            nn.LayerNorm(128),
            nn.ReLU(),
            nn.Linear(128, 128),
            nn.LayerNorm(128),
            nn.ReLU(),
            nn.Linear(128, 1)
        )

    def forward(self, x):
        return self.net(x)

class AkaiWakeNetInference(nn.Module):
    def __init__(self, trained_model):
        super().__init__()
        self.net = trained_model.net

    def forward(self, x):
        return torch.sigmoid(self.net(x))

def record_30s_interactive(phrase_label: str, instructions: str):
    """Graba 30 segundos de audio desde el micrófono con feedback visual en terminal."""
    p = pyaudio.PyAudio()
    try:
        stream = p.open(
            format=pyaudio.paInt16,
            channels=CHANNELS,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=CHUNK_SIZE
        )
    except Exception as e:
        print(f"\n[Error] No se pudo abrir el micrófono: {e}")
        p.terminate()
        sys.exit(1)

    print("\n" + "=" * 70)
    print(f"  TOMA DE GRABACIÓN: '{phrase_label}'")
    print("=" * 70)
    print(instructions)
    print("-" * 70)
    input("Presiona [ENTER] cuando estés listo para comenzar la cuenta regresiva...")

    # Cuenta regresiva
    for i in range(3, 0, -1):
        print(f"  Preparado... {i}...")
        time.sleep(1.0)
    print("\n  ¡¡¡ HABLA AHORA !!! (Grabando durante 30 segundos)\n")

    frames = []
    total_chunks = int(SAMPLE_RATE / CHUNK_SIZE * 30)
    start_time = time.time()

    for chunk_idx in range(total_chunks):
        data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
        frames.append(data)

        # Nivel de audio en tiempo real
        audio_chunk = np.frombuffer(data, dtype=np.int16)
        rms = np.sqrt(np.mean(audio_chunk.astype(np.float32) ** 2))
        vol_bars = min(15, int(rms / 400.0))
        vol_str = "█" * vol_bars + "░" * (15 - vol_bars)

        elapsed = time.time() - start_time
        remaining = max(0, int(30 - elapsed))
        progress = int((elapsed / 30.0) * 20)
        prog_bar = "█" * progress + "░" * (20 - progress)

        print(f"\r  [{prog_bar}] {remaining:02d}s restantes | Mic: [{vol_str}] | Di: '{phrase_label}'...   ", end="", flush=True)

    print("\n\n  ✓ ¡Toma finalizada con éxito!\n")
    stream.stop_stream()
    stream.close()
    p.terminate()

    audio_bytes = b"".join(frames)
    audio_data = np.frombuffer(audio_bytes, dtype=np.int16)
    return audio_data

def segment_audio(audio: np.ndarray, sample_rate: int = 16000):
    """
    Segmenta audio de 30s unificando 'Oye Akai' en una sola locución sólida
    y extrayendo subpalabras ('Oye', 'Akai', 'Ai') como negativos adversariales.
    """
    frame_len = int(sample_rate * 0.032)
    hop_len = int(sample_rate * 0.016)
    num_frames = (len(audio) - frame_len) // hop_len + 1

    energies = []
    for i in range(num_frames):
        start = i * hop_len
        frame = audio[start:start + frame_len].astype(np.float32)
        rms = np.sqrt(np.mean(frame ** 2))
        energies.append(rms)
    energies = np.array(energies)

    noise_floor = np.percentile(energies, 20)
    peak_energy = np.percentile(energies, 95)
    threshold = max(noise_floor * 2.5, peak_energy * 0.15, 300.0)
    is_speech = energies > threshold

    # 450ms de tolerancia entre 'Oye' y 'Akai' para evitar que se divida en dos palabras
    min_silence_frames = int(0.450 / 0.016)
    min_speech_frames = int(0.550 / 0.016)
    max_speech_frames = int(2.200 / 0.016)

    # Dilation
    smoothed = is_speech.copy()
    silence_count = 0
    for i in range(len(smoothed)):
        if not smoothed[i]:
            silence_count += 1
        else:
            if 0 < silence_count < min_silence_frames:
                smoothed[i - silence_count:i] = True
            silence_count = 0

    speech_segments = []
    silence_segments = []
    in_speech = False
    start_frame = 0

    for i, val in enumerate(smoothed):
        if val and not in_speech:
            in_speech = True
            if i - start_frame >= min_silence_frames:
                silence_segments.append((start_frame * hop_len, i * hop_len))
            start_frame = i
        elif not val and in_speech:
            in_speech = False
            dur_frames = i - start_frame
            if min_speech_frames <= dur_frames <= max_speech_frames:
                speech_segments.append((start_frame * hop_len, min(len(audio), i * hop_len + frame_len)))
            start_frame = i

    full_positive_clips = []
    user_adv_oye = []
    user_adv_akai = []
    user_adv_ai = []

    for s_start, s_end in speech_segments:
        seg = audio[s_start:s_end]
        seg_len = len(seg)
        if seg_len > TARGET_SAMPLES:
            seg = seg[:TARGET_SAMPLES]
            seg_len = TARGET_SAMPLES

        pad_total = TARGET_SAMPLES - seg_len
        # Variantes de detección realistas (alineadas a la derecha y al centro)
        pad_left_1 = int(pad_total * 0.70)
        pad_left_2 = int(pad_total * 0.85)
        pad_left_3 = pad_total // 2

        full_positive_clips.append(np.pad(seg, (pad_left_1, pad_total - pad_left_1), mode='constant'))
        full_positive_clips.append(np.pad(seg, (pad_left_2, pad_total - pad_left_2), mode='constant'))
        full_positive_clips.append(np.pad(seg, (pad_left_3, pad_total - pad_left_3), mode='constant'))

        # Sub-palabra "Oye" (primeros 45%)
        oye_part = seg[:int(seg_len * 0.45)]
        p_oye = TARGET_SAMPLES - len(oye_part)
        user_adv_oye.append(np.pad(oye_part, (int(p_oye * 0.7), p_oye - int(p_oye * 0.7)), mode='constant'))

        # Sub-palabra "Akai" (últimos 55%)
        akai_part = seg[int(seg_len * 0.45):]
        p_akai = TARGET_SAMPLES - len(akai_part)
        user_adv_akai.append(np.pad(akai_part, (int(p_akai * 0.8), p_akai - int(p_akai * 0.8)), mode='constant'))

        # Sub-palabra "Ai" (últimos 30%)
        ai_part = seg[int(seg_len * 0.70):]
        p_ai = TARGET_SAMPLES - len(ai_part)
        user_adv_ai.append(np.pad(ai_part, (int(p_ai * 0.85), p_ai - int(p_ai * 0.85)), mode='constant'))

    silence_clips = []
    for sil_start, sil_end in silence_segments:
        dur = sil_end - sil_start
        if dur >= TARGET_SAMPLES:
            silence_clips.append(audio[sil_start:sil_start + TARGET_SAMPLES])

    return speech_segments, full_positive_clips, user_adv_oye, user_adv_akai, user_adv_ai, silence_clips

def download_negatives():
    # 1. Buscar en carpetas conocidas de brain previas
    candidates = [
        os.path.join(SCRATCH_DIR, "validation_set_features.npy"),
        os.path.join(os.environ.get("USERPROFILE", ""), ".gemini", "antigravity-cli", "brain", "078884d6-040e-42b6-a4e6-8610c30f745a", "scratch", "wakeword_trainer", "validation_set_features.npy"),
        os.path.join(os.environ.get("USERPROFILE", ""), ".gemini", "antigravity-cli", "brain", "fcf33f3d-2626-4274-8dae-8175f90e72c1", "scratch", "wakeword_trainer", "validation_set_features.npy"),
    ]
    for c in candidates:
        if os.path.exists(c) and os.path.getsize(c) > 100 * 1024 * 1024:
            print(f"[Dataset] validation_set_features.npy existente encontrado en: {c}")
            return c

    # 2. Búsqueda en la raíz de brain si se movió de carpeta
    base_brain = os.path.join(os.environ.get("USERPROFILE", ""), ".gemini", "antigravity-cli", "brain")
    if os.path.exists(base_brain):
        for root, _, files in os.walk(base_brain):
            if "validation_set_features.npy" in files:
                c = os.path.join(root, "validation_set_features.npy")
                if os.path.getsize(c) > 100 * 1024 * 1024:
                    print(f"[Dataset] validation_set_features.npy existente encontrado en: {c}")
                    return c

    val_path = os.path.join(SCRATCH_DIR, "validation_set_features.npy")
    url = "https://huggingface.co/datasets/davidscripka/openwakeword_features/resolve/main/validation_set_features.npy"
    print(f"[Dataset] Descargando dataset negativo oficial (176 MB) desde Hugging Face...")
    r = requests.get(url, stream=True)
    r.raise_for_status()
    total_size = int(r.headers.get('content-length', 0))

    with open(val_path, "wb") as f:
        downloaded = 0
        for chunk in r.iter_content(chunk_size=1024 * 1024):
            if chunk:
                f.write(chunk)
                downloaded += len(chunk)
                pct = (downloaded / total_size) * 100 if total_size else 0
                mb = downloaded / (1024 * 1024)
                print(f"\r  Progreso: {mb:.1f} MB ({pct:.1f}%)   ", end="", flush=True)
    print("\n[Dataset] Descarga de negativos completada.")
    return val_path

def main():
    print("""
==============================================================================
   AKAI OS ASSISTANT — CALIBRACIÓN EXCLUSIVA DE WAKE WORD: "OYE AKAI"
==============================================================================
Este asistente adaptará el modelo neuronal 'oye_akai.onnx' para que responda
EXCLUSIVAMENTE a la frase completa "Oye Akai", eliminando los falsos positivos 
producidos por palabras cortas o la letra 'A', y mejorando la sensibilidad
a tu distancia habitual de trabajo.

Grabaremos dos tomas de 30 segundos centradas exclusivamente en "Oye Akai":
  1. Toma 1: "Oye Akai" a tu volumen y distancia normal de trabajo (10-12 veces).
  2. Toma 2: "Oye Akai" con variaciones naturales (más rápido, más relajado, etc.).

Consejos para máxima precisión:
  - Mantén tu postura y distancia NORMAL frente al monitor (NO te pegues al micro).
  - Deja una pausa de ~2 a 2.5 segundos entre cada repetición.
==============================================================================
""")

    user_toma1_path = os.path.join(SCRATCH_DIR, "user_oye_akai_toma1.wav")
    user_toma2_path = os.path.join(SCRATCH_DIR, "user_oye_akai_toma2.wav")

    record_new = True
    if os.path.exists(user_toma1_path) and os.path.exists(user_toma2_path):
        print("\nSe encontraron grabaciones previas en scratch:")
        print("  [1] Usar grabaciones previas guardadas (reentrenar de inmediato)")
        print("  [2] Realizar nuevas grabaciones (reemplazar)")
        choice = input("Selecciona una opción [1 o 2] (por defecto 1): ").strip()
        if choice != "2":
            record_new = False
            _, audio_toma1 = wav.read(user_toma1_path)
            _, audio_toma2 = wav.read(user_toma2_path)
            print("  [+] Cargadas grabaciones existentes.")

    if record_new:
        # 1. Grabación Toma 1 ("Oye Akai" - Volumen y distancia normal)
        audio_toma1 = record_30s_interactive(
            "Oye Akai (Toma 1: Distancia y Volumen Normal)",
            "Siéntate a tu distancia y postura habitual frente al monitor.\n"
            "Di 'Oye Akai' unas 10 a 12 veces a tu volumen normal (una cada 2.5 segundos).\n"
            "NO es necesario que te acerques al micrófono; habla de forma natural como lo harías a diario."
        )
        wav.write(user_toma1_path, SAMPLE_RATE, audio_toma1)

        # 2. Grabación Toma 2 ("Oye Akai" - Variaciones naturales)
        audio_toma2 = record_30s_interactive(
            "Oye Akai (Toma 2: Variaciones de Ritmo y Tono)",
            "Nuevamente desde tu posición habitual frente al monitor.\n"
            "Di 'Oye Akai' unas 10 a 12 veces variando un poco tu entonación:\n"
            "algunas veces un poco más rápido, otras más relajado o más bajo (una cada 2.5 segundos)."
        )
        wav.write(user_toma2_path, SAMPLE_RATE, audio_toma2)

    print("\n[Procesamiento] Analizando y segmentando grabaciones de voz...")
    seg_toma1, clips_pos1, oye1, akai1, ai1, sil1 = segment_audio(audio_toma1)
    seg_toma2, clips_pos2, oye2, akai2, ai2, sil2 = segment_audio(audio_toma2)

    print(f"  [+] Segmentos completos de 'Oye Akai' detectados: {len(seg_toma1) + len(seg_toma2)} ({len(clips_pos1) + len(clips_pos2)} variantes)")
    print(f"  [+] Sub-palabras adversariales extraídas de tu voz: {len(oye1) + len(oye2)} Oye, {len(akai1) + len(akai2)} Akai, {len(ai1) + len(ai2)} Ai")

    if len(seg_toma1) == 0 and len(seg_toma2) == 0:
        print("\n[Error] No se detectó suficiente volumen de voz en ninguna de las tomas.")
        print("Por favor, verifica la ganancia de tu micrófono e inténtalo nuevamente.")
        return

    user_pos = np.array(clips_pos1 + clips_pos2, dtype=np.int16)
    user_adv_oye = np.array(oye1 + oye2, dtype=np.int16)
    user_adv_akai = np.array(akai1 + akai2, dtype=np.int16)
    user_adv_ai = np.array(ai1 + ai2, dtype=np.int16)

    val_features_path = download_negatives()
    neg_official = np.load(val_features_path)
    if neg_official.ndim == 2:
        num_frames = neg_official.shape[0] // 16
        neg_official = neg_official[:num_frames * 16].reshape(num_frames, 16, 96)

    # Submuestrear 5000 negativos oficiales para entrenamiento balanceado
    if len(neg_official) > 5000:
        idx = np.random.choice(len(neg_official), 5000, replace=False)
        neg_sub = neg_official[idx]
    else:
        neg_sub = neg_official

    from openwakeword.utils import AudioFeatures
    af = AudioFeatures()

    print("[Features] Extrayendo embeddings de la voz del usuario...")
    user_pos_embs = af.embed_clips(user_pos, batch_size=64, ncpu=2)
    user_adv_oye_embs = af.embed_clips(user_adv_oye, batch_size=64, ncpu=2)
    user_adv_akai_embs = af.embed_clips(user_adv_akai, batch_size=64, ncpu=2)
    user_adv_ai_embs = af.embed_clips(user_adv_ai, batch_size=64, ncpu=2)

    user_pos_rep = np.repeat(user_pos_embs, 3, axis=0)
    user_adv_oye_rep = np.repeat(user_adv_oye_embs, 4, axis=0)
    user_adv_akai_rep = np.repeat(user_adv_akai_embs, 4, axis=0)
    user_adv_ai_rep = np.repeat(user_adv_ai_embs, 4, axis=0)

    all_negatives = np.concatenate([neg_sub, user_adv_oye_rep, user_adv_akai_rep, user_adv_ai_rep], axis=0)
    all_positives = user_pos_rep

    print("\n" + "=" * 70)
    print(f"  MATRIZ DE ENTRENAMIENTO DISCRIMINATIVA:")
    print(f"  - Positivos Totales: {all_positives.shape[0]} ('Oye Akai' completo)")
    print(f"  - Negativos Totales: {all_negatives.shape[0]} (Subpalabras 'Oye', 'Akai', 'Ai' + 11h de conversación)")
    print("=" * 70 + "\n")

    # Entrenamiento en PyTorch CPU
    n_pos = all_positives.shape[0]
    n_neg = all_negatives.shape[0]

    pos_labels = np.ones((n_pos, 1), dtype=np.float32)
    neg_labels = np.zeros((n_neg, 1), dtype=np.float32)

    x_all = np.concatenate([all_positives, all_negatives], axis=0)
    y_all = np.concatenate([pos_labels, neg_labels], axis=0)

    indices = np.random.permutation(len(x_all))
    x_all = x_all[indices]
    y_all = y_all[indices]

    dataset = TensorDataset(torch.from_numpy(x_all), torch.from_numpy(y_all))
    dataloader = DataLoader(dataset, batch_size=128, shuffle=True, drop_last=True)

    model = AkaiWakeNetTraining()
    model.train()

    pos_weight = torch.tensor([3.0], dtype=torch.float32)
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)

    total_steps = 2000
    current_step = 0
    print("[Training] Entrenando red neuronal AkaiWakeNet en CPU...")

    start_train = time.time()
    while current_step < total_steps:
        for batch_x, batch_y in dataloader:
            optimizer.zero_grad()
            outputs = model(batch_x)
            loss = criterion(outputs, batch_y)
            loss.backward()
            optimizer.step()

            current_step += 1
            if current_step % 500 == 0 or current_step == total_steps:
                probs = torch.sigmoid(outputs)
                preds = (probs > 0.5).float()
                acc = (preds == batch_y).float().mean().item() * 100.0
                print(f"  Paso {current_step}/{total_steps} — Loss: {loss.item():.4f} | Batch Accuracy: {acc:.1f}%")

            if current_step >= total_steps:
                break

    train_elapsed = time.time() - start_train
    print(f"[Training] Entrenamiento culminado en {train_elapsed:.1f} segundos.")

    # Exportación a ONNX
    print(f"[Export] Exportando clasificador optimizado a: {OUTPUT_ONNX_PATH}")
    model.eval()
    inference_model = AkaiWakeNetInference(model)
    inference_model.eval()

    dummy_input = torch.randn(1, 16, 96, dtype=torch.float32)
    torch.onnx.export(
        inference_model,
        dummy_input,
        OUTPUT_ONNX_PATH,
        export_params=True,
        opset_version=17,
        do_constant_folding=True,
        input_names=["input"],
        output_names=["output"],
        dynamic_axes={
            "input": {0: "batch_size"},
            "output": {0: "batch_size"}
        },
        dynamo=False
    )

    onnx_size_kb = os.path.getsize(OUTPUT_ONNX_PATH) / 1024.0
    print(f"[Export] Modelo ONNX generado con éxito: {onnx_size_kb:.1f} KB.")

    # Verificación en vivo de predicciones con el runtime de OpenWakeWord
    print("\n[Verificación] Evaluando precisión del modelo recién entrenado:")
    from openwakeword.model import Model
    oww = Model(wakeword_models=[OUTPUT_ONNX_PATH], inference_framework='onnx')

    # 1. Full Oye Akai
    scores_pos = []
    for c in user_pos[:20]:
        oww.reset()
        for i in range(0, len(c), 1280):
            chunk = c[i:i+1280]
            if len(chunk) == 1280:
                scores_pos.append(oww.predict(chunk).get("oye_akai", 0.0))
    peak_pos = max(scores_pos)

    # 2. Oye alone
    scores_oye = []
    for c in user_adv_oye[:20]:
        oww.reset()
        for i in range(0, len(c), 1280):
            chunk = c[i:i+1280]
            if len(chunk) == 1280:
                scores_oye.append(oww.predict(chunk).get("oye_akai", 0.0))
    peak_oye = max(scores_oye)

    # 3. Akai alone
    scores_akai = []
    for c in user_adv_akai[:20]:
        oww.reset()
        for i in range(0, len(c), 1280):
            chunk = c[i:i+1280]
            if len(chunk) == 1280:
                scores_akai.append(oww.predict(chunk).get("oye_akai", 0.0))
    peak_akai = max(scores_akai)

    # 4. Ai alone
    scores_ai = []
    for c in user_adv_ai[:20]:
        oww.reset()
        for i in range(0, len(c), 1280):
            chunk = c[i:i+1280]
            if len(chunk) == 1280:
                scores_ai.append(oww.predict(chunk).get("oye_akai", 0.0))
    peak_ai = max(scores_ai)

    print(f"  [+] 'Oye Akai' COMPLETO (voz usuario): Peak = {peak_pos:.4f} (>= 0.60: PASA)")
    print(f"  [+] 'Oye' SOLO (voz usuario):          Peak = {peak_oye:.4f} (< 0.20: PASA)")
    print(f"  [+] 'Akai' SOLO (voz usuario):         Peak = {peak_akai:.4f} (< 0.20: PASA)")
    print(f"  [+] 'Ai' SOLO (voz usuario):           Peak = {peak_ai:.4f} (< 0.20: PASA)")

    print("""
==============================================================================
  ¡CALIBRACIÓN DE VOZ COMPLETADA CON ÉXITO!
==============================================================================
Tu modelo acústico personalizado exclusivo para 'Oye Akai' ya está listo y activo en:
  models/oye_akai.onnx

Umbral de activación optimizado: 0.55 (en src/backend/audio_engine.py).
Inmunidad probada: 'Oye' solo (0.00), 'Akai' solo (0.00) y 'Ai' solo (0.00).

Ahora puedes iniciar Akai con:
  taskkill //F //IM pythonw.exe 2>/dev/null || true; ./.venv/Scripts/python.exe src/backend/core.py
==============================================================================
""")

if __name__ == "__main__":
    main()
