"""Unit tests for `src/backend/intent_filters.py` and `instant_ack.detect_speech_language` (Spec 031).

Uses exclusively Python's standard-library `unittest` (`0` external deps).
"""

import os
import sys
import unittest

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BACKEND_DIR = os.path.join(_REPO_ROOT, "src", "backend")
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from instant_ack import detect_speech_language
from intent_filters import is_standby_command


class TestStandbyCommandFilter(unittest.TestCase):
    def test_empty_and_none_inputs(self) -> None:
        self.assertFalse(is_standby_command(""))
        self.assertFalse(is_standby_command("   \t\n "))
        self.assertFalse(is_standby_command(None))  # type: ignore[arg-type]

    def test_exact_standby_commands(self) -> None:
        exact_cases = [
            "descansa",
            "modo de espera",
            "ciérrate",
            "salir",
            "stand by",
            "standby",
            "hasta luego",
            "ocúltate",
            "cierra la ventana",
            "  ¡Descansa!  ",
        ]
        for phrase in exact_cases:
            with self.subTest(phrase=phrase):
                self.assertTrue(is_standby_command(phrase))

    def test_courtesy_and_negation_fillers(self) -> None:
        filler_cases = [
            "por favor descansa",
            "no no ya cierrate porfa",
            "gracias adiós",
            "ok bueno descansa",
            "puedes cerrar",
            "podrías apágate",
        ]
        for phrase in filler_cases:
            with self.subTest(phrase=phrase):
                self.assertTrue(is_standby_command(phrase))

    def test_akai_prefix_and_suffix(self) -> None:
        akai_cases = [
            "akai descansa",
            "duermete akai",
            "por favor akai descansa",
            "akai modo de espera",
            "descansa akai porfa",
        ]
        for phrase in akai_cases:
            with self.subTest(phrase=phrase):
                self.assertTrue(is_standby_command(phrase))

    def test_rejects_long_phrases_and_casual_false_positives(self) -> None:
        rejected_cases = [
            # > 7 palabras brutas
            "por favor akai ya vete a dormir ahorita mismo",
            # > 5 palabras núcleo
            "entra en el modo de espera ahora",
            # Solo muletillas o invocación
            "por favor muchas gracias",
            "akai",
            "no no ya",
            # Conversaciones casuales con verbos de cierre/salida/sueño
            "quiero salir a caminar",
            "tengo que cerrar la puerta",
            "no puedo dormir bien hoy",
            "voy a cancelar el pedido",
            "akai vamos a salir",
            "dime a qué hora puedes cerrar",
        ]
        for phrase in rejected_cases:
            with self.subTest(phrase=phrase):
                self.assertFalse(is_standby_command(phrase))


class TestDetectSpeechLanguage(unittest.TestCase):
    def test_empty_and_punctuation_default_to_spanish(self) -> None:
        self.assertEqual(detect_speech_language(""), "es-ES")
        self.assertEqual(detect_speech_language("   \r\n "), "es-ES")
        self.assertEqual(detect_speech_language(None), "es-ES")  # type: ignore[arg-type]
        self.assertEqual(detect_speech_language("... ¡!"), "es-ES")

    def test_spanish_with_and_without_accents(self) -> None:
        self.assertEqual(detect_speech_language("Hola, ¿cómo estás hoy?"), "es-ES")
        self.assertEqual(detect_speech_language("listo claro ya voy para allá"), "es-ES")
        self.assertEqual(detect_speech_language("buenos dias como va todo"), "es-ES")

    def test_technical_spanglish_stays_spanish(self) -> None:
        spanglish_cases = [
            "hice un pull request en el repo",
            "voy a hacer merge del branch en github",
            "revisa el commit y el log porfa",
            "ya quedo el deploy en production",
        ]
        for phrase in spanglish_cases:
            with self.subTest(phrase=phrase):
                self.assertEqual(detect_speech_language(phrase), "es-ES")

    def test_short_pure_english_switches_to_en_us(self) -> None:
        self.assertEqual(detect_speech_language("hello there"), "en-US")
        self.assertEqual(detect_speech_language("already saved in memory"), "en-US")
        self.assertEqual(detect_speech_language("thanks you are welcome"), "en-US")
        # Una sola palabra en inglés no debe conmutar
        self.assertEqual(detect_speech_language("hello"), "es-ES")

    def test_predominant_english_with_minor_spanish_switches_to_en_us(self) -> None:
        # en_score >= es_score * 2 and en_score >= 3
        mixed = "the chat is already saved in memory para you"
        self.assertEqual(detect_speech_language(mixed), "en-US")


if __name__ == "__main__":
    unittest.main()
