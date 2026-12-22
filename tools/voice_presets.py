"""App-specific speech directions on VOICEVOX. No replacement of user text."""
from typing import NamedTuple

PLAYFUL = "メスガキ風"
SOURCE = "四国めたん"
SAMPLE = "ふふん、また私の勝ち！　ねえ、もう一回やってみる？"


class Delivery(NamedTuple):
    base: str
    speed: float
    pitch: float
    intonation: float
    pause: float
    ending_pitch: float
    ending_duration: float


DELIVERIES = {
    "からかい": Delivery("ツンツン", 1.08, .105, 1.14, .94, .16, 1.26),
    "強気": Delivery("ツンツン", 1.16, .072, 1.22, .75, -.07, .88),
    "得意げ": Delivery("ノーマル", 1.02, .122, 1.10, 1.12, .06, 1.16),
}


def adjust(query, delivery):
    """Change the contour at pauses, preserving the original reading and unvoiced sounds."""
    query.update(speedScale=delivery.speed, pitchScale=delivery.pitch,
                 intonationScale=delivery.intonation)
    phrases = query["accent_phrases"]
    for index, phrase in enumerate(phrases):
        pause = phrase.get("pause_mora")
        question = phrase.get("is_interrogative", False)
        if pause:
            pause["vowel_length"] *= delivery.pause
        if not (pause or question or index == len(phrases)-1):
            continue
        sounded = [m for m in phrase["moras"] if m["pitch"] > 0]
        if not sounded:
            continue
        tail = sounded[-1]
        # The engine adds its own upward inflection for questions.
        shift = delivery.ending_pitch * (.35 if question else 1)
        tail["pitch"] += shift
        tail["vowel_length"] *= delivery.ending_duration
        if len(sounded)>1:
            sounded[-2]["pitch"] -= .35*shift
