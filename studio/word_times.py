"""Exact word timings for captions (like ai-videos' align_lines.py, using Whisper).

word_starts(wav, script, n_caption_words, lang) -> list of start times (s) for each caption word, or None.

Whisper (faster-whisper "small", CPU, int8) transcribes the line with word timestamps, using the script as a
prompt. Caption words (Roman Urdu or English) are mapped onto the transcript by their position in the text,
so the yellow highlight lands on each word as it is spoken. Results are cached next to the voice line
(<line>.words.json), so each line is only aligned once.
"""
import json, os

_MODEL = None


def _model():
    global _MODEL
    if _MODEL is None:
        from faster_whisper import WhisperModel
        _MODEL = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 4)
    return _MODEL


def _whisper_words(wav, script, lang):
    cache = wav[:-4] + ".words.json"
    if os.path.exists(cache):
        return json.load(open(cache))
    import numpy as np, soundfile as sf
    a, sr = sf.read(wav, dtype="float32")
    if a.ndim > 1:
        a = a.mean(axis=1)
    if sr != 16000:  # whisper wants 16 kHz; simple linear resample (voice lines are short)
        n = int(len(a) * 16000 / sr)
        a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)
    segs, _ = _model().transcribe(a, language=lang, word_timestamps=True, initial_prompt=script,
                                  beam_size=5, vad_filter=False, condition_on_previous_text=False)
    words = [{"w": w.word.strip(), "s": float(w.start), "e": float(w.end)} for seg in segs for w in (seg.words or []) if w.word.strip()]
    json.dump(words, open(cache, "w"), ensure_ascii=False)
    return words


def word_starts(wav, script, caption_words, lang="hi", duration=None):
    try:
        ww = _whisper_words(wav, script, lang)
    except Exception as e:  # no model, no network: fall back to the estimate
        print("    word timing skipped:", e)
        return None
    if len(ww) < 2 or not caption_words:
        return None
    # position of each whisper word along the transcript (by characters), with its start time
    lens = [max(len(w["w"]), 1) for w in ww]
    tot = float(sum(lens))
    pos, acc = [], 0.0
    for L in lens:
        pos.append(acc / tot)
        acc += L
    times = [w["s"] for w in ww]
    # position of each caption word along the caption text
    clens = [len(w) + 1 for w in caption_words]
    ctot = float(sum(clens))
    out, acc = [], 0.0
    for L in clens:
        f = acc / ctot
        acc += L
        # interpolate the time at fraction f
        k = 0
        while k + 1 < len(pos) and pos[k + 1] <= f:
            k += 1
        if k + 1 < len(pos):
            a, b = pos[k], pos[k + 1]
            t = times[k] + (times[k + 1] - times[k]) * ((f - a) / (b - a) if b > a else 0)
        else:
            t = times[k] + (f - pos[k]) * tot / max(tot, 1) * (ww[-1]["e"] - times[k])
        out.append(t)
    # monotonic, inside the line
    end = duration if duration else ww[-1]["e"]
    for i in range(1, len(out)):
        out[i] = max(out[i], out[i - 1] + 0.05)
    return [min(max(t, 0.0), max(end - 0.05, 0.0)) for t in out]
