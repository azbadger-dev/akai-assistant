"""Offline unit tests for `src/backend/fastpath_audio_cache.py` (Spec 032).

Uses exclusively Python's standard-library `unittest` and `unittest.mock`.
"""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

import fastpath_audio_cache
from fastpath_audio_cache import FastPathAudioCache, build_cache_filename


class _FakeCommunicateOk:
    def __init__(self, text: str, voice: str, **kwargs) -> None:
        self.voice = voice

    async def stream(self):
        yield {"type": "audio", "data": b"ID3" + b"\x11" * 160}


class _FakeCommunicateFail:
    def __init__(self, text: str, voice: str, **kwargs) -> None:
        pass

    async def stream(self):
        raise RuntimeError("Network unreachable")
        yield {}  # pragma: no cover


class TestFastPathAudioCache(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.cache_dir = os.path.join(self._tmp.name, "cached_fastpath")
        self.cache = FastPathAudioCache(cache_dir=self.cache_dir)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_synthesize_and_cache_atomic_and_resolve(self) -> None:
        fname = build_cache_filename("routine", "Modo Estudio")
        self.assertEqual(fname, "routine_modo_estudio.mp3")

        with patch.object(fastpath_audio_cache.edge_tts, "Communicate", _FakeCommunicateOk):
            res = self.cache.synthesize_and_cache("Listo, preparando modo estudio.", fname)

        self.assertEqual(res, fname)
        resolved = self.cache.resolve_valid_audio_path(fname)
        self.assertIsNotNone(resolved)
        assert resolved is not None
        self.assertTrue(os.path.isfile(resolved))
        self.assertGreater(os.path.getsize(resolved), 100)

    def test_network_failure_returns_none_silently(self) -> None:
        with patch.object(fastpath_audio_cache.edge_tts, "Communicate", _FakeCommunicateFail):
            res = self.cache.synthesize_and_cache("Hola", "app_fail.mp3", timeout_s=2.0)
        self.assertIsNone(res)
        self.assertIsNone(self.cache.resolve_valid_audio_path("app_fail.mp3"))

    def test_remove_blocks_path_traversal(self) -> None:
        outside = os.path.join(self._tmp.name, "outside.mp3")
        with open(outside, "wb") as f:
            f.write(b"ID3" + b"\x00" * 150)

        self.assertFalse(self.cache.remove_cached_audio("../outside.mp3"))
        self.assertFalse(self.cache.remove_cached_audio(r"..\outside.mp3"))
        self.assertFalse(self.cache.remove_cached_audio("sub/file.mp3"))
        self.assertTrue(os.path.isfile(outside))

    def test_lru_eviction_respects_file_count_and_touch(self) -> None:
        os.makedirs(self.cache_dir, exist_ok=True)
        limited_cache = FastPathAudioCache(cache_dir=self.cache_dir, max_files=3, max_bytes=10 * 1024 * 1024)

        names = ["a.mp3", "b.mp3", "c.mp3", "d.mp3"]
        base_ns = 1_700_000_000_000_000_000
        for idx, name in enumerate(names):
            fpath = os.path.join(self.cache_dir, name)
            with open(fpath, "wb") as f:
                f.write(b"ID3" + b"\x00" * 120)
            ts = base_ns + (idx * 1_000_000_000)
            os.utime(fpath, ns=(ts, ts))

        # Simular hit reciente en 'a.mp3' -> ahora 'b.mp3' es la más antigua
        a_path = os.path.join(self.cache_dir, "a.mp3")
        os.utime(a_path, ns=(base_ns + 10_000_000_000, base_ns + 10_000_000_000))

        removed = limited_cache.enforce_lru_quota()
        self.assertEqual(removed, ["b.mp3"])
        self.assertFalse(os.path.exists(os.path.join(self.cache_dir, "b.mp3")))
        self.assertTrue(os.path.exists(a_path))

    def test_lru_eviction_respects_byte_quota(self) -> None:
        os.makedirs(self.cache_dir, exist_ok=True)
        byte_cache = FastPathAudioCache(cache_dir=self.cache_dir, max_files=50, max_bytes=1024)
        base_ns = 1_700_000_000_000_000_000
        for idx, name in enumerate(("old.mp3", "mid.mp3", "new.mp3")):
            fpath = os.path.join(self.cache_dir, name)
            with open(fpath, "wb") as f:
                f.write(b"X" * 600)
            ts = base_ns + (idx * 1_000_000_000)
            os.utime(fpath, ns=(ts, ts))

        removed = byte_cache.enforce_lru_quota()
        self.assertEqual(removed, ["old.mp3", "mid.mp3"])
        self.assertTrue(os.path.exists(os.path.join(self.cache_dir, "new.mp3")))


if __name__ == "__main__":
    unittest.main()
