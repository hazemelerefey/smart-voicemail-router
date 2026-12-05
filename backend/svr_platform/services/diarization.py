"""Offline CPU speaker diarization and turn-by-turn STT for specialist callbacks."""

from __future__ import annotations

import io
import logging
import wave
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from scipy.fft import dct
from sklearn.cluster import AgglomerativeClustering

from .intake import decode_to_wav_16k_mono
from .llm_guard import sanitize_ar_en_text, strip_acoustic_markers
from .stt import BaseSTTService, _wav_bytes_to_float32, normalize_wav_16k_loudness, run_offline_silero_vad
from .text_norm import normalize_transcript

logger = logging.getLogger("svr_platform.diarization")

TARGET_SAMPLE_RATE = 16000
MAX_TURN_SECONDS = 28.0  # Keep every turn safely inside Cohere Arabic 30s limit
MIN_TURN_SECONDS = 0.30
MIN_PAUSE_SPLIT_SECONDS = 0.28
SAME_SPEAKER_MERGE_GAP_SECONDS = 0.65

_SPECIALIST_CUES: tuple[str, ...] = (
    "اهلا بحضرتك",
    "اهلا وسهلا",
    "صباح الخير",
    "مساء الخير",
    "خدمة العملاء",
    "فريق الدعم",
    "معاك",
    "تحت امرك",
    "ممكن رقم",
    "ممكن تأكد",
    "اتفضل",
    "جرب معايا",
    "هراجع",
    "عملت تنشيط",
    "تم حل",
    "مشكور لتواصلك",
    "اي خدمة تانية",
    "بنتابع معاك",
    "hello this is",
    "how can i help",
    "let me check",
)

_CUSTOMER_CUES: tuple[str, ...] = (
    "عندي مشكلة",
    "النت فصل",
    "النت بطيء",
    "الشبكة واقعة",
    "مفيش شبكة",
    "الرصيد اتخصم",
    "الفاتورة عالية",
    "التطبيق مش شغال",
    "بقالي",
    "عايز الغي",
    "مش عارف",
    "محدش رد",
    "my internet",
    "my bill",
    "no signal",
)


@dataclass
class DiarizedTurn:
    speaker_id: str
    role: str
    start_s: float
    end_s: float
    text: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "speaker_id": self.speaker_id,
            "role": self.role,
            "start_s": round(self.start_s, 2),
            "end_s": round(self.end_s, 2),
            "text": self.text,
        }


@dataclass
class DiarizationResult:
    segments: list[DiarizedTurn] = field(default_factory=list)
    full_transcript: str = ""
    speaker_count: int = 1
    duration_seconds: float = 0.0


def _encode_pcm_slice_to_wav(pcm_slice: np.ndarray, sr: int) -> bytes:
    clipped = np.clip(pcm_slice, -1.0, 1.0)
    pcm_i16 = (clipped * 32767.0).astype(np.int16).tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm_i16)
    return buf.getvalue()


def _split_internal_pauses(
    pcm_f32: np.ndarray,
    intervals: list[tuple[int, int]],
    sr: int,
    *,
    min_pause_s: float = MIN_PAUSE_SPLIT_SECONDS,
) -> list[tuple[int, int]]:
    """Split coarse VAD intervals wherever internal RMS drops into real conversational pause."""
    frame_len = max(1, int(round(0.025 * sr)))
    hop_len = max(1, int(round(0.010 * sr)))
    min_pause_samples = int(round(min_pause_s * sr))
    min_turn_samples = int(round(MIN_TURN_SECONDS * sr))

    out: list[tuple[int, int]] = []
    for s, e in intervals:
        seg = pcm_f32[s:e]
        if seg.size <= min_turn_samples * 2:
            if seg.size >= min_turn_samples:
                out.append((s, e))
            continue

        # Compute short-time frame RMS inside this interval
        rms_vals: list[float] = []
        frame_starts: list[int] = []
        for idx in range(0, max(1, seg.size - frame_len + 1), hop_len):
            fr = seg[idx : idx + frame_len]
            rms_vals.append(float(np.sqrt(np.mean(fr * fr))))
            frame_starts.append(idx)

        if not rms_vals:
            out.append((s, e))
            continue

        peak_rms = max(rms_vals)
        noise_floor = float(np.percentile(rms_vals, 15))
        sil_thresh = max(0.006, min(peak_rms * 0.16, noise_floor * 2.4 + 0.005))
        active = [val >= sil_thresh for val in rms_vals]

        # Build sub-runs bridged across gaps shorter than min_pause_samples
        runs: list[tuple[int, int]] = []
        cur_start: int | None = None
        last_active_end = 0
        for f_idx, is_act in enumerate(active):
            pos = frame_starts[f_idx]
            end_pos = min(seg.size, pos + frame_len)
            if is_act:
                if cur_start is None:
                    cur_start = pos
                elif pos - last_active_end >= min_pause_samples:
                    if last_active_end - cur_start >= min_turn_samples:
                        runs.append((s + cur_start, s + last_active_end))
                    cur_start = pos
                last_active_end = end_pos

        if cur_start is not None and last_active_end - cur_start >= min_turn_samples:
            runs.append((s + cur_start, s + last_active_end))

        if runs:
            out.extend(runs)
        elif e - s >= min_turn_samples:
            out.append((s, e))

    return out


def _cap_chunk_lengths(
    intervals: list[tuple[int, int]],
    sr: int,
    max_chunk_s: float = MAX_TURN_SECONDS,
) -> list[tuple[int, int]]:
    max_samples = int(round(max_chunk_s * sr))
    capped: list[tuple[int, int]] = []
    for s, e in intervals:
        cur = s
        while e - cur > max_samples:
            capped.append((cur, cur + max_samples))
            cur += max_samples
        if e - cur >= int(round(MIN_TURN_SECONDS * sr)):
            capped.append((cur, e))
    return capped


def _build_mel_filterbank(freqs: np.ndarray, sr: int, n_mels: int = 26) -> np.ndarray:
    low_mel = 2595.0 * np.log10(1.0 + 80.0 / 700.0)
    high_freq = min(7600.0, sr * 0.48)
    high_mel = 2595.0 * np.log10(1.0 + high_freq / 700.0)
    mel_pts = np.linspace(low_mel, high_mel, n_mels + 2)
    hz_pts = 700.0 * (10.0 ** (mel_pts / 2595.0) - 1.0)
    fb = np.zeros((n_mels, freqs.size), dtype=np.float32)
    for m in range(1, n_mels + 1):
        left, center, right = hz_pts[m - 1], hz_pts[m], hz_pts[m + 1]
        up = (freqs >= left) & (freqs <= center)
        down = (freqs > center) & (freqs <= right)
        if center > left:
            fb[m - 1, up] = (freqs[up] - left) / (center - left)
        if right > center:
            fb[m - 1, down] = (right - freqs[down]) / (right - center)
    return fb


def _extract_speaker_embedding(seg: np.ndarray, sr: int) -> np.ndarray:
    """Extract 56-dim distance-invariant CPU speaker embedding (MFCC+delta+F0+spectral)."""
    frame_len = max(64, int(round(0.025 * sr)))
    hop_len = max(32, int(round(0.010 * sr)))
    if seg.size < frame_len:
        padded = np.zeros(frame_len, dtype=np.float32)
        padded[: seg.size] = seg
        seg = padded

    n_fft = 512
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / float(sr)).astype(np.float32)
    mel_fb = _build_mel_filterbank(freqs, sr, n_mels=26)
    window = np.hanning(frame_len).astype(np.float32)
    min_lag = max(1, int(sr // 360))
    max_lag = max(min_lag + 1, int(sr // 75))

    log_mels: list[np.ndarray] = []
    f0_vals: list[float] = []
    centroids: list[float] = []
    rolloffs: list[float] = []

    for start in range(0, max(1, seg.size - frame_len + 1), hop_len):
        frame = seg[start : start + frame_len]
        rms = float(np.sqrt(np.mean(frame * frame)))
        if rms < 0.005:
            continue
        windowed = frame * window
        spec = np.abs(np.fft.rfft(windowed, n=n_fft))
        power = spec * spec + 1e-12
        mel_e = np.log1p(mel_fb @ power.astype(np.float32))
        log_mels.append(mel_e)

        total_mag = float(np.sum(spec)) + 1e-8
        cent = float(np.sum(freqs * spec) / total_mag)
        centroids.append(cent / float(sr * 0.5))

        cum = np.cumsum(power)
        thresh_85 = cum[-1] * 0.85
        ro_idx = int(np.searchsorted(cum, thresh_85))
        rolloffs.append(float(freqs[min(ro_idx, freqs.size - 1)]) / float(sr * 0.5))

        if max_lag < frame_len:
            ac = np.correlate(frame, frame, mode="full")[frame_len - 1 :]
            if ac[0] > 1e-8:
                slice_ac = ac[min_lag : min(max_lag, ac.size)]
                if slice_ac.size > 0:
                    best_offset = int(np.argmax(slice_ac))
                    peak_ratio = float(slice_ac[best_offset] / ac[0])
                    if peak_ratio >= 0.35:
                        f0_vals.append(float(sr) / float(min_lag + best_offset))

    if not log_mels:
        vec = np.ones(56, dtype=np.float32)
        return vec / float(np.linalg.norm(vec))

    mel_mat = np.vstack(log_mels)
    mfcc = dct(mel_mat, type=2, norm="ortho", axis=1)[:, 1:14].astype(np.float32)
    if mfcc.shape[0] >= 3:
        delta = np.gradient(mfcc, axis=0).astype(np.float32)
    else:
        delta = np.zeros_like(mfcc)

    mfcc_mean = np.mean(mfcc, axis=0)
    mfcc_std = np.std(mfcc, axis=0)
    delta_mean = np.mean(delta, axis=0)
    delta_std = np.std(delta, axis=0)

    if f0_vals:
        f0_arr = np.array(f0_vals, dtype=np.float32)
        f0_med = float(np.clip((np.median(f0_arr) - 75.0) / 285.0, 0.0, 1.0))
        f0_iqr = float(np.clip((np.percentile(f0_arr, 75) - np.percentile(f0_arr, 25)) / 150.0, 0.0, 1.0))
    else:
        f0_med = 0.0
        f0_iqr = 0.0

    prosody = np.array(
        [
            f0_med,
            f0_iqr,
            float(np.mean(centroids)),
            float(np.mean(rolloffs)),
        ],
        dtype=np.float32,
    )
    vec = np.concatenate([mfcc_mean, mfcc_std, delta_mean, delta_std, prosody]).astype(np.float32)
    norm = float(np.linalg.norm(vec))
    return vec / norm if norm > 1e-8 else vec


def _split_speaker_change_points(
    pcm_f32: np.ndarray,
    intervals: list[tuple[int, int]],
    sr: int,
    *,
    win_s: float = 1.2,
    hop_s: float = 0.4,
    dist_thresh: float = 0.16,
) -> list[tuple[int, int]]:
    """Detect mid-turn speaker switches on continuous intervals >= 2.8s without long silence."""
    win_samp = max(1, int(round(win_s * sr)))
    hop_samp = max(1, int(round(hop_s * sr)))
    min_seg = max(1, int(round(0.95 * sr)))
    long_thresh = max(min_seg * 2, int(round(2.8 * sr)))

    out: list[tuple[int, int]] = []
    for s, e in intervals:
        if (e - s) < long_thresh:
            out.append((s, e))
            continue

        candidates: list[tuple[int, float]] = []
        pos = s + win_samp
        while pos <= e - win_samp:
            left_emb = _extract_speaker_embedding(pcm_f32[pos - win_samp : pos], sr)
            right_emb = _extract_speaker_embedding(pcm_f32[pos : pos + win_samp], sr)
            cos_dist = 1.0 - float(np.dot(left_emb, right_emb))
            candidates.append((pos, cos_dist))
            pos += hop_samp

        # Pick local maxima above threshold spaced by >= min_seg
        split_pts: list[int] = []
        last_split = s
        for idx, (pt, dist) in enumerate(candidates):
            if dist < dist_thresh:
                continue
            left_ok = idx == 0 or dist >= candidates[idx - 1][1]
            right_ok = idx == len(candidates) - 1 or dist >= candidates[idx + 1][1]
            if left_ok and right_ok and (pt - last_split) >= min_seg and (e - pt) >= min_seg:
                split_pts.append(pt)
                last_split = pt

        if not split_pts:
            out.append((s, e))
        else:
            cur = s
            for pt in split_pts:
                out.append((cur, pt))
                cur = pt
            if (e - cur) >= int(round(MIN_TURN_SECONDS * sr)):
                out.append((cur, e))
    return out


def _cluster_two_speakers(
    embeddings: list[np.ndarray],
    durations_s: list[float] | None = None,
) -> list[str]:
    """Cluster turn embeddings into up to 2 speakers cleanly, anchored on reliable turns >= 0.7s."""
    n = len(embeddings)
    if n <= 1:
        return ["SPEAKER_0"] * n

    mat = np.vstack(embeddings)
    sim_mat = mat @ mat.T
    min_sim = float(np.min(sim_mat))
    # Skip forced 2-way split when all turns share nearly identical voice timbre
    if 1.0 - min_sim < 0.06:
        return ["SPEAKER_0"] * n

    if durations_s and len(durations_s) == n:
        reliable_idx = [i for i, d in enumerate(durations_s) if d >= 0.7]
    else:
        reliable_idx = list(range(n))

    if len(reliable_idx) < 2:
        reliable_idx = list(range(n))

    rel_mat = mat[reliable_idx]
    rel_sim = rel_mat @ rel_mat.T
    if 1.0 - float(np.min(rel_sim)) < 0.06:
        return ["SPEAKER_0"] * n

    clustering = AgglomerativeClustering(n_clusters=2, metric="cosine", linkage="average")
    rel_labels = clustering.fit_predict(rel_mat)

    centroids: list[np.ndarray] = []
    for cid in (0, 1):
        members = rel_mat[rel_labels == cid]
        c = np.mean(members, axis=0) if members.size > 0 else rel_mat[0]
        norm = float(np.linalg.norm(c))
        centroids.append(c / norm if norm > 1e-8 else c)

    raw_labels = [int(np.argmax([float(np.dot(emb, centroids[0])), float(np.dot(emb, centroids[1]))])) for emb in embeddings]
    first_cluster = raw_labels[0]
    return ["SPEAKER_0" if lbl == first_cluster else "SPEAKER_1" for lbl in raw_labels]


def _format_clock(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    m, s = divmod(total, 60)
    return f"{m:02d}:{s:02d}"


def _attribute_roles(turns: list[DiarizedTurn]) -> None:
    """Map SPEAKER_0 / SPEAKER_1 cleanly to 'specialist' and 'customer' using dialogue cues."""
    unique_speakers = list(dict.fromkeys(t.speaker_id for t in turns))
    if len(unique_speakers) == 1:
        for t in turns:
            t.role = "specialist"
        return

    scores: dict[str, int] = {spk: 0 for spk in unique_speakers}
    for t in turns:
        norm = normalize_transcript(t.text or "")
        for cue in _SPECIALIST_CUES:
            if normalize_transcript(cue) in norm:
                scores[t.speaker_id] += 2
        for cue in _CUSTOMER_CUES:
            if normalize_transcript(cue) in norm:
                scores[t.speaker_id] -= 2

    # Tie-break: outbound specialist opens the callback (first speaker)
    specialist_spk = max(
        unique_speakers,
        key=lambda spk: (scores[spk], 1 if spk == turns[0].speaker_id else 0),
    )
    for t in turns:
        t.role = "specialist" if t.speaker_id == specialist_spk else "customer"


class CallbackDiarizationService:
    """CPU-only VAD + 2-speaker clustering followed by Cohere Arabic turn transcription."""

    def __init__(self, *, ffmpeg_bin: str = "ffmpeg") -> None:
        self.ffmpeg_bin = ffmpeg_bin

    def segment_speakers(self, audio_bytes: bytes, fmt: str) -> tuple[np.ndarray, int, list[DiarizedTurn]]:
        """Decode call audio to 16k mono, segment turns via Silero VAD, and cluster speakers on CPU."""
        wav_16k = decode_to_wav_16k_mono(audio_bytes, fmt, ffmpeg_bin=self.ffmpeg_bin)
        pcm_f32, sr = _wav_bytes_to_float32(wav_16k)
        if pcm_f32.size == 0 or sr <= 0:
            return np.zeros(0, dtype=np.float32), TARGET_SAMPLE_RATE, []

        _, vad_intervals = run_offline_silero_vad(pcm_f32, sr=sr)
        vad_samples = sum(max(0, e - s) for s, e in vad_intervals)
        # Supplement Silero VAD with RMS-active regions in case phone-line compression attenuates one speaker
        rms_runs = _split_internal_pauses(pcm_f32, [(0, int(pcm_f32.size))], sr)
        rms_samples = sum(max(0, e - s) for s, e in rms_runs)
        if not vad_intervals:
            vad_intervals = rms_runs or [(0, int(pcm_f32.size))]
        elif rms_samples > int(vad_samples * 1.4) + int(0.45 * sr):
            vad_intervals = rms_runs

        split_turns = _split_internal_pauses(pcm_f32, vad_intervals, sr)
        split_turns = _split_speaker_change_points(pcm_f32, split_turns, sr)
        capped = _cap_chunk_lengths(split_turns, sr, max_chunk_s=MAX_TURN_SECONDS)
        if not capped:
            capped = _cap_chunk_lengths([(0, int(pcm_f32.size))], sr, max_chunk_s=MAX_TURN_SECONDS)

        embeddings = [_extract_speaker_embedding(pcm_f32[s:e], sr) for s, e in capped]
        durations = [(e - s) / float(sr) for s, e in capped]
        speakers = _cluster_two_speakers(embeddings, durations)

        # Merge consecutive same-speaker turns when gap <= 0.9s and total <= 28.0s
        merged: list[tuple[str, int, int]] = []
        gap_cap = int(round(SAME_SPEAKER_MERGE_GAP_SECONDS * sr))
        max_len = int(round(MAX_TURN_SECONDS * sr))
        for (s, e), spk in zip(capped, speakers):
            if merged and merged[-1][0] == spk and (s - merged[-1][2]) <= gap_cap and (e - merged[-1][1]) <= max_len:
                merged[-1] = (spk, merged[-1][1], e)
            else:
                merged.append((spk, s, e))

        turns = [
            DiarizedTurn(
                speaker_id=spk,
                role="speaker",
                start_s=round(s / float(sr), 2),
                end_s=round(e / float(sr), 2),
            )
            for spk, s, e in merged
        ]
        return pcm_f32, sr, turns

    def diarize_and_transcribe(
        self,
        audio_bytes: bytes,
        fmt: str,
        stt_service: BaseSTTService,
    ) -> DiarizationResult:
        """Run CPU speaker segmentation then transcribe each turn with the active STT backend."""
        pcm_f32, sr, turns = self.segment_speakers(audio_bytes, fmt)
        duration_s = round(float(pcm_f32.size) / float(sr), 2) if sr > 0 else 0.0
        if not turns:
            return DiarizationResult(segments=[], full_transcript="", speaker_count=0, duration_seconds=duration_s)

        pad = int(round(0.08 * sr))
        transcribed_turns: list[DiarizedTurn] = []
        for turn in turns:
            s_idx = max(0, int(round(turn.start_s * sr)) - pad)
            e_idx = min(int(pcm_f32.size), int(round(turn.end_s * sr)) + pad)
            turn_wav = normalize_wav_16k_loudness(_encode_pcm_slice_to_wav(pcm_f32[s_idx:e_idx], sr))
            try:
                stt_out = stt_service.transcribe(
                    turn_wav,
                    "wav",
                    file_label=f"{turn.speaker_id}_{turn.start_s:.1f}s.wav",
                )
                raw_txt = stt_out.get("text") if isinstance(stt_out, dict) else getattr(stt_out, "text", "")
                text = sanitize_ar_en_text(strip_acoustic_markers(str(raw_txt or "")))
            except Exception as exc:
                logger.warning(
                    "Turn STT failed for %s (%.2fs-%.2fs): %s",
                    turn.speaker_id,
                    turn.start_s,
                    turn.end_s,
                    exc,
                )
                text = ""
            if text:
                turn.text = text
                transcribed_turns.append(turn)

        if not transcribed_turns:
            return DiarizationResult(
                segments=[],
                full_transcript="",
                speaker_count=len({t.speaker_id for t in turns}),
                duration_seconds=duration_s,
            )

        _attribute_roles(transcribed_turns)
        lines = [
            f"[{t.role.capitalize()} {_format_clock(t.start_s)}-{_format_clock(t.end_s)}] {t.text}"
            for t in transcribed_turns
        ]
        return DiarizationResult(
            segments=transcribed_turns,
            full_transcript="\n".join(lines),
            speaker_count=len({t.speaker_id for t in transcribed_turns}),
            duration_seconds=duration_s,
        )
