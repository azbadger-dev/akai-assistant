import os
import threading
import logging
import pyaudio
import numpy as np
import speech_recognition as sr
from openwakeword.model import Model

logger = logging.getLogger("AudioEngine")

class AudioEngine:
    def __init__(
        self,
        on_wake_word_callback,
        on_command_callback,
        on_timeout_callback=None,
        on_processing_callback=None,
        on_fallback_status=None,
        threshold: float = 0.55,
        max_dictation_segments: int = 15,
        phrase_time_limit: float = 45.0,
        on_dictation_cue_callback=None,
        on_dictation_state_callback=None,
    ):
        self.on_wake_word = on_wake_word_callback
        self.on_command = on_command_callback
        self.on_timeout = on_timeout_callback
        self.on_processing = on_processing_callback
        self.on_fallback_status = on_fallback_status
        self.on_dictation_cue = on_dictation_cue_callback
        self.on_dictation_state = on_dictation_state_callback
        self._is_listening = False
        self._thread = None
        self.threshold = threshold
        self.max_dictation_segments = (
            max_dictation_segments
            if isinstance(max_dictation_segments, int)
            and not isinstance(max_dictation_segments, bool)
            and max_dictation_segments >= 0
            else 15
        )
        self.phrase_time_limit = (
            float(phrase_time_limit)
            if isinstance(phrase_time_limit, (int, float))
            and not isinstance(phrase_time_limit, bool)
            and phrase_time_limit > 1.0
            else 45.0
        )
        self.is_fallback_mode = False
        self.fallback_reason = ""
        self.active_model_name = "oye_akai"
        self.is_processing_locked = False  # Candado de inmunidad de Wake Word (Spec 018)
        self._abort_listen = threading.Event()
        self._trigger_mic_event = threading.Event()
        self._is_recording = False
        self._active_source = None

    def abort_recording(self):
        """
        Cancela instantáneamente (<10 ms) la captura de micrófono y purga buffers de voz.
        Detiene el stream activo de PyAudio para desbloquear r.listen() al instante.
        """
        self._abort_listen.set()
        self.is_processing_locked = False
        if self._active_source and hasattr(self._active_source, 'stream') and self._active_source.stream:
            try:
                # Detener el stream de audio activo para forzar salida inmediata de r.listen
                if hasattr(self._active_source.stream, 'pyaudio_stream') and self._active_source.stream.pyaudio_stream:
                    self._active_source.stream.pyaudio_stream.stop_stream()
                elif hasattr(self._active_source.stream, 'stop_stream'):
                    self._active_source.stream.stop_stream()
            except Exception:
                pass
        print("[AudioEngine] Captura de micrófono abortada instantáneamente y buffers purgados.")

    def _load_wakeword_model(self):
        models_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "models"))
        custom_model = os.path.join(models_dir, 'oye_akai.onnx')

        if os.path.exists(custom_model) and os.path.getsize(custom_model) > 1024:
            try:
                print(f"[AudioEngine] Cargando modelo personalizado: {custom_model}")
                model = Model(wakeword_models=[custom_model], inference_framework='onnx')
                self.is_fallback_mode = False
                self.fallback_reason = ""
                self.active_model_name = "oye_akai"
                self.threshold = 0.55
                if self.on_fallback_status:
                    self.on_fallback_status(False, "")
                return model
            except Exception as e:
                print(f"[AudioEngine] Advertencia: Error inicializando oye_akai.onnx ({e}). Activando fallback silencioso...")

        # Fallback defensivo transparente
        print("[AudioEngine] Modo Fallback: Cargando modelo base predeterminado ('alexa')...")
        from openwakeword.utils import download_models
        download_models()
        model = Model(wakeword_models=['alexa'], inference_framework='onnx')
        self.is_fallback_mode = True
        self.fallback_reason = "Modo Fallback [Alexa] - models/oye_akai.onnx ausente o corrupto"
        self.active_model_name = "alexa"
        self.threshold = 0.82
        if self.on_fallback_status:
            self.on_fallback_status(True, self.fallback_reason)
        return model
        
    def start(self):
        self._is_listening = True
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()
        print(f"[AudioEngine] Motor OpenWakeWord iniciado ({self.active_model_name}) con consumo ~0% CPU.")

    def stop(self):
        self._is_listening = False
        self.abort_recording()
        if self._thread:
            self._thread.join(timeout=2.0)
            
    @staticmethod
    def _compute_audio_duration(audio_data) -> float:
        """Calcula la duración efectiva en segundos de un AudioData a partir de su buffer PCM."""
        if audio_data is None:
            return 0.0
        frame_data = getattr(audio_data, "frame_data", None)
        sample_rate = getattr(audio_data, "sample_rate", 0)
        sample_width = getattr(audio_data, "sample_width", 0)
        if not frame_data or not sample_rate or not sample_width or sample_rate <= 0 or sample_width <= 0:
            return 0.0
        try:
            return len(frame_data) / float(sample_rate * sample_width)
        except Exception:
            return 0.0

    def _capture_and_transcribe_batch(self, r: sr.Recognizer, segment_idx: int, calibrate: bool):
        """
        Captura un lote de hasta `phrase_time_limit` segundos, cierra `sr.Microphone()` al concluir
        la escucha (antes de transcribir o reproducir avisos) y retorna `(status, text_or_none, duration)`.
        """
        audio = None
        duration = 0.0
        try:
            try:
                with sr.Microphone() as source:
                    self._active_source = source
                    if calibrate:
                        # Calibración rápida (300ms) del ambiente acústico actual solo en el primer intento
                        r.adjust_for_ambient_noise(source, duration=0.3)
                        if self._abort_listen.is_set():
                            return "aborted", None, 0.0
                        # Piso seguro de 600.0 RMS y 1.35x sobre el ambiente actual
                        r.energy_threshold = max(600.0, r.energy_threshold * 1.35)
                        print(f"[AudioEngine] Umbral VAD activo: {r.energy_threshold:.1f} RMS (espera 10s activada)...")

                    # 10s de espera si no dice nada; captura por lote hasta phrase_time_limit (45s)
                    audio = r.listen(source, timeout=10, phrase_time_limit=self.phrase_time_limit)
            except sr.WaitTimeoutError:
                if self._abort_listen.is_set():
                    return "aborted", None, 0.0
                return "timeout", None, 0.0
            except Exception as ex:
                if self._abort_listen.is_set():
                    return "aborted", None, 0.0
                print(f"[AudioEngine] Excepción de micrófono (lote {segment_idx}): {ex}")
                logger.warning(f"[AudioEngine] Excepción de micrófono (lote {segment_idx}): {ex}")
                return "mic_error", None, 0.0
            finally:
                self._active_source = None

            if self._abort_listen.is_set():
                print("[AudioEngine] Captura abortada: buffer de audio descartado.")
                return "aborted", None, 0.0

            duration = self._compute_audio_duration(audio)
            hit_limit = duration >= (self.phrase_time_limit - 0.5)
            can_continue = self.max_dictation_segments == 0 or segment_idx < self.max_dictation_segments

            print(f"[AudioEngine] Audio capturado (lote {segment_idx}, {duration:.2f}s), transcribiendo...")
            if hit_limit and can_continue:
                if self.on_dictation_cue:
                    self.on_dictation_cue("dictation_pause", segment_idx, False, False)
                if self.on_dictation_state:
                    self.on_dictation_state("processing", segment_idx)
                elif self.on_processing:
                    self.on_processing()
            elif segment_idx >= 2:
                if self.on_dictation_state:
                    self.on_dictation_state("processing", segment_idx)
                elif self.on_processing:
                    self.on_processing()
            else:
                if self.on_processing:
                    self.on_processing()

            if self._abort_listen.is_set():
                print("[AudioEngine] Transcripción abortada: cancelando llamada STT.")
                return "aborted", None, duration

            try:
                # Usamos Google Web Speech API (gratuito, sin key)
                texto = r.recognize_google(audio, language="es-ES")
            except sr.UnknownValueError:
                if self._abort_listen.is_set():
                    return "aborted", None, duration
                print(f"[AudioEngine] No se pudo entender el audio (lote {segment_idx}).")
                return "stt_error", None, duration
            except Exception as e:
                if self._abort_listen.is_set():
                    return "aborted", None, duration
                print(f"[AudioEngine] Interrupción o error de transcripción (lote {segment_idx}): {e}")
                logger.warning(f"[AudioEngine] Interrupción o error de transcripción (lote {segment_idx}): {e}")
                return "stt_error", None, duration

            if self._abort_listen.is_set():
                return "aborted", None, duration

            clean_texto = (texto or "").strip()
            if not clean_texto:
                print(f"[AudioEngine] Transcripción vacía recibida (lote {segment_idx}).")
                return "stt_error", None, duration

            return "ok", clean_texto, duration
        finally:
            # Liberación inmediata de bytes crudos en RAM (RF-3)
            audio = None

    def _record_and_transcribe(self):
        self._abort_listen.clear()
        r = sr.Recognizer()

        # Parámetros calibrados de VAD para captura ágil de palabras cortas y relatos (HF-008, HF-011):
        # 1. pause_threshold = 4.0: Permite pausas reflexivas naturales de 4 segundos tras hablar antes de procesar el audio.
        # 2. phrase_threshold = 0.25: Permite capturar palabras cortas de una sola palabra (ej. "descansa", "ciérrate")
        #    sin descartarlas ni confundirse con ruidos transitorios.
        # 3. non_speaking_duration = 0.5: Margen de pre-roll y post-roll para capturar fonemas íntegros.
        # 4. dynamic_energy_threshold = False: Evita que el siseo de fondo relaje el umbral dinámico (causa de cuelgues de 45s).
        r.pause_threshold = 4.0
        r.phrase_threshold = 0.25
        r.non_speaking_duration = 0.5
        r.dynamic_energy_threshold = False

        print("[AudioEngine] Escuchando comando del usuario...")
        dictation_segments = []
        segment_idx = 1
        retry_used_for_current = False
        calibrated = False
        close_reason = "silence"

        try:
            while True:
                if self._abort_listen.is_set():
                    dictation_segments.clear()
                    return None

                status, texto, duration = self._capture_and_transcribe_batch(
                    r,
                    segment_idx=segment_idx,
                    calibrate=(not calibrated),
                )
                calibrated = True

                if status == "aborted" or self._abort_listen.is_set():
                    dictation_segments.clear()
                    return None

                if status == "ok" and texto:
                    dictation_segments.append(texto)
                    hit_limit = duration >= (self.phrase_time_limit - 0.5)
                    if not hit_limit:
                        close_reason = "silence"
                        break
                    if self.max_dictation_segments > 0 and len(dictation_segments) >= self.max_dictation_segments:
                        close_reason = "max_limit"
                        break

                    if self.on_dictation_cue:
                        self.on_dictation_cue("dictation_resume", segment_idx, True, True)
                    if self._abort_listen.is_set():
                        dictation_segments.clear()
                        return None

                    segment_idx += 1
                    retry_used_for_current = False
                    if self.on_dictation_state:
                        self.on_dictation_state("listening", segment_idx)
                    continue

                if status == "timeout":
                    if dictation_segments:
                        print(
                            f"[AudioEngine] Timeout en lote {segment_idx}: consolidando "
                            f"{len(dictation_segments)} segmento(s) previos."
                        )
                        close_reason = "timeout"
                        break
                    print("[AudioEngine] Timeout: No se escuchó nada (10s expirados).")
                    if self.on_timeout:
                        self.on_timeout()
                    return None

                if status == "stt_error":
                    if dictation_segments:
                        if not retry_used_for_current:
                            retry_used_for_current = True
                            if self.on_dictation_cue:
                                self.on_dictation_cue("dictation_retry", segment_idx, True, True)
                            if self._abort_listen.is_set():
                                dictation_segments.clear()
                                return None
                            if self.on_dictation_state:
                                self.on_dictation_state("listening_retry", segment_idx)
                            continue
                        print(
                            f"[AudioEngine] Fallo STT repetido en lote {segment_idx}: consolidando "
                            f"{len(dictation_segments)} segmento(s) previos."
                        )
                        close_reason = "stt_fallback"
                        break
                    if self.on_timeout:
                        self.on_timeout()
                    return None

                # status == "mic_error"
                if dictation_segments:
                    print(
                        f"[AudioEngine] Error de micrófono en lote {segment_idx}: consolidando "
                        f"{len(dictation_segments)} segmento(s) previos."
                    )
                    close_reason = "stt_fallback"
                    break
                if self.on_timeout:
                    self.on_timeout()
                return None

            if self._abort_listen.is_set() or not dictation_segments:
                dictation_segments.clear()
                return None

            seg_count = len(dictation_segments)
            consolidated = " ".join(seg for seg in dictation_segments if seg).strip()
            dictation_segments.clear()
            if not consolidated:
                return None

            if seg_count >= 2:
                logger.info(
                    f"[AudioEngine] Dictado continuo consolidado: {seg_count} lotes | "
                    f"{len(consolidated)} chars | motivo={close_reason}"
                )
                print(
                    f"[AudioEngine] Dictado continuo consolidado ({seg_count} lotes, "
                    f"{len(consolidated)} chars, motivo={close_reason})."
                )
            else:
                print(f"[AudioEngine] Usuario dijo: '{consolidated}'")

            return consolidated
        except Exception as exc:
            dictation_segments.clear()
            if not self._abort_listen.is_set():
                print(f"[AudioEngine] Error inesperado en dictado: {exc}")
                logger.warning(f"[AudioEngine] Error inesperado en dictado: {exc}")
                if self.on_timeout:
                    self.on_timeout()
            return None
        finally:
            dictation_segments.clear()
            self._active_source = None

    def trigger_auto_mic(self):
        """Dispara la captura directa de comando sincronizada en el hilo de audio principal (cero colisiones Win32/PortAudio)."""
        if getattr(self, "_is_recording", False):
            return
        self.is_processing_locked = True
        self._trigger_mic_event.set()

    def _execute_recording_cycle(self, stream, model):
        """Ejecuta de forma secuencial y segura el ciclo de grabación y transcripción liberando el stream de OpenWakeWord."""
        try:
            stream.stop_stream()
        except Exception:
            pass

        self._is_recording = True
        comando = None
        try:
            comando = self._record_and_transcribe()
            if comando and not self._abort_listen.is_set():
                self.on_command(comando)
        finally:
            self._is_recording = False
            if not comando or self._abort_listen.is_set():
                self.is_processing_locked = False

        # Reanudar la escucha del Wake Word
        try:
            model.reset()
            stream.start_stream()
            # Descartar audio acumulado durante la transcripción o síntesis
            while stream.get_read_available() > 0:
                stream.read(stream.get_read_available(), exception_on_overflow=False)
        except Exception:
            pass
        print(f"[AudioEngine] Escuchando Wake Word ('{self.active_model_name}', umbral {self.threshold:.2f})...")

    def _listen_loop(self):
        audio = None
        stream = None
        try:
            model = self._load_wakeword_model()

            audio = pyaudio.PyAudio()
            stream = audio.open(format=pyaudio.paInt16, 
                                channels=1, 
                                rate=16000, 
                                input=True, 
                                frames_per_buffer=1280)

            print(f"[AudioEngine] Escuchando Wake Word ('{self.active_model_name}', umbral {self.threshold:.2f})...")
            
            while self._is_listening:
                if self._trigger_mic_event.is_set():
                    self._trigger_mic_event.clear()
                    print("[AudioEngine] Activación manual de micrófono solicitada.")
                    intercepted = bool(self.on_wake_word())
                    if intercepted:
                        continue
                    self._execute_recording_cycle(stream, model)
                    continue

                data = stream.read(1280, exception_on_overflow=False)
                audio_data = np.frombuffer(data, dtype=np.int16)
                
                prediction = model.predict(audio_data)
                
                for mdl, score in prediction.items():
                    if score >= self.threshold:
                        if self.is_processing_locked:
                            try:
                                model.reset()
                            except Exception:
                                pass
                            msg = f"[AudioEngine] Wake Word detectado ({mdl}: {score:.2f}) descartado (is_processing_locked=True)."
                            print(msg)
                            logger.info(msg)
                            break

                        print(f"[AudioEngine] ¡Wake Word detectado! ({mdl}: {score:.2f} >= {self.threshold:.2f})")
                        intercepted = bool(self.on_wake_word())
                        if intercepted:
                            try:
                                model.reset()
                            except Exception:
                                pass
                            break
                        self._execute_recording_cycle(stream, model)
                        break
                        
        except Exception as e:
            print(f"[AudioEngine] Error crítico: {e}")
        finally:
            if stream:
                try:
                    stream.stop_stream()
                    stream.close()
                except Exception:
                    pass
            if audio:
                try:
                    audio.terminate()
                except Exception:
                    pass
