"""Filtros léxicos puros de intención verbal (RF-30 / HF-010)."""

from __future__ import annotations

import re


def is_standby_command(texto: str) -> bool:
    """
    Determina con alta precisión si una locución es un comando verbal de Standby (RF-30).
    Aplica una guarda estricta de longitud, depuración de muletillas de cortesía
    ('por favor', 'gracias', 'ya', 'porfa') y coincidencia sobre un conjunto cerrado de
    frases e intenciones directas para evitar falsos positivos cuando verbos comunes
    ('salir', 'cerrar', 'cancelar', 'duerme') se usan dentro de conversaciones casuales.
    """
    if not texto:
        return False

    raw_clean = re.sub(r"[^\w\s]", "", texto.strip().lower())
    raw_words = raw_clean.split()

    # Guarda 1: Comandos de reposo con o sin cortesías nunca superan 7 palabras
    if not raw_words or len(raw_words) > 7:
        return False

    # Depuración de muletillas de cortesía y negaciones previas comunes (HF-010)
    fillers = [
        r"\bpor favor\b", r"\bporfa\b", r"\bpor favorcito\b",
        r"\bgracias\b", r"\bmuchas gracias\b",
        r"\bno no\b", r"\bno\b",
        r"\bya\b", r"\bbueno\b", r"\bok\b", r"\bokay\b",
        r"\bpuedes\b", r"\bpodrías\b", r"\bpodrias\b",
    ]
    core_text = raw_clean
    for pattern in fillers:
        core_text = re.sub(pattern, "", core_text)

    core_words = core_text.split()
    if not core_words or len(core_words) > 5:
        return False

    clean_phrase = " ".join(core_words)

    # Frases exactas de reposo reconocidas (1 a 5 palabras núcleo)
    exact_standby_phrases = {
        # Modos directos
        "stand by", "standby", "modo de espera", "modo espera", "modo reposo", "modo descanso", "entra en reposo",
        "a reposo", "reposo", "en reposo", "entra en modo de espera", "entra a modo de espera",
        "ponte en modo de espera", "ponte en espera", "ponte en reposo",
        # Descanso y sueño
        "descansa", "descansar", "a dormir", "vete a dormir", "ve a dormir", "dormir", "dormirte", "duérmete", "duermete", "duerme",
        # Cierre y despedida
        "hasta luego", "adiós", "adios", "chao", "chau", "nos vemos",
        # Acciones de ocultamiento
        "ocúltate", "ocultate", "ocultarte", "escóndete", "escondete", "esconderte", "esconde",
        "ciérrate", "cierrate", "ciérrete", "cierrete", "cerrarte", "apágate", "apagate", "apagarte",
        # Acciones monosilábicas o directas individuales
        "salir", "cierra", "cerrar", "cancela", "cancelar", "cierra la ventana", "cierra ventana",
        # Combinaciones explícitas con invocación 'akai'
        "cierra akai", "cerrar akai", "apágate akai", "apagate akai",
        "descansa akai", "descansar akai", "duérmete akai", "duermete akai",
        "ocúltate akai", "ocultate akai", "cancela akai", "cancelar akai",
    }

    if clean_phrase in exact_standby_phrases:
        return True

    # Comandos prefijados o sufijados con el nombre del asistente (ej. 'akai descansa')
    if core_words[0] == "akai" and " ".join(core_words[1:]) in exact_standby_phrases:
        return True
    if core_words[-1] == "akai" and " ".join(core_words[:-1]) in exact_standby_phrases:
        return True

    return False
