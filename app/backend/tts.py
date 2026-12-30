# -*- coding: utf-8 -*-
"""Synthèse vocale locale (SAPI Windows, voix française Hortense) — Projet H.
Génère un fichier WAV lisible par le navigateur pour la synchronisation labiale.
"""
import hashlib
import time
import wave

from . import config


def synthesize(text, force_voice=None):
    text = (text or "").strip()
    if not text:
        return {"ok": False, "error": "Texte vide", "audio_url": None, "duration_s": 0.0}
    key = hashlib.md5((text + "|" + (force_voice or "") + "|v2").encode("utf-8")).hexdigest()[:12]
    filename = f"speech_{key}.wav"
    path = config.AUDIO_DIR / filename
    if path.exists() and path.stat().st_size > 1000:
        with wave.open(str(path), "rb") as w:
            dur = round(w.getnframes() / float(w.getframerate() or 1), 2)
        return {"ok": True, "audio_url": f"/api/audio/{filename}", "filename": filename, "duration_s": dur,
                "voice": "Microsoft Hortense (SAPI)", "cached": True}
    t0 = time.perf_counter()
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        try:
            voice = win32com.client.Dispatch("SAPI.SpVoice")
            voices = voice.GetVoices()
            selected = None
            for i in range(voices.Count):
                v = voices.Item(i)
                desc = v.GetDescription()
                if force_voice and force_voice.lower() in desc.lower():
                    selected = (v, desc)
                    break
                if "Hortense" in desc or "French" in desc or "Français" in desc:
                    selected = (v, desc)
                    break
            if selected:
                voice.Voice = selected[0]
                voice_name = selected[1]
            else:
                voice_name = voices.Item(0).GetDescription() if voices.Count else "voix par défaut"
            voice.Rate = 1
            voice.Volume = 100
            stream = win32com.client.Dispatch("SAPI.SpFileStream")
            stream.Open(str(path), 3, False)  # SSFMCreateForWrite = 3
            voice.AudioOutputStream = stream
            voice.Speak(text)
            stream.Close()
        finally:
            pythoncom.CoUninitialize()
        if not path.exists():
            raise RuntimeError("Fichier WAV non généré")
        with wave.open(str(path), "rb") as w:
            dur = round(w.getnframes() / float(w.getframerate() or 1), 2)
        return {"ok": True, "audio_url": f"/api/audio/{filename}", "filename": filename, "duration_s": dur,
                "voice": voice_name, "cached": False, "synth_s": round(time.perf_counter() - t0, 2)}
    except Exception as exc:
        return {"ok": False, "error": str(exc), "audio_url": None, "duration_s": 0.0,
                "voice": None, "synth_s": round(time.perf_counter() - t0, 2)}
