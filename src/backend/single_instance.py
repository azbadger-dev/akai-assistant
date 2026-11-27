import ctypes
import os
import socket
import sys
import threading
import time

class SingleInstanceManager:
    """
    Gestor de Instancia Única para Akai OS Assistant.
    Utiliza un Mutex Win32 nativo a nivel de sistema para exclusión mutua,
    y un canal Named Pipe Win32 (con fallback a socket loopback TCP) para
    recibir señales de activación (WAKE_LISTENING) desde procesos secundarios.
    """
    def __init__(self, on_wake_callback=None):
        self.on_wake_callback = on_wake_callback
        self.mutex_handle = None
        self.is_primary = False
        self._stop_event = threading.Event()
        self._pipe_handle = None
        self._server_socket = None
        self._threads = []
        self.pipe_name = r"\\.\pipe\Akai_IPC_SingleInstance"
        self.socket_port = 49888
        self._last_wake_time = 0.0
        self._debounce_seconds = 3.0

    def acquire_mutex(self) -> bool:
        """
        Intenta adquirir el Mutex Win32 único.
        Retorna True si este proceso es la instancia principal (primer proceso).
        Retorna False si ya existe otra instancia activa.
        """
        kernel32 = ctypes.windll.kernel32
        ERROR_ALREADY_EXISTS = 183

        # Intentar crear Mutex en espacio Global
        name = r"Global\Akai_OS_Assistant_SingleInstance_Mutex"
        self.mutex_handle = kernel32.CreateMutexW(None, False, name)
        last_err = kernel32.GetLastError()

        # Si falla por privilegios restringidos, recurrir a Local
        if not self.mutex_handle or self.mutex_handle == 0:
            name = r"Local\Akai_OS_Assistant_SingleInstance_Mutex"
            self.mutex_handle = kernel32.CreateMutexW(None, False, name)
            last_err = kernel32.GetLastError()

        if last_err == ERROR_ALREADY_EXISTS:
            if self.mutex_handle and self.mutex_handle != 0:
                kernel32.CloseHandle(self.mutex_handle)
                self.mutex_handle = None
            self.is_primary = False
            return False

        if self.mutex_handle and self.mutex_handle != 0:
            self.is_primary = True
            return True

        self.is_primary = False
        return False

    def send_wake_signal(self) -> bool:
        """
        Invocado por procesos secundarios para notificar a la instancia principal
        que despierte a modo LISTENING. Retorna True si la señal fue recibida (<50ms).
        """
        # 1. Intentar comunicación ultrarrápida vía Win32 Named Pipe (CallNamedPipeW)
        try:
            kernel32 = ctypes.windll.kernel32
            out_buf = ctypes.create_string_buffer(64)
            bytes_read = ctypes.c_ulong(0)
            in_data = b"WAKE_LISTENING\n"

            success = kernel32.CallNamedPipeW(
                self.pipe_name,
                in_data,
                len(in_data),
                out_buf,
                64,
                ctypes.byref(bytes_read),
                300  # 300 ms timeout
            )
            if success and bytes_read.value > 0:
                resp = out_buf.raw[:bytes_read.value]
                if b"ACK" in resp:
                    return True
        except Exception:
            pass

        # 2. Fallback transparente a socket loopback TCP
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.3)
                s.connect(("127.0.0.1", self.socket_port))
                s.sendall(b"WAKE_LISTENING\n")
                data = s.recv(64)
                if b"ACK" in data:
                    return True
        except Exception:
            pass

        return False

    def start_listener(self, on_wake_callback=None):
        """Inicia los oyentes en segundo plano (Named Pipe y Socket) en la instancia primaria."""
        if on_wake_callback:
            self.on_wake_callback = on_wake_callback

        t_pipe = threading.Thread(target=self._named_pipe_loop, daemon=True, name="AkaiNamedPipeListener")
        t_sock = threading.Thread(target=self._socket_loop, daemon=True, name="AkaiSocketListener")
        self._threads.extend([t_pipe, t_sock])
        t_pipe.start()
        t_sock.start()

    def _trigger_wake(self):
        now = time.time()
        if now - self._last_wake_time < self._debounce_seconds:
            print(f"[SingleInstance] Señal de activación descartada por debounce (<{self._debounce_seconds}s)")
            return
        self._last_wake_time = now

        if self.on_wake_callback:
            try:
                self.on_wake_callback()
            except Exception as e:
                print(f"[SingleInstance] Error en callback de activación: {e}")

    def _named_pipe_loop(self):
        kernel32 = ctypes.windll.kernel32
        PIPE_ACCESS_DUPLEX = 0x00000003
        PIPE_TYPE_MESSAGE = 0x00000004
        PIPE_READMODE_MESSAGE = 0x00000002
        PIPE_WAIT = 0x00000000
        PIPE_UNLIMITED_INSTANCES = 255
        ERROR_PIPE_CONNECTED = 535

        while not self._stop_event.is_set():
            pipe = kernel32.CreateNamedPipeW(
                self.pipe_name,
                PIPE_ACCESS_DUPLEX,
                PIPE_TYPE_MESSAGE | PIPE_READMODE_MESSAGE | PIPE_WAIT,
                PIPE_UNLIMITED_INSTANCES,
                512, 512, 100, None
            )
            if pipe == -1 or pipe == 0:
                time.sleep(0.1)
                continue

            self._pipe_handle = pipe
            connected = kernel32.ConnectNamedPipe(pipe, None)
            if not connected:
                if kernel32.GetLastError() == ERROR_PIPE_CONNECTED:
                    connected = True

            if connected and not self._stop_event.is_set():
                buf = ctypes.create_string_buffer(512)
                bytes_read = ctypes.c_ulong(0)
                if kernel32.ReadFile(pipe, buf, 512, ctypes.byref(bytes_read), None):
                    msg = buf.raw[:bytes_read.value].decode('utf-8', errors='ignore')
                    if "WAKE_LISTENING" in msg:
                        ack = b"ACK\n"
                        bytes_written = ctypes.c_ulong(0)
                        kernel32.WriteFile(pipe, ack, len(ack), ctypes.byref(bytes_written), None)
                        kernel32.FlushFileBuffers(pipe)
                        threading.Thread(target=self._trigger_wake, daemon=True).start()

            kernel32.DisconnectNamedPipe(pipe)
            kernel32.CloseHandle(pipe)

    def _socket_loop(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", self.socket_port))
            s.listen(5)
            s.settimeout(1.0)
            self._server_socket = s

            while not self._stop_event.is_set():
                try:
                    conn, _ = s.accept()
                except socket.timeout:
                    continue
                except Exception:
                    break

                try:
                    with conn:
                        conn.settimeout(0.5)
                        data = conn.recv(512)
                        if b"WAKE_LISTENING" in data:
                            conn.sendall(b"ACK\n")
                            threading.Thread(target=self._trigger_wake, daemon=True).start()
                except Exception:
                    pass
        except Exception as e:
            # Fallback silencioso si el puerto ya está en uso
            pass

    def release(self):
        """Libera de forma ordenada los canales IPC y el Mutex Win32."""
        self._stop_event.set()
        kernel32 = ctypes.windll.kernel32

        if self._server_socket:
            try:
                self._server_socket.close()
            except Exception:
                pass
            self._server_socket = None

        if self.mutex_handle and self.mutex_handle != 0:
            try:
                kernel32.CloseHandle(self.mutex_handle)
            except Exception:
                pass
            self.mutex_handle = None
