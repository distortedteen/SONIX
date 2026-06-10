#!/usr/bin/env python3
"""
╔═══════════════════════════════════════════════════════════════════════╗
║                                                                       ║
║   ░██████╗░██████╗░███╗   ██╗██╗██╗  ██╗                            ║
║   ██╔════╝██╔═══██╗████╗  ██║██║╚██╗██╔╝                            ║
║   ╚█████╗ ██║   ██║██╔██╗ ██║██║ ╚███╔╝                             ║
║    ╚═══██╗██║   ██║██║╚██╗██║██║ ██╔██╗                             ║
║   ██████╔╝╚██████╔╝██║ ╚████║██║██╔╝ ██╗                            ║
║   ╚═════╝  ╚═════╝ ╚═╝  ╚═══╝╚═╝╚═╝  ╚═╝                           ║
║                                                                       ║
║   Terminal Music Visualizer  ·  v1.0.0                               ║
║   Real-time FFT audio art — built for screen recording               ║
║                                                                       ║
╚═══════════════════════════════════════════════════════════════════════╝

Architecture:
  AudioEngine  →  captures audio, computes Mel-band FFT, detects beats
  Renderer     →  draws visualization modes via curses
  Sonix        →  orchestrates everything, handles input, runs render loop
"""

import curses
import numpy as np
import sounddevice as sd
import threading
import time
import sys
import math
import argparse
import signal
import os
import subprocess
from collections import deque
from typing import List, Tuple, Optional, Union
from enum import Enum

# ═══════════════════════════════════════════════════════════════════════
#  CONSTANTS
# ═══════════════════════════════════════════════════════════════════════

VERSION        = "1.0.0"
APP_NAME       = "SONIX"

SAMPLE_RATE    = 44100
CHUNK_SIZE     = 1024       # Audio block size (lower = more responsive)
FFT_SIZE       = 4096       # FFT window  (higher = better freq resolution)
CHANNELS       = 1

# Frequency range of interest (Hz)
FREQ_MIN       = 30
FREQ_MAX       = 16000

# Animation smoothing factors: 0 = instant, 1 = frozen
SMOOTH_RISE    = 0.82       # bars rise slowly (punchy feel)
SMOOTH_FALL    = 0.68       # bars fall a bit faster (looks more musical)

# Beat detection parameters
BEAT_HISTORY   = 43         # ~1s of energy history at 43fps
BEAT_THRESHOLD = 1.35       # energy ratio above avg to declare a beat
BEAT_COOLDOWN  = 0.14       # minimum seconds between consecutive beats

TARGET_FPS     = 60


# ═══════════════════════════════════════════════════════════════════════
#  ENUMS
# ═══════════════════════════════════════════════════════════════════════

class VisMode(Enum):
    BARS      = "bars"
    MIRROR    = "mirror"
    WAVE      = "wave"
    SYMMETRIC = "symmetric"
    BLOCKS    = "blocks"
    RADIAL    = "radial"


class ColorTheme(Enum):
    SYNTHWAVE = "synthwave"
    FIRE      = "fire"
    OCEAN     = "ocean"
    MATRIX    = "matrix"
    MONO      = "mono"
    NEBULA    = "nebula"
    AURORA    = "aurora"


# ═══════════════════════════════════════════════════════════════════════
#  COLOR PALETTE  (256-color terminal xterm-256color)
#  Each theme: "bars" = gradient from low to high freq/amplitude
# ═══════════════════════════════════════════════════════════════════════

THEMES = {
    ColorTheme.SYNTHWAVE: {
        "label"  : "SYNTHWAVE",
        "bars"   : [57, 93, 129, 165, 201, 207, 213],   # indigo → pink
        "beat"   : 201,
        "title"  : 213,
        "border" : 57,
        "accent" : 93,
    },
    ColorTheme.FIRE: {
        "label"  : "FIRE",
        "bars"   : [88, 124, 160, 196, 202, 208, 220],  # dark red → yellow
        "beat"   : 196,
        "title"  : 214,
        "border" : 196,
        "accent" : 202,
    },
    ColorTheme.OCEAN: {
        "label"  : "OCEAN",
        "bars"   : [17, 21, 27, 33, 39, 45, 87],        # deep navy → cyan
        "beat"   : 51,
        "title"  : 45,
        "border" : 27,
        "accent" : 33,
    },
    ColorTheme.MATRIX: {
        "label"  : "MATRIX",
        "bars"   : [22, 28, 34, 40, 46, 82, 118],       # dark green → lime
        "beat"   : 46,
        "title"  : 82,
        "border" : 34,
        "accent" : 40,
    },
    ColorTheme.MONO: {
        "label"  : "MONO",
        "bars"   : [234, 237, 240, 243, 246, 249, 255], # near-black → white
        "beat"   : 255,
        "title"  : 250,
        "border" : 240,
        "accent" : 244,
    },
    ColorTheme.NEBULA: {
        "label"  : "NEBULA",
        "bars"   : [53, 89, 125, 161, 197, 204, 218],   # dark purple → rose
        "beat"   : 218,
        "title"  : 204,
        "border" : 89,
        "accent" : 125,
    },
    ColorTheme.AURORA: {
        "label"  : "AURORA",
        "bars"   : [22, 36, 43, 50, 87, 123, 159],      # dark teal → ice
        "beat"   : 159,
        "title"  : 51,
        "border" : 43,
        "accent" : 87,
    },
}

# Base curses color-pair IDs
_CP_TITLE  = 1
_CP_BORDER = 2
_CP_BEAT   = 3
_CP_WHITE  = 4
_CP_ACCENT = 5
_CP_BAR_0  = 10   # bar gradient pairs: 10..16


# ═══════════════════════════════════════════════════════════════════════
#  PIPEWIRE LOOPBACK SETUP (for system audio capture)
# ═══════════════════════════════════════════════════════════════════════

import threading

_loopback_process = None
_loopback_lock = threading.Lock()

def setup_loopback() -> bool:
    """
    Create a PipeWire loopback to capture system audio.
    Returns True if loopback was created successfully.
    """
    global _loopback_process
    
    try:
        import subprocess
        import time
        
        # Check if already exists (cava has one!)
        if _loopback_process is not None:
            print(f"\n  ℹ  Loopback already active (likely from cava)")
            return True
        
        # Try to create new loopback
        _loopback_process = subprocess.Popen(
            ["pw-loopback", 
             "--capture-props=media.class=Audio/Sink",
             "--playback-props=media.class=Audio/Source"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        
        # Wait for device to appear
        time.sleep(1.5)
        
        # Find the new loopback device
        device_id = find_loopback_device()
        print(f"\n  ✓  System audio loopback created (device {device_id})")
        print(f"  ℹ  Run: python sonix.py --device {device_id}")
        return True
        
    except Exception as e:
        print(f"\n  Error creating loopback: {e}")
        return False

def find_loopback_device() -> Optional[int]:
    """Find the loopback/monitor device for capturing system audio."""
    import sounddevice as sd
    import time
    
    time.sleep(0.5)
    
    devices = sd.query_devices()
    
    # First: look for exact 'cava' device name (most reliable when cava is running)
    for i, d in enumerate(devices):
        if d['name'].lower() == 'cava' and d['max_input_channels'] > 0:
            try:
                sd.query_devices(i)
                print(f"  Found cava device [{i}]")
                return i
            except Exception:
                pass
    
    # Second: look for 'pw-loopback' 
    for i, d in enumerate(devices):
        if 'pw-loopback' in d['name'].lower() and d['max_input_channels'] > 0:
            try:
                sd.query_devices(i)
                return i
            except Exception:
                pass
    
    # Third: look for monitor
    for i, d in enumerate(devices):
        if 'monitor' in d['name'].lower() and d['max_input_channels'] > 0:
            try:
                sd.query_devices(i)
                return i
            except Exception:
                pass
    
    # Fourth: pipewire
    for i, d in enumerate(devices):
        if 'pipewire' in d['name'].lower() and d['max_input_channels'] > 0:
            try:
                sd.query_devices(i)
                return i
            except Exception:
                pass
    
    return None

def cleanup_loopback() -> None:
    """Clean up loopback process."""
    global _loopback_process
    if _loopback_process is not None:
        try:
            _loopback_process.terminate()
            _loopback_process.wait(timeout=2)
        except Exception:
            pass
        _loopback_process = None


# ═══════════════════════════════════════════════════════════════════════
#  AUDIO FILE ENGINE (for file playback)
# ═══════════════════════════════════════════════════════════════════════

SUPPORTED_FORMATS = (".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac")

class AudioFileEngine:
    """
    Loads and plays audio files (WAV, MP3, FLAC, OGG, M4A, AAC).
    Uses ffmpeg for decoding, then serves chunks via a background thread.
    """

    def __init__(self, file_path: str, num_bands: int = 80):
        self.file_path = file_path
        self.num_bands = num_bands

        self._stream: Optional[sd.OutputStream] = None
        self._running = False

        self.duration: float = 0.0
        self.sample_rate: int = SAMPLE_RATE
        self.channels: int = 1
        self.file_loaded = False
        self.file_name: str = ""
        self._audio_data: Optional[np.ndarray] = None
        self._current_pos: int = 0

        self._start_time: float = 0.0
        self._paused: bool = False
        self._pause_pos: int = 0

        self._playback_thread: Optional[threading.Thread] = None
        self._proc_thread: Optional[threading.Thread] = None

        self._buf = np.zeros(FFT_SIZE, dtype=np.float32)
        self._buf_lock = threading.Lock()

        self.magnitudes: np.ndarray = np.zeros(num_bands, dtype=np.float64)
        self.raw_wave: np.ndarray = np.zeros(CHUNK_SIZE, dtype=np.float32)
        self.peak_magnitude: float = 0.0
        self.beat_detected: bool = False
        self.beat_intensity: float = 0.0

        self._smooth: np.ndarray = np.zeros(num_bands, dtype=np.float64)
        self._energy_hist = deque([0.0] * BEAT_HISTORY, maxlen=BEAT_HISTORY)
        self._last_beat_t = 0.0

        self._band_bins = self._mel_bands()
        self._window = np.hanning(FFT_SIZE).astype(np.float32)

    def _mel_bands(self) -> List[Tuple[int, int]]:
        mel_lo = self._hz_to_mel(FREQ_MIN)
        mel_hi = self._hz_to_mel(FREQ_MAX)
        mels = np.linspace(mel_lo, mel_hi, self.num_bands + 2)
        hz = np.array([self._mel_to_hz(m) for m in mels])
        bins = np.floor(hz * FFT_SIZE / self.sample_rate).astype(int)
        bins = np.clip(bins, 0, FFT_SIZE // 2 - 1)

        result = []
        for i in range(self.num_bands):
            lo = int(bins[i])
            hi = int(max(lo + 1, bins[i + 2]))
            result.append((lo, hi))
        return result

    @staticmethod
    def _hz_to_mel(hz: float) -> float:
        return 2595.0 * math.log10(1.0 + hz / 700.0)

    @staticmethod
    def _mel_to_hz(mel: float) -> float:
        return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)

    def load(self) -> bool:
        """Load audio file and return True on success."""
        if not os.path.exists(self.file_path):
            return False

        ext = os.path.splitext(self.file_path)[1].lower()
        if ext not in SUPPORTED_FORMATS:
            return False

        self.file_name = os.path.basename(self.file_path)

        try:
            cmd = [
                "ffmpeg", "-i", self.file_path,
                "-f", "f32le",
                "-ac", "1",
                "-ar", str(SAMPLE_RATE),
                "-"
            ]

            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30
            )

            if result.returncode != 0:
                return False

            audio_bytes = result.stdout
            audio_f32 = np.frombuffer(audio_bytes, dtype=np.float32)
            self._audio_data = audio_f32 / np.max(np.abs(audio_f32) + 1e-10)

            self.duration = len(self._audio_data) / SAMPLE_RATE
            self.file_loaded = True
            return True

        except Exception:
            return False

    def _playback_callback(self, outdata: np.ndarray, frames: int, t, status) -> None:
        if status:
            return

        if self._paused or not self.file_loaded:
            outdata.fill(0.0)
            return

        available = len(self._audio_data) - self._current_pos
        if available <= 0:
            outdata.fill(0.0)
            self._paused = True
            return

        to_play = min(frames, available)
        chunk = self._audio_data[self._current_pos:self._current_pos + to_play]

        if len(chunk) < frames:
            outdata[:len(chunk), 0] = chunk
            outdata[len(chunk):, 0] = 0
        else:
            outdata[:, 0] = chunk

        with self._buf_lock:
            self._buf = np.roll(self._buf, -len(chunk))
            self._buf[-len(chunk):] = chunk
            self.raw_wave = chunk.copy()

        self._current_pos += to_play

    def _process_loop(self) -> None:
        frame_dt = 1.0 / TARGET_FPS

        while self._running:
            t0 = time.perf_counter()

            with self._buf_lock:
                buf = self._buf.copy()

            windowed = buf * self._window
            spectrum = np.abs(np.fft.rfft(windowed, n=FFT_SIZE)[:FFT_SIZE // 2])
            spectrum /= FFT_SIZE

            db = 20.0 * np.log10(np.maximum(spectrum, 1e-10))
            normed = np.clip((db + 80.0) / 80.0, 0.0, 1.0)

            raw_bands = np.zeros(self.num_bands, dtype=np.float64)
            n_spec = len(normed)
            for i, (lo, hi) in enumerate(self._band_bins):
                if lo >= n_spec:
                    continue
                hi = min(hi, n_spec)
                raw_bands[i] = float(np.mean(normed[lo:hi]))

            delta = raw_bands - self._smooth
            alpha = np.where(delta > 0, SMOOTH_RISE, SMOOTH_FALL)
            self._smooth = alpha * self._smooth + (1.0 - alpha) * raw_bands

            self.magnitudes = self._smooth.copy()
            self.peak_magnitude = float(np.max(self.magnitudes))

            bass_n = max(1, self.num_bands // 10)
            cur_energy = float(np.mean(raw_bands[:bass_n]) ** 2)
            self._energy_hist.append(cur_energy)

            avg_energy = float(np.mean(list(self._energy_hist)[:-1])) + 1e-12
            ratio = cur_energy / avg_energy

            now = time.perf_counter()
            if ratio > BEAT_THRESHOLD and (now - self._last_beat_t) > BEAT_COOLDOWN:
                self.beat_detected = True
                self.beat_intensity = min(1.0, (ratio - 1.0) / 2.5)
                self._last_beat_t = now
            else:
                self.beat_detected = False
                self.beat_intensity = max(0.0, self.beat_intensity - 0.08)

            elapsed = time.perf_counter() - t0
            slack = frame_dt - elapsed
            if slack > 0:
                time.sleep(slack)

    def play(self) -> None:
        if not self.file_loaded:
            return

        self._running = True
        self._paused = False
        self._current_pos = 0
        self._start_time = time.perf_counter()

        self._stream = sd.OutputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            blocksize=CHUNK_SIZE,
            dtype=np.float32,
            callback=self._playback_callback,
        )
        self._stream.start()

        self._proc_thread = threading.Thread(target=self._process_loop, daemon=True)
        self._proc_thread.start()

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    def stop(self) -> None:
        self._running = False
        self._current_pos = 0
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def seek(self, position: float) -> None:
        if not self.file_loaded:
            return
        self._current_pos = int(position * SAMPLE_RATE)
        self._current_pos = max(0, min(self._current_pos, len(self._audio_data)))

    def get_position(self) -> float:
        return self._current_pos / SAMPLE_RATE

    def is_playing(self) -> bool:
        if not self.file_loaded or self._paused:
            return False
        return self._current_pos < len(self._audio_data)

    def is_paused(self) -> bool:
        return self._paused

    def is_loaded(self) -> bool:
        return self.file_loaded


# ═══════════════════════════════════════════════════════════════════════
#  AUDIO ENGINE
# ═══════════════════════════════════════════════════════════════════════

class AudioEngine:
    """
    Captures live audio and exposes per-frame data:
      • magnitudes  – Mel-band energy array  shape: (num_bands,)
      • raw_wave    – most recent raw PCM block  shape: (CHUNK_SIZE,)
      • beat_detected – bool, True on the frame a beat fires
      • beat_intensity – float [0,1], decaying beat strength

    Thread model:
      sounddevice callback → writes into circular ring buffer
      _process_loop thread  → reads buffer, runs FFT, writes outputs
    """

    def __init__(
        self,
        device    : Optional[int] = None,
        num_bands : int = 80,
    ):
        self.device    = device
        self.num_bands = num_bands
        
        # Get actual sample rate from device for frequency calculations
        self.sample_rate = SAMPLE_RATE
        if device is not None:
            try:
                dev_info = sd.query_devices(device)
                self.sample_rate = int(dev_info.get('default_samplerate', SAMPLE_RATE))
            except Exception:
                pass

        # Ring buffer holds one FFT window of samples
        self._buf      = np.zeros(FFT_SIZE, dtype=np.float32)
        self._buf_lock = threading.Lock()

        # Public outputs (written by process thread, read by render thread)
        self.magnitudes    : np.ndarray = np.zeros(num_bands, dtype=np.float64)
        self.raw_wave      : np.ndarray = np.zeros(CHUNK_SIZE, dtype=np.float32)
        self.peak_magnitude: float      = 0.0
        self.beat_detected : bool       = False
        self.beat_intensity: float      = 0.0

        # Smoothing accumulator
        self._smooth       : np.ndarray = np.zeros(num_bands, dtype=np.float64)

        # Beat detection state
        self._energy_hist  = deque([0.0] * BEAT_HISTORY, maxlen=BEAT_HISTORY)
        self._last_beat_t  = 0.0

        # Precompute Mel-scale band boundaries and Hann window
        self._band_bins    = self._mel_bands()
        self._window       = np.hanning(FFT_SIZE).astype(np.float32)

        self._stream  : Optional[sd.InputStream] = None
        self._running : bool = False

    # ── Mel scale helpers ────────────────────────────────────────────

    @staticmethod
    def _hz_to_mel(hz: float) -> float:
        return 2595.0 * math.log10(1.0 + hz / 700.0)

    @staticmethod
    def _mel_to_hz(mel: float) -> float:
        return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)

    def _mel_bands(self) -> List[Tuple[int, int]]:
        """
        Returns list of (lo_bin, hi_bin) tuples in FFT space,
        spaced logarithmically so each band covers equal perceptual width.
        """
        mel_lo = self._hz_to_mel(FREQ_MIN)
        mel_hi = self._hz_to_mel(FREQ_MAX)
        mels   = np.linspace(mel_lo, mel_hi, self.num_bands + 2)
        hz     = np.array([self._mel_to_hz(m) for m in mels])
        bins   = np.floor(hz * FFT_SIZE / self.sample_rate).astype(int)
        bins   = np.clip(bins, 0, FFT_SIZE // 2 - 1)

        result = []
        for i in range(self.num_bands):
            lo = int(bins[i])
            hi = int(max(lo + 1, bins[i + 2]))
            result.append((lo, hi))
        return result

    # ── sounddevice callback (audio thread) ──────────────────────────

    def _cb(self, indata: np.ndarray, frames: int, t, status) -> None:
        samples = indata[:, 0] if indata.ndim > 1 else indata.ravel()
        with self._buf_lock:
            self._buf = np.roll(self._buf, -len(samples))
            self._buf[-len(samples):] = samples
            self.raw_wave = samples.copy()

    # ── DSP processing loop (background thread) ───────────────────────

    def _process_loop(self) -> None:
        frame_dt = 1.0 / TARGET_FPS

        while self._running:
            t0 = time.perf_counter()

            # ── FFT ──────────────────────────────────────────────────
            with self._buf_lock:
                buf = self._buf.copy()

            windowed = buf * self._window
            spectrum  = np.abs(np.fft.rfft(windowed, n=FFT_SIZE)[:FFT_SIZE // 2])
            spectrum /= FFT_SIZE

            # Convert to dB, normalize to [0, 1] with -80 dB floor
            db      = 20.0 * np.log10(np.maximum(spectrum, 1e-10))
            normed  = np.clip((db + 80.0) / 80.0, 0.0, 1.0)

            # ── Mel-band aggregation ──────────────────────────────────
            raw_bands = np.zeros(self.num_bands, dtype=np.float64)
            n_spec    = len(normed)
            for i, (lo, hi) in enumerate(self._band_bins):
                if lo >= n_spec:
                    continue
                hi = min(hi, n_spec)
                raw_bands[i] = float(np.mean(normed[lo:hi]))

            # ── Asymmetric smoothing (rise slow / fall fast) ──────────
            delta         = raw_bands - self._smooth
            alpha         = np.where(delta > 0, SMOOTH_RISE, SMOOTH_FALL)
            self._smooth  = alpha * self._smooth + (1.0 - alpha) * raw_bands

            self.magnitudes    = self._smooth.copy()
            self.peak_magnitude = float(np.max(self.magnitudes))

            # ── Beat detection (sub-bass energy: first ~10% of bands) ─
            bass_n          = max(1, self.num_bands // 10)
            cur_energy      = float(np.mean(raw_bands[:bass_n]) ** 2)
            self._energy_hist.append(cur_energy)

            avg_energy  = float(np.mean(list(self._energy_hist)[:-1])) + 1e-12
            ratio       = cur_energy / avg_energy

            now = time.perf_counter()
            if ratio > BEAT_THRESHOLD and (now - self._last_beat_t) > BEAT_COOLDOWN:
                self.beat_detected  = True
                self.beat_intensity = min(1.0, (ratio - 1.0) / 2.5)
                self._last_beat_t   = now
            else:
                self.beat_detected  = False
                self.beat_intensity = max(0.0, self.beat_intensity - 0.08)

            # ── Frame pacing ─────────────────────────────────────────
            elapsed = time.perf_counter() - t0
            slack   = frame_dt - elapsed
            if slack > 0:
                time.sleep(slack)

    # ── Lifecycle ─────────────────────────────────────────────────────

    def start(self) -> None:
        self._running = True
        
        # Get actual sample rate from device
        actual_rate = SAMPLE_RATE
        if self.device is not None:
            try:
                dev_info = sd.query_devices(self.device)
                actual_rate = int(dev_info.get('default_samplerate', SAMPLE_RATE))
            except Exception:
                pass
        
        self._stream  = sd.InputStream(
            device     = self.device,
            samplerate = actual_rate,
            channels   = CHANNELS,
            blocksize  = CHUNK_SIZE,
            dtype     = np.float32,
            callback   = self._cb,
        )
        self._stream.start()
        self._proc_thread = threading.Thread(target=self._process_loop, daemon=True)
        self._proc_thread.start()

    def stop(self) -> None:
        self._running = False
        if self._stream:
            self._stream.stop()
            self._stream.close()


# ═══════════════════════════════════════════════════════════════════════
#  RENDERER
# ═══════════════════════════════════════════════════════════════════════

class Renderer:
    """
    All drawing logic. Uses curses with 256-color support.

    Color pair layout:
      1  = title text
      2  = border / UI
      3  = beat flash / peak accent
      4  = white
      5  = accent
      10..16 = gradient bar colors (7 levels, low→high)
    """

    def __init__(self, stdscr, theme: ColorTheme):
        self.stdscr = stdscr
        self.theme  = theme
        self._setup_colors()

    # ── Color initialization ──────────────────────────────────────────

    def _setup_colors(self) -> None:
        curses.start_color()
        curses.use_default_colors()
        td = THEMES[self.theme]

        for i, c in enumerate(td["bars"]):
            try:
                curses.init_pair(_CP_BAR_0 + i, c, -1)
            except curses.error:
                curses.init_pair(_CP_BAR_0 + i, curses.COLOR_WHITE, -1)

        try:
            curses.init_pair(_CP_TITLE,  td["title"],  -1)
            curses.init_pair(_CP_BORDER, td["border"], -1)
            curses.init_pair(_CP_BEAT,   td["beat"],   -1)
            curses.init_pair(_CP_WHITE,  255,           -1)
            curses.init_pair(_CP_ACCENT, td["accent"], -1)
        except curses.error:
            pass

    def set_theme(self, theme: ColorTheme) -> None:
        self.theme = theme
        self._setup_colors()

    # ── Color helpers ─────────────────────────────────────────────────

    def _bar_attr(self, height_norm: float, beat: bool = False) -> int:
        """Return curses attribute for a bar at normalized height [0,1]."""
        td  = THEMES[self.theme]
        num = len(td["bars"])

        if beat and height_norm > 0.75:
            return curses.color_pair(_CP_BEAT) | curses.A_BOLD

        idx  = int(height_norm * (num - 1))
        idx  = max(0, min(idx, num - 1))
        attr = curses.color_pair(_CP_BAR_0 + idx)
        if height_norm > 0.88:
            attr |= curses.A_BOLD
        return attr

    # ── Safe character write ──────────────────────────────────────────

    @staticmethod
    def _put(win, y: int, x: int, ch: str, attr: int = 0) -> None:
        h, w = win.getmaxyx()
        if 0 <= y < h - 1 and 0 <= x < w - 1:
            try:
                win.addch(y, x, ch, attr)
            except curses.error:
                pass

    @staticmethod
    def _puts(win, y: int, x: int, s: str, attr: int = 0) -> None:
        h, w = win.getmaxyx()
        if 0 <= y < h - 1:
            safe = s[:max(0, w - 1 - x)]
            if safe:
                try:
                    win.addstr(y, max(0, x), safe, attr)
                except curses.error:
                    pass

    # ── Panel geometry helper ─────────────────────────────────────────

    def _panel(self):
        """Returns (h, w, top, bot, panel_h) of the visualization area."""
        h, w = self.stdscr.getmaxyx()
        top      = 3
        bot      = h - 3
        panel_h  = max(0, bot - top)
        return h, w, top, bot, panel_h

    # ════════════════════════════════════════════════════════════════
    #  VISUALIZATION MODES
    # ════════════════════════════════════════════════════════════════

    def draw_bars(self, mags: np.ndarray, beat: bool, beat_int: float) -> None:
        """
        Classic upward bar spectrum analyzer.
        Thin peak-cap floats above each bar.
        """
        h, w, top, bot, ph = self._panel()
        if ph <= 0:
            return

        n      = len(mags)
        bw     = max(1, (w - 4) // n)
        x0     = (w - n * bw) // 2

        for i, mag in enumerate(mags):
            bh  = int(mag * ph)
            x   = x0 + i * bw
            if x >= w - 1:
                break
            col = self._bar_attr(mag, beat)

            for row in range(bh):
                y = bot - 1 - row
                for bx in range(bw - 1):
                    self._put(self.stdscr, y, x + bx, "█", col)

            # Floating peak cap
            if bh > 0:
                peak_y = bot - bh
                cap_c  = curses.color_pair(_CP_BEAT) | curses.A_BOLD
                for bx in range(bw - 1):
                    self._put(self.stdscr, peak_y, x + bx, "▀", cap_c)

    def draw_mirror(self, mags: np.ndarray, beat: bool, beat_int: float) -> None:
        """
        Bars grow symmetrically outward from horizontal center.
        The most dramatic mode for music content.
        """
        h, w, top, bot, ph = self._panel()
        cy    = (top + bot) // 2
        half  = cy - top
        if half <= 0:
            return

        n  = len(mags)
        bw = max(1, (w - 4) // n)
        x0 = (w - n * bw) // 2

        for i, mag in enumerate(mags):
            bh  = int(mag * half)
            x   = x0 + i * bw
            if x >= w - 1:
                break
            col = self._bar_attr(mag, beat)

            for dy in range(bh):
                y_up = cy - 1 - dy
                y_dn = cy + dy
                for bx in range(bw - 1):
                    cx = x + bx
                    self._put(self.stdscr, y_up, cx, "█", col)
                    self._put(self.stdscr, y_dn, cx, "█", col)

            # Peak caps (top and bottom)
            if bh > 0:
                cap_c  = curses.color_pair(_CP_BEAT) | curses.A_BOLD
                peak_y_up = cy - bh
                peak_y_dn = cy + bh - 1
                for bx in range(bw - 1):
                    self._put(self.stdscr, peak_y_up, x + bx, "▀", cap_c)
                    self._put(self.stdscr, peak_y_dn, x + bx, "▄", cap_c)

    def draw_wave(
        self, mags: np.ndarray, wave: np.ndarray, beat: bool
    ) -> None:
        """
        Oscilloscope waveform.
        Draws the raw PCM signal with color modulated by amplitude.
        Vertical connectors between samples create a smooth unbroken line.
        """
        h, w, top, bot, ph = self._panel()
        cy   = (top + bot) // 2
        half = cy - top
        if half <= 0 or w <= 6:
            return

        draw_w  = w - 4
        indices = np.linspace(0, len(wave) - 1, draw_w).astype(int)
        samples = wave[indices]

        prev_y = None
        for xi, s in enumerate(samples):
            x    = xi + 2
            if x >= w - 1:
                break
            norm = float(s)
            y    = int(cy - norm * half * 0.9)
            y    = max(top, min(y, bot - 1))

            intensity = min(1.0, abs(norm) * 2.2)
            col       = self._bar_attr(intensity, beat)

            if prev_y is not None:
                lo_y = min(prev_y, y)
                hi_y = max(prev_y, y)
                ch   = "│" if lo_y != hi_y else "─"
                for vy in range(lo_y, hi_y + 1):
                    self._put(self.stdscr, vy, x, ch, col)
            else:
                self._put(self.stdscr, y, x, "●", col)

            prev_y = y

        # Center axis (dim)
        border_c = curses.color_pair(_CP_BORDER)
        for x in range(2, w - 2):
            self._put(self.stdscr, cy, x, "·", border_c)

    def draw_symmetric(
        self, mags: np.ndarray, beat: bool, beat_int: float
    ) -> None:
        """
        Horizontally mirrored spectrum from vertical center axis.
        Pairs of bars grow outward from the middle column.
        Extremely photogenic for Instagram.
        """
        h, w, top, bot, ph = self._panel()
        if ph <= 0:
            return

        cx   = w // 2
        half = min(len(mags), cx - 2)
        bw   = max(1, (cx - 2) // half)

        for i in range(half):
            mag  = mags[i % len(mags)]
            bh   = int(mag * ph)
            xr   = cx + i * bw        # right side
            xl   = cx - (i + 1) * bw  # left side (mirror)
            col  = self._bar_attr(mag, beat)

            for row in range(bh):
                y = bot - 1 - row
                if y < top:
                    break
                for bx in range(bw - 1):
                    self._put(self.stdscr, y, xr + bx, "█", col)
                    self._put(self.stdscr, y, xl + bx, "█", col)

            if bh > 0:
                cap_c  = curses.color_pair(_CP_BEAT) | curses.A_BOLD
                peak_y = bot - bh
                if peak_y >= top:
                    for bx in range(bw - 1):
                        self._put(self.stdscr, peak_y, xr + bx, "▀", cap_c)
                        self._put(self.stdscr, peak_y, xl + bx, "▀", cap_c)

        # Center hairline
        acc_c = curses.color_pair(_CP_ACCENT)
        for y in range(top, bot):
            self._put(self.stdscr, y, cx, "│", acc_c)

    def draw_blocks(self, mags: np.ndarray, beat: bool) -> None:
        """
        Sub-character precision using Unicode block shading (░ ▒ ▓ █).
        Gives each bar smooth sub-row resolution beyond integer cell heights.
        """
        h, w, top, bot, ph = self._panel()
        if ph <= 0:
            return

        shade = " ░▒▓█"
        n     = len(mags)
        bw    = max(1, (w - 4) // n)
        x0    = (w - n * bw) // 2

        for i, mag in enumerate(mags):
            x    = x0 + i * bw
            if x >= w - 1:
                break
            col  = self._bar_attr(mag, beat)

            levels      = ph * len(shade)
            fill        = mag * levels
            full_rows   = int(fill) // len(shade)
            partial_idx = int(fill) % len(shade)

            for row in range(ph):
                y  = bot - 1 - row
                if y < top:
                    break
                if row < full_rows:
                    ch = shade[-1]
                elif row == full_rows:
                    ch = shade[partial_idx]
                else:
                    ch = " "

                if ch != " ":
                    for bx in range(bw - 1):
                        self._put(self.stdscr, y, x + bx, ch, col)

    def draw_radial(
        self, mags: np.ndarray, beat: bool, beat_int: float, frame: int
    ) -> None:
        """
        Circular/radial spectrum.  Bands radiate outward from screen center.
        Terminal aspect ratio (cells ~2× taller than wide) is compensated.
        A slow rotation is applied for cinematic effect.
        """
        h, w, top, bot, ph = self._panel()
        cx      = w // 2
        cy      = (top + bot) // 2
        aspect  = 2.15           # compensate for terminal cell aspect ratio
        max_r   = min(cx - 3, ph * aspect * 0.44)
        inner_r = max_r * 0.30   # hollow center radius

        # Slow CCW rotation — full cycle ~20 seconds
        rot_offset = (frame % (TARGET_FPS * 20)) * (2 * math.pi / (TARGET_FPS * 20))

        # Characters for radial "intensity rungs"
        rung_chars = ["·", ":", "◦", "○", "◉", "●", "▪", "■"]
        n          = len(mags)

        for i, mag in enumerate(mags):
            angle    = (2 * math.pi * i / n) - math.pi / 2 + rot_offset
            extend   = max_r * 0.72 * mag
            steps    = max(3, int(extend / 1.4))

            for step in range(steps):
                t  = (step + 1) / steps
                r  = inner_r + extend * t

                px = cx + r * math.cos(angle)
                py = cy + (r * math.sin(angle)) / aspect

                xi = int(round(px))
                yi = int(round(py))

                if top <= yi < bot and 1 <= xi < w - 1:
                    cidx = min(int(t * len(rung_chars)), len(rung_chars) - 1)
                    col  = self._bar_attr(mag * t, beat)
                    self._put(self.stdscr, yi, xi, rung_chars[cidx], col)

        # Center orb — pulses on beat
        orb_c = curses.color_pair(_CP_BEAT) | curses.A_BOLD if beat else curses.color_pair(_CP_ACCENT)
        orb   = "◉" if beat else "○"
        self._put(self.stdscr, cy,     cx,     orb, orb_c)
        self._put(self.stdscr, cy - 1, cx,     "·", orb_c)
        self._put(self.stdscr, cy + 1, cx,     "·", orb_c)
        self._put(self.stdscr, cy,     cx - 1, "·", orb_c)
        self._put(self.stdscr, cy,     cx + 1, "·", orb_c)

    # ── UI chrome ─────────────────────────────────────────────────────

    def draw_ui(
        self,
        mode         : VisMode,
        theme        : ColorTheme,
        fps          : float,
        beat         : bool,
        peak         : float,
        playback_info: Optional[Tuple[float, float, str]] = None,
    ) -> None:
        """
        Draws persistent chrome: separator lines, header, and status bar.
        Beat indicator flashes on every detected beat.
        Playback info: (current_position, duration, state) for file mode.
        """
        h, w   = self.stdscr.getmaxyx()
        td     = THEMES[theme]

        title_a  = curses.color_pair(_CP_TITLE)  | curses.A_BOLD
        border_a = curses.color_pair(_CP_BORDER)
        beat_a   = curses.color_pair(_CP_BEAT)   | curses.A_BOLD
        accent_a = curses.color_pair(_CP_ACCENT)

        if playback_info:
            pos, dur, state = playback_info
            header = (
                f"  ◈ {APP_NAME} v{VERSION}  "
                f"◈  {mode.value.upper():<10}"
                f"◈  {td['label']:<10}"
                f"◈  {state} {self._format_time(pos)}/{self._format_time(dur)} "
            )
        else:
            header = (
                f"  ◈ {APP_NAME} v{VERSION}  "
                f"◈  {mode.value.upper():<10}"
                f"◈  {td['label']:<10}"
                f"◈  "
            )
        self._puts(self.stdscr, 1, 2, header, title_a)

        beat_str = "  ♪ BEAT ♪ " if beat else "           "
        self._puts(self.stdscr, 1, w - len(beat_str) - 3, beat_str, beat_a)

        sep = "─" * max(0, w - 2)
        self._puts(self.stdscr, 2,     1, sep, border_a)
        self._puts(self.stdscr, h - 3, 1, sep, border_a)

        filled   = int(peak * 18)
        peak_bar = "▓" * filled + "░" * (18 - filled)

        if playback_info:
            status = f"  FPS:{fps:4.1f}  PEAK:[{peak_bar}]  "
            keys = " [Space]Play/Pause  [R]estart  [Q]uit "
        else:
            status = f"  FPS:{fps:4.1f}  PEAK:[{peak_bar}]  "
            keys = " [M]ode  [T]heme  [Q]uit "

        self._puts(self.stdscr, h - 2, 2,               status, border_a)
        self._puts(self.stdscr, h - 2, w - len(keys) - 2, keys, accent_a)

    @staticmethod
    def _format_time(seconds: float) -> str:
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins:02d}:{secs:02d}"


# ═══════════════════════════════════════════════════════════════════════
#  MAIN APPLICATION
# ═══════════════════════════════════════════════════════════════════════

class Sonix:
    """
    Top-level application. Wires AudioEngine + Renderer together,
    runs the render loop at ~TARGET_FPS, handles keyboard input.
    Supports both live microphone input and audio file playback.
    """

    MODES  = list(VisMode)
    THEMES = list(ColorTheme)

    def __init__(self, stdscr, args: argparse.Namespace, loopback_device: Optional[int] = None):
        self.stdscr = stdscr
        self.args = args
        self._frame = 0

        curses.curs_set(0)
        stdscr.nodelay(True)
        stdscr.timeout(14)

        try:
            self._mode = VisMode(args.mode)
        except ValueError:
            self._mode = VisMode.MIRROR

        try:
            self._theme = ColorTheme(args.theme)
        except ValueError:
            self._theme = ColorTheme.SYNTHWAVE

        self._mode_idx  = self.MODES.index(self._mode)
        self._theme_idx = self.THEMES.index(self._theme)

        _, w    = stdscr.getmaxyx()
        n_bands = max(20, min(128, (w - 4) // 2))

        self._file_mode = args.file is not None
        self._audio_engine: Optional[Union[AudioEngine, AudioFileEngine]] = None

        if self._file_mode:
            self._file_engine = AudioFileEngine(args.file, num_bands=n_bands)
            self._audio_engine = self._file_engine
            self._file_loaded = self._file_engine.load()
            if not self._file_loaded:
                print(f"\n  Error: Could not load audio file: {args.file}")
                print(f"  Supported formats: {', '.join(SUPPORTED_FORMATS)}\n")
                sys.exit(1)
        else:
            device = loopback_device if loopback_device is not None else args.device
            self._audio_engine = AudioEngine(device=device, num_bands=n_bands)

        self.renderer = Renderer(stdscr, self._theme)

        self._fps_ring = deque(maxlen=40)
        self._running  = True

        if self._file_mode and self._file_loaded:
            file_name = self._file_engine.file_name
            duration = self._file_engine.duration

    def _format_time(self, seconds: float) -> str:
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins:02d}:{secs:02d}"

    def _handle_input(self) -> None:
        try:
            key = self.stdscr.getch()
        except curses.error:
            return

        if key == -1:
            return

        if key in (ord('q'), ord('Q'), ord('x'), ord('X'), 27):
            self._running = False

        elif key in (ord('m'), ord('M')):
            self._mode_idx = (self._mode_idx + 1) % len(self.MODES)
            self._mode     = self.MODES[self._mode_idx]

        elif key in (ord('t'), ord('T')):
            self._theme_idx = (self._theme_idx + 1) % len(self.THEMES)
            self._theme     = self.THEMES[self._theme_idx]
            self.renderer.set_theme(self._theme)

        elif self._file_mode and self._file_loaded:
            if key in (ord(' '), ord('p'), ord('P')):
                if self._file_engine.is_playing():
                    self._file_engine.pause()
                elif self._file_engine.is_paused():
                    self._file_engine.resume()

            elif key in (ord('r'), ord('R')):
                self._file_engine.seek(0)
                self._file_engine.resume()

            elif key == ord(']'):
                pos = self._file_engine.get_position() + 5.0
                self._file_engine.seek(pos)

            elif key == 91:  # [
                pos = self._file_engine.get_position() - 5.0
                self._file_engine.seek(pos)

    def _render(self) -> None:
        mags      = self._audio_engine.magnitudes.copy()
        wave      = self._audio_engine.raw_wave.copy()
        beat      = self._audio_engine.beat_detected
        beat_int  = self._audio_engine.beat_intensity
        peak      = self._audio_engine.peak_magnitude

        self.stdscr.erase()

        m = self._mode
        if   m == VisMode.BARS:
            self.renderer.draw_bars(mags, beat, beat_int)
        elif m == VisMode.MIRROR:
            self.renderer.draw_mirror(mags, beat, beat_int)
        elif m == VisMode.WAVE:
            self.renderer.draw_wave(mags, wave, beat)
        elif m == VisMode.SYMMETRIC:
            self.renderer.draw_symmetric(mags, beat, beat_int)
        elif m == VisMode.BLOCKS:
            self.renderer.draw_blocks(mags, beat)
        elif m == VisMode.RADIAL:
            self.renderer.draw_radial(mags, beat, beat_int, self._frame)

        now = time.perf_counter()
        self._fps_ring.append(now)
        if len(self._fps_ring) >= 2:
            fps = (len(self._fps_ring) - 1) / (
                self._fps_ring[-1] - self._fps_ring[0] + 1e-9
            )
        else:
            fps = 0.0

        playback_info = None
        if self._file_mode and self._file_loaded:
            pos = self._file_engine.get_position()
            dur = self._file_engine.duration
            state = "PLAY" if self._file_engine.is_playing() else "PAUSE"
            playback_info = (pos, dur, state)

        self.renderer.draw_ui(self._mode, self._theme, fps, beat, peak, playback_info)
        self.stdscr.refresh()
        self._frame += 1

    def run(self) -> None:
        if self._file_mode:
            self._file_engine.play()

        while self._running:
            self._handle_input()
            self._render()

            if self._file_mode and self._file_loaded:
                if not self._file_engine.is_playing() and not self._file_engine.is_paused():
                    break

        if self._file_mode:
            self._file_engine.stop()


# ═══════════════════════════════════════════════════════════════════════
#  CLI
# ═══════════════════════════════════════════════════════════════════════

def list_devices() -> None:
    print(f"\n  {APP_NAME} — Audio Input Devices\n")
    print("  ─" * 30)
    devices = sd.query_devices()
    for i, dev in enumerate(devices):
        if dev["max_input_channels"] > 0:
            mark = " ◀ default" if i == sd.default.device[0] else ""
            print(f"  [{i:2d}]  {dev['name']}{mark}")
    print()


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog    = "sonix",
        description = f"SONIX v{VERSION} — Terminal Music Visualizer",
        formatter_class = argparse.RawDescriptionHelpFormatter,
        epilog  = f"""
Visualization modes:
  bars       Classic upward bar spectrum analyzer
  mirror     Symmetric bars growing from center (default)
  wave       Raw audio oscilloscope waveform
  symmetric  Left–right mirrored spectrum from center axis
  blocks     Sub-character precision with Unicode shading
  radial     Rotating circular spectrum art

Color themes:
  synthwave  Indigo → pink         (default)
  fire       Dark red → yellow
  ocean      Navy → cyan
  matrix     Dark green → lime
  mono       Black → white
  nebula     Dark purple → rose
  aurora     Teal → ice blue

Runtime keys (live mode):
  M          Cycle to next mode
  T          Cycle to next theme
  Q / ESC    Quit

Runtime keys (file mode):
  Space     Play / Pause
  R         Restart
  [         Seek back 5s
  ]         Seek forward 5s
  M         Cycle to next mode
  T         Cycle to next theme
  Q / ESC    Quit

System audio capture:
  Use --system-audio or --loopback to capture system audio instead of microphone

Screen recording tip:
  Use a terminal at ~220 × 50 cells for best results.
  Set font to a Nerd Font or similar for crisp Unicode blocks.
  Record at 60fps and crop to 16:9 before posting.
        """
    )

    p.add_argument("--mode",   "-m",
                   default="mirror",
                   choices=[v.value for v in VisMode],
                   help="Initial visualization mode (default: mirror)")

    p.add_argument("--theme",  "-t",
                   default="synthwave",
                   choices=[v.value for v in ColorTheme],
                   help="Initial color theme (default: synthwave)")

    p.add_argument("--device", "-d",
                   type=int, default=None, metavar="N",
                   help="Audio device index (see --list-devices)")

    p.add_argument("--list-devices", "-l",
                   action="store_true",
                   help="Print available audio input devices and exit")

    p.add_argument("--file", "-f",
                   type=str, default=None, metavar="FILE",
                   help="Audio file to play (MP3, FLAC, WAV, OGG, M4A)")

    p.add_argument("--system-audio", "-s",
                   action="store_true",
                   help="Capture system audio (attempts to find monitor)")

    return p.parse_args()


def main() -> None:
    args = parse_args()

    if args.list_devices:
        list_devices()
        sys.exit(0)

    loopback_created = False
    loopback_device = None
    
    if args.system_audio:
        # Try to find existing monitor/cava device first
        device = find_loopback_device()
        if device is not None:
            loopback_device = device
            print(f"  Found system audio device [{device}]")
        else:
            # No monitor found, create loopback
            loopback_created = setup_loopback()
            if loopback_created:
                loopback_device = find_loopback_device()
            if loopback_device is None:
                # Fallback to default
                loopback_device = 0
        
        print(f"  Starting SONIX with system audio...")

    signal.signal(signal.SIGINT, lambda s, f: sys.exit(0))

    def _run(stdscr):
        app = Sonix(stdscr, args, loopback_device)
        app.run()

    try:
        curses.wrapper(_run)
    except KeyboardInterrupt:
        pass

    if loopback_created:
        cleanup_loopback()

    print(f"\n  {APP_NAME} — session ended.\n")


if __name__ == "__main__":
    main()
