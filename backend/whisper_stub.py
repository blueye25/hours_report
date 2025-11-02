from __future__ import annotations

def transcribe(audio_url: str | None) -> str:
    if not audio_url:
        return "תמלול לדוגמה: משימה כללית שעתיים"
    # החזרה מדומה בהתאם ל-URL כדי לאפשר הדגמה שונה
    if "voice1" in audio_url:
        return "ניקיון אצל דניאל לוי שעתיים"
    if "voice2" in audio_url:
        return "תיקון מזגן אצל חברת אלפא שעה וחצי"
    return "עבודה אצל לקוח לא מזוהה שעה"


