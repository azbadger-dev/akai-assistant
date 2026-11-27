import os
import threading
import logging
import pyaudio
import numpy as np
import speech_recognition as sr
from openwakeword.model import Model

logger = logging.getLogger("AudioEngine")

class AudioEngine:
    def __init__(self, on_wake_word_callback, on_command_callback, on_timeout_callback=None, on_processing_callback=None, on_fallback_status=None, threshold: float = 0.55):
        self.on_wake_word = on_wake_word_callback
        self.on_command = on_command_callback
        self.on_timeout = on_timeout_callback
        self.on_processing = on_processing_callback
        self.on_fallback_status = on_fallback_status
        self._is_listening = False
        self._thread = None
        self.threshold = threshold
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
        try:
            with sr.Microphone() as source:
                self._active_source = source
                # Calibración rápida (300ms) del ambiente acústico actual (música, ventiladores, tecleo)
                # para que el ruido de fondo NUNCA se confunda con voz humana y el usuario disponga
                # de los 10 segundos completos de timeout mientras piensa su orden.
                r.adjust_for_ambient_noise(source, duration=0.3)
                if self._abort_listen.is_set():
                    return None

                # Piso seguro de 600.0 RMS y 1.35x sobre el ambiente actual
                r.energy_threshold = max(600.0, r.energy_threshold * 1.35)
                print(f"[AudioEngine] Umbral VAD activo: {r.energy_threshold:.1f} RMS (espera 10s activada)...")

                try:
                    # 10s de espera si no dice nada; captura extendida hasta 45 segundos
                    audio = r.listen(source, timeout=10, phrase_time_limit=45)
                    if self._abort_listen.is_set():
                        print("[AudioEngine] Captura abortada: buffer de audio descartado.")
                        return None

                    print("[AudioEngine] Audio capturado, transcribiendo...")
                    if self.on_processing:
                        self.on_processing()

                    if self._abort_listen.is_set():
                        print("[AudioEngine] Transcripción abortada: cancelando llamada STT.")
                        return None

                    # Usamos Google Web Speech API (gratuito, sin key) para el MVP
                    texto = r.recognize_google(audio, language="es-ES")
                    if self._abort_listen.is_set():
                        return None

                    print(f"[AudioEngine] Usuario dijo: '{texto}'")
                    return texto
                except sr.WaitTimeoutError:
                    if not self._abort_listen.is_set():
                        print("[AudioEngine] Timeout: No se escuchó nada (10s expirados).")
                        if self.on_timeout:
                            self.on_timeout()
                except sr.UnknownValueError:
                    if not self._abort_listen.is_set():
                        print("[AudioEngine] No se pudo entender el audio.")
                        if self.on_timeout:
                            self.on_timeout()
                except Exception as e:
                    if not self._abort_listen.is_set():
                        print(f"[AudioEngine] Interrupción o error de transcripción: {e}")
                        logger.warning(f"[AudioEngine] Interrupción o error de transcripción: {e}")
                        if self.on_timeout:
                            self.on_timeout()
        except Exception as ex:
            if not self._abort_listen.is_set():
                print(f"[AudioEngine] Excepción de micrófono: {ex}")
                logger.warning(f"[AudioEngine] Excepción de micrófono: {ex}")
                if self.on_timeout:
                    self.on_timeout()
        finally:
            self._active_source = None

        return None
        
    def trigger_auto_mic(self):
        """Dispara la captura directa de comando sincronizada en el hilo de audio principal (cero colisiones Win32/PortAudio)."""
        if getattr(self, "_is_recording", False):
            return
        self._trigger_mic_event.set()

    def _execute_recording_cycle(self, stream, model):
        """Ejecuta de forma secuencial y segura el ciclo de grabación y transcripción liberando el stream de OpenWakeWord."""
        try:
            stream.stop_stream()
        except Exception:
            pass

        self._is_recording = True
        try:
            comando = self._record_and_transcribe()
            if comando and not self._abort_listen.is_set():
                self.on_command(comando)
        finally:
            self._is_recording = False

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
