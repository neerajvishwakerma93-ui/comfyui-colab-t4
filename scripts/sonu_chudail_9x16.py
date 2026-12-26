#!/usr/bin/env python3
"""
Sonu vs Chudail — Automated 9:16 (720x1280) Horror-Comedy Short Builder for Google Colab T4.

Pipeline:
1. Connects to local ComfyUI API (http://127.0.0.1:8188) — auto-starts ComfyUI temporarily if stopped.
2. Generates 9 visually consistent vertical scenes (512x896 SD 1.5 -> upscaled 720x1280)
   using a locked Scene Bible (same Sonu, bike, helmet, jacket, white-saree ghost, foggy forest road).
3. Synthesizes Hindi multi-voice dialogue/narration with edge-tts (Narrator, Sonu, Chudail).
4. Generates copyright-free SFX (whoosh, boom, riser, heartbeat, rain) & mood BGM beds,
   then mixes with ffmpeg sidechaincompress auto-ducking.
5. Renders smooth Ken Burns motion per shot, crossfades/concats into 9:16 H.264 MP4,
   optionally burns Devanagari subtitles via libass (fonts-noto-core), and auto-downloads in Colab.
"""

from __future__ import annotations

import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import wave
from pathlib import Path

COMFY_URL = os.environ.get("COMFY_URL", "http://127.0.0.1:8188").rstrip("/")
OUT_DIR = Path("/content/sonu_chudail" if os.path.exists("/content") else "./sonu_chudail")
SCENES_DIR = OUT_DIR / "scenes"
AUDIO_DIR = OUT_DIR / "audio"
CLIPS_DIR = OUT_DIR / "clips"
FINAL_MP4 = OUT_DIR / "sonu_chudail_9x16.mp4"
SRT_PATH = OUT_DIR / "sonu_chudail_9x16.srt"

GEN_W, GEN_H = 512, 896       # SD 1.5 native vertical 9:16-friendly size (multiples of 64)
VID_W, VID_H = 720, 1280      # Final YouTube Shorts / Reels 9:16 HD
FPS = 25
SAMPLE_RATE = 44100
BASE_SEED = 20261226

# ---------------------------------------------------------------------------
# LOCKED SCENE BIBLE (visual continuity across all 9 shots)
# ---------------------------------------------------------------------------
STYLE_PREFIX = (
    "cinematic bollywood horror comedy film still, photorealistic, vertical 9:16 composition, "
    "indian rural forest highway at 2 am, dense swirling white fog, tall dark banyan trees, "
    "dramatic cold teal-blue moonlight contrasting warm amber motorcycle headlight beam, "
    "35mm lens, shallow depth of field, high detail, consistent movie color grading"
)

SONU_BIBLE = (
    "same 25-year-old indian man Sonu wearing dark navy blue riding jacket, "
    "matte black motorcycle helmet with clear flip visor, riding a red and black indian commuter motorcycle"
)

CHUDAIL_BIBLE = (
    "same eerie indian female ghost wearing plain weathered white cotton saree with damp hem, "
    "long messy dark black hair partially covering pale face"
)

NEGATIVE_PROMPT = (
    "text, watermark, logo, subtitles, caption, cartoon, anime, 3d render, daylight, sunny, "
    "bright city traffic, extra fingers, extra legs, extra heads, deformed face, mutated hands, "
    "blurry low quality, distorted motorcycle, multiple motorcycles, modern sports car"
)

# Each shot has cause-and-effect continuity ("Therefore / But") with exact user Hindi script.
SHOTS = [
    {
        "id": "01_lift",
        "motion": "zoom_in",
        "bgm_mood": "suspense",
        "sfx": [("rain", 0.0, 0.22), ("whoosh", 0.0, 0.42)],
        "prompt": (
            f"{STYLE_PREFIX}, wide vertical establishing shot looking down lonely wet asphalt road, "
            f"{SONU_BIBLE} approaching slowly from foreground, warm yellow headlight piercing thick fog, "
            f"far ahead on roadside edge {CHUDAIL_BIBLE} standing alone raising one hand asking for a lift"
        ),
        "lines": [
            ("narrator", "रात के दो बजे थे। चारों तरफ घना कोहरा और सुनसान जंगल वाली सड़क। सोनू अपनी बाइक से घर जा रहा था। अचानक हेडलाइट की रोशनी में एक सफेद साड़ी वाली औरत हाथ देकर लिफ्ट मांगती दिखी।"),
            ("sonu", "इतनी रात को यहाँ कौन है? चलो मदद कर देता हूँ।"),
        ],
    },
    {
        "id": "02a_mirror",
        "motion": "zoom_in_fast",
        "bgm_mood": "dark",
        "sfx": [("boom", 0.2, 0.55), ("heartbeat", 1.0, 0.48)],
        "prompt": (
            f"{STYLE_PREFIX}, dramatic over-the-shoulder closeup focusing on round chrome motorcycle side-view mirror, "
            f"{SONU_BIBLE} visible blurred on edge, inside the side-view mirror reflection the rear passenger seat "
            f"is completely empty with only dark foggy road behind, tense eerie lighting, shocked eyes reflected slightly"
        ),
        "lines": [
            ("narrator", "सोनू ने बाइक रोकी। वह औरत बिना एक शब्द बोले चुपचाप पीछे बैठ गई। बाइक आगे बढ़ी, लेकिन जैसे ही सोनू ने साइड मिरर में देखा, उसके होश उड़ गए—मिरर में पीछे की सीट बिल्कुल खाली दिख रही थी!"),
        ],
    },
    {
        "id": "02b_feet",
        "motion": "pan_down",
        "bgm_mood": "dark",
        "sfx": [("boom", 0.1, 0.52), ("heartbeat", 0.5, 0.50)],
        "prompt": (
            f"{STYLE_PREFIX}, tense low-angle closeup near the rear footrest and red tail-light glow of the moving "
            f"red and black indian commuter motorcycle, lower edge of plain white cotton saree fluttering in wind, "
            f"pale bare feet twisted backwards pointing toward the rear road in chilling horror movie shot, dark asphalt motion blur"
        ),
        "lines": [
            ("narrator", "उसने घबराकर नीचे झांका तो देखा, उस औरत के पैर उल्टे थे।"),
        ],
    },
    {
        "id": "03_realize",
        "motion": "zoom_in",
        "bgm_mood": "suspense",
        "sfx": [("heartbeat", 0.0, 0.42)],
        "prompt": (
            f"{STYLE_PREFIX}, tight vertical portrait closeup of {SONU_BIBLE} through raised clear helmet visor, "
            f"subtle sweat drop on forehead, cold fear fading from his eyes and shifting into sharp clever determination, "
            f"cold blue dashboard glow illuminating his face against foggy forest background"
        ),
        "lines": [
            ("sonu", "ओ भाई... फँस गया! ये तो असली चुड़ैल है। अब अगर डरा तो गया, दिमाग लगाना पड़ेगा।"),
        ],
    },
    {
        "id": "04_speed_tree",
        "motion": "zoom_in_fast",
        "bgm_mood": "suspense",
        "sfx": [("riser", 0.0, 0.52), ("whoosh", 0.8, 0.45)],
        "prompt": (
            f"{STYLE_PREFIX}, intense dynamic action shot, {SONU_BIBLE} leaning forward gripping throttle with a wild "
            f"crazy wide grin behind clear helmet visor, heavy road speed motion blur, glowing warm headlight beam "
            f"locking directly onto a massive ancient banyan tree trunk dead ahead at roadside edge"
        ),
        "lines": [
            ("narrator", "तभी सोनू के चेहरे पर डर की जगह एक अजीब सी पागलपन भरी मुस्कान आ गई। उसने अचानक बाइक की स्पीड सौ के पार कर दी। सामने सड़क के किनारे एक बड़ा सा पेड़ आ रहा था।"),
        ],
    },
    {
        "id": "05_bluff",
        "motion": "zoom_in_fast",
        "bgm_mood": "dark",
        "sfx": [("riser", 0.0, 0.40)],
        "prompt": (
            f"{STYLE_PREFIX}, dramatic side-front tracking shot of {SONU_BIBLE} laughing hysterically while speeding "
            f"through swirling mist, glowing speedometer feeling, behind him on the pillion seat {CHUDAIL_BIBLE} "
            f"hair whipping violently in high wind, headlight glare rushing toward big dark tree shadow ahead"
        ),
        "lines": [
            ("sonu_crazy", "अरे दीदी, अच्छा हुआ आप मिल गईं! अकेले जाने में बोर हो रहा था... वैसे इस बाइक के ब्रेक फेल हो चुके हैं। अब सीधा सामने वाले पेड़ में ठोकूंगा, दोनों साथ में ऊपर चलेंगे!"),
        ],
    },
    {
        "id": "06_panic_chudail",
        "motion": "shake_zoom",
        "bgm_mood": "dark",
        "sfx": [("boom", 0.1, 0.55), ("whoosh", 0.4, 0.40)],
        "prompt": (
            f"{STYLE_PREFIX}, hilarious horror-comedy closeup of {CHUDAIL_BIBLE} sitting behind Sonu, "
            f"her spooky pale face suddenly wide-eyed and hilariously terrified in sheer panic, both hands gripping "
            f"the dark navy blue riding jacket shoulders of {SONU_BIBLE} tightly, wind-blown black hair, headlight glow ahead"
        ),
        "lines": [
            ("narrator", "यह सुनते ही चुड़ैल का डरावना चेहरा अचानक से एकदम घबराया हुआ हो गया। वह सोनू का कंधा पकड़कर ज़ोर से हिलाते हुए चिल्लाई,"),
            ("chudail_panic", "अरे पागल इंसान! मैं तो पहले से मरी हुई हूँ, पर तेरे जैसे पागल के साथ एक्सीडेंट नहीं करवाना! रोक... गाड़ी रोक!"),
        ],
    },
    {
        "id": "07_vanish",
        "motion": "zoom_out",
        "bgm_mood": "calm",
        "sfx": [("whoosh", 0.3, 0.55)],
        "prompt": (
            f"{STYLE_PREFIX}, wide vertical shot of {SONU_BIBLE} stopped calmly inches in front of the massive dark "
            f"banyan tree trunk, red brake light glowing brightly on wet asphalt, Sonu turning head over shoulder "
            f"looking at the empty rear seat where swirling pale ghostly smoke dissolves into the night fog"
        ),
        "lines": [
            ("narrator", "पेड़ से ठीक पहले सोनू ने आराम से ब्रेक मारकर बाइक रोक दी। जब उसने पीछे मुड़कर देखा, तो चुड़ैल डर के मारे धुआं बनकर गायब हो चुकी थी।"),
        ],
    },
    {
        "id": "08_punchline",
        "motion": "zoom_in",
        "bgm_mood": "calm",
        "sfx": [("boom", 0.2, 0.32)],
        "prompt": (
            f"{STYLE_PREFIX}, heroic witty portrait closeup of {SONU_BIBLE} stopped safely beside the foggy forest road "
            f"near the big banyan tree, one gloved hand flipping up his clear helmet visor, confident playful smirk "
            f"straight toward camera, warm amber headlight glow wrapping his jacket, cold teal forest mist behind"
        ),
        "lines": [
            ("narrator", "सोनू ने हेलमेट का शीशा ऊपर किया और मुस्कुराते हुए बोला,"),
            ("sonu_smirk", "ब्रेक तो एकदम सही थे... बस चुड़ैल उतारने के लिए उससे बड़ा पागल बनना पड़ता है!"),
        ],
    },
]

VOICE_PRESETS = {
    "narrator": ("hi-IN-MadhurNeural", "+2%", "+0Hz"),
    "sonu": ("hi-IN-MadhurNeural", "+4%", "+2Hz"),
    "sonu_crazy": ("hi-IN-MadhurNeural", "+10%", "+8Hz"),
    "sonu_smirk": ("hi-IN-MadhurNeural", "-4%", "+2Hz"),
    "chudail_panic": ("hi-IN-SwaraNeural", "+15%", "-12Hz"),
}


# ---------------------------------------------------------------------------
# AUDIO SYNTHESIS (Pure Python, 100% copyright-free)
# ---------------------------------------------------------------------------
def _write_wav(path: Path, samples: list[float], sample_rate: int = SAMPLE_RATE) -> None:
    with wave.open(str(path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        clipped = [max(-32767, min(32767, int(s * 32767.0))) for s in samples]
        wf.writeframes(struct.pack(f"<{len(clipped)}h", *clipped))


def generate_sfx(kind: str, out_wav: Path, duration: float = 1.6) -> Path:
    if out_wav.exists() and out_wav.stat().st_size > 1000:
        return out_wav
    rng = random.Random(42)
    n = int(SAMPLE_RATE * duration)
    samples: list[float] = []

    if kind == "whoosh":
        lp = 0.0
        for i in range(n):
            t = i / max(1, n - 1)
            env = math.sin(math.pi * t) ** 1.6
            alpha = 0.03 + 0.35 * env
            lp = lp + alpha * (rng.uniform(-1.0, 1.0) - lp)
            samples.append(lp * env * 0.9)
    elif kind == "boom":
        phase = 0.0
        for i in range(n):
            t = i / SAMPLE_RATE
            freq = 120.0 * math.exp(-t * 3.8) + 34.0
            phase += 2.0 * math.pi * freq / SAMPLE_RATE
            env = math.exp(-t * 2.8)
            samples.append((math.sin(phase) * 0.85 + math.sin(phase * 0.5) * 0.35) * env * 0.72)
    elif kind == "riser":
        dur = max(duration, 2.2)
        n = int(SAMPLE_RATE * dur)
        phase = 0.0
        lp = 0.0
        for i in range(n):
            u = i / max(1, n - 1)
            freq = 90.0 * (8.0 ** u)
            phase += 2.0 * math.pi * freq / SAMPLE_RATE
            env = (u ** 2.2) * (1.0 - max(0.0, (u - 0.94) / 0.06))
            lp = lp + (0.04 + 0.30 * u) * (rng.uniform(-1.0, 1.0) - lp)
            samples.append((0.55 * math.sin(phase) + 0.45 * lp) * env * 0.8)
    elif kind == "heartbeat":
        dur = max(duration, 2.0)
        n = int(SAMPLE_RATE * dur)
        for i in range(n):
            t = (i / SAMPLE_RATE) % 1.0
            def beat(dt: float, amp: float) -> float:
                return 0.0 if dt < 0 else amp * math.sin(2.0 * math.pi * 52.0 * dt) * math.exp(-dt * 18.0)
            samples.append(beat(t, 0.95) + beat(t - 0.22, 0.60))
    elif kind == "rain":
        dur = max(duration, 4.0)
        n = int(SAMPLE_RATE * dur)
        b0 = b1 = b2 = 0.0
        for i in range(n):
            u = i / max(1, n - 1)
            fade = min(1.0, u * 10.0, (1.0 - u) * 10.0)
            white = rng.uniform(-1.0, 1.0)
            b0 = 0.997 * b0 + white * 0.029
            b1 = 0.985 * b1 + white * 0.032
            b2 = 0.950 * b2 + white * 0.048
            samples.append((b0 + b1 + b2 + white * 0.035) * 1.4 * fade * 0.35)
    else:
        raise ValueError(f"Unknown SFX: {kind}")

    _write_wav(out_wav, samples)
    return out_wav


def generate_ambient_bgm(mood: str, duration: float, out_wav: Path) -> Path:
    dur = max(duration + 1.0, 3.0)
    n = int(SAMPLE_RATE * dur)
    if mood == "suspense":
        freqs, pulse_hz = (55.0, 65.41, 82.41, 110.0), 0.45
    elif mood == "dark":
        freqs, pulse_hz = (43.65, 65.41, 87.31, 92.50), 0.30
    elif mood == "calm":
        freqs, pulse_hz = (130.81, 164.81, 196.0, 246.94), 0.18
    else:
        raise ValueError(f"Unknown BGM mood: {mood}")

    samples = []
    for i in range(n):
        t = i / SAMPLE_RATE
        fade = min(1.0, t / 0.5, (dur - t) / 0.6)
        lfo = 0.72 + 0.28 * math.sin(2.0 * math.pi * pulse_hz * t)
        val = sum(
            math.sin(2.0 * math.pi * f * (1.0 + (idx - 1.5) * 0.0018) * t) / (idx + 1.3)
            for idx, f in enumerate(freqs)
        )
        samples.append(val * 0.42 * lfo * fade)
    _write_wav(out_wav, samples)
    return out_wav


# ---------------------------------------------------------------------------
# COMFYUI API CLIENT (reuses running server OR starts temporarily)
# ---------------------------------------------------------------------------
def is_comfy_up() -> bool:
    try:
        with urllib.request.urlopen(f"{COMFY_URL}/system_stats", timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def start_comfy_if_needed() -> subprocess.Popen | None:
    if is_comfy_up():
        print(f"✅ ComfyUI पहले से चालू है ({COMFY_URL}) — उसी का इस्तेमाल हो रहा है!")
        return None

    comfy_dir = Path("/content/ComfyUI")
    marker = Path("/content/.comfy_dir")
    if marker.exists():
        comfy_dir = Path(marker.read_text(encoding="utf-8").strip())
    if not (comfy_dir / "main.py").exists():
        raise FileNotFoundError(f"ComfyUI नहीं मिला: {comfy_dir}। पहले नोटबुक सेल 2 चलाएं।")

    log_path = Path("/content/comfy_server.log" if os.path.exists("/content") else "./comfy_server.log")
    log_fh = open(log_path, "w", encoding="utf-8")
    print("🚀 ComfyUI लोकल सर्वर शुरू किया जा रहा है (9 सीन बनाने के लिए)...")
    proc = subprocess.Popen(
        [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188"],
        cwd=str(comfy_dir),
        stdout=log_fh,
        stderr=subprocess.STDOUT,
    )
    for _ in range(180):
        if proc.poll() is not None:
            log_fh.flush()
            tail = log_path.read_text(encoding="utf-8", errors="replace")[-1500:]
            raise RuntimeError(f"ComfyUI स्टार्ट नहीं हुआ (exit code {proc.returncode})।\n{tail}")
        if is_comfy_up():
            print("✅ ComfyUI तैयार है!")
            return proc
        time.sleep(1)
    proc.terminate()
    log_fh.flush()
    tail = log_path.read_text(encoding="utf-8", errors="replace")[-1500:]
    raise TimeoutError(f"ComfyUI 3 मिनट में तैयार नहीं हुआ।\n{tail}")


def detect_checkpoint() -> str:
    try:
        with urllib.request.urlopen(f"{COMFY_URL}/object_info/CheckpointLoaderSimple", timeout=10) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        ckpts = info["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]
        if ckpts:
            preferred = "v1-5-pruned-emaonly-fp16.safetensors"
            return preferred if preferred in ckpts else ckpts[0]
    except Exception as e:
        print(f"⚠️ checkpoint auto-detect चेतावनी: {e}")
    return "v1-5-pruned-emaonly-fp16.safetensors"


def generate_comfy_image(prompt: str, seed: int, ckpt_name: str, out_png: Path) -> Path:
    if out_png.exists() and out_png.stat().st_size > 10_000:
        print(f"⏭️ कैश से लिया: {out_png.name}")
        return out_png

    workflow = {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": 24,
                "cfg": 7.5,
                "sampler_name": "euler_ancestral",
                "scheduler": "normal",
                "denoise": 1.0,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0],
            },
        },
        "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt_name}},
        "5": {"class_type": "EmptyLatentImage", "inputs": {"width": GEN_W, "height": GEN_H, "batch_size": 1}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 1]}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": NEGATIVE_PROMPT, "clip": ["4", 1]}},
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
        "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": f"sonu_{out_png.stem}", "images": ["8", 0]}},
    }

    req = urllib.request.Request(
        f"{COMFY_URL}/prompt",
        data=json.dumps({"prompt": workflow}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        prompt_id = json.loads(resp.read().decode("utf-8"))["prompt_id"]

    # Wait for completion
    for _ in range(240):
        with urllib.request.urlopen(f"{COMFY_URL}/history/{prompt_id}", timeout=15) as resp:
            hist = json.loads(resp.read().decode("utf-8"))
        if prompt_id in hist:
            outputs = hist[prompt_id].get("outputs", {})
            if "9" in outputs and outputs["9"].get("images"):
                img_info = outputs["9"]["images"][0]
                qs = urllib.parse.urlencode({
                    "filename": img_info["filename"],
                    "subfolder": img_info.get("subfolder", ""),
                    "type": img_info.get("type", "output"),
                })
                with urllib.request.urlopen(f"{COMFY_URL}/view?{qs}", timeout=30) as img_resp:
                    out_png.write_bytes(img_resp.read())
                print(f"🖼️ सीन बना: {out_png.name} ({out_png.stat().st_size // 1024} KB)")
                return out_png
            status = hist[prompt_id].get("status", {})
            if status.get("status_str") == "error":
                raise RuntimeError(f"ComfyUI error on {out_png.name}: {status}")
        time.sleep(1.0)
    raise TimeoutError(f"Timed out waiting for ComfyUI image: {out_png.name}")


# ---------------------------------------------------------------------------
# TTS + FFMPEG HELPERS
# ---------------------------------------------------------------------------
def get_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(res.stdout.strip())


def format_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    hh, ms = divmod(ms, 3_600_000)
    mm, ms = divmod(ms, 60_000)
    ss, ms = divmod(ms, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def write_srt(entries: list[tuple[float, float, str]], out_path: Path) -> None:
    blocks = []
    for idx, (start, end, text) in enumerate(entries, start=1):
        blocks.append(f"{idx}\n{format_srt_time(start)} --> {format_srt_time(end)}\n{text}\n")
    out_path.write_text("\n".join(blocks), encoding="utf-8")


def _apply_voice_fx(in_mp3: Path, out_mp3: Path, role: str) -> None:
    """Apply subtle tempo/pitch shaping via ffmpeg so fallback gTTS voices still sound distinct."""
    # (pitch_factor, tempo_factor)
    fx = {
        "narrator": (0.94, 1.10),
        "sonu": (1.02, 1.14),
        "sonu_crazy": (1.08, 1.20),
        "sonu_smirk": (0.98, 1.06),
        "chudail_panic": (1.22, 1.24),
    }
    pitch_f, tempo_f = fx.get(role, (1.0, 1.10))
    # asetrate changes pitch+speed; atempo compensates to reach target tempo
    target_rate = int(24000 * pitch_f)
    comp_tempo = max(0.5, min(2.0, tempo_f / pitch_f))
    af = f"aresample=24000,asetrate={target_rate},aresample=24000,atempo={comp_tempo:.3f}"
    tmp_out = out_mp3.with_suffix(".fx.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(in_mp3), "-af", af, "-c:a", "libmp3lame", "-q:a", "3", str(tmp_out)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    tmp_out.replace(out_mp3)


def synth_line(role: str, text: str, out_mp3: Path) -> Path:
    if out_mp3.exists() and out_mp3.stat().st_size > 1500:
        print(f"⏭️ ऑडियो कैश से लिया: {out_mp3.name}")
        return out_mp3

    voice, rate, pitch = VOICE_PRESETS[role]
    # 1. Try edge-tts first (with polite backoff for Colab datacenter IP drops)
    for attempt in range(1, 3):
        try:
            cmd = [
                "edge-tts", "--voice", voice,
                f"--rate={rate}", f"--pitch={pitch}",
                "--text", text, "--write-media", str(out_mp3),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            if out_mp3.exists() and out_mp3.stat().st_size > 1500:
                time.sleep(0.8)
                return out_mp3
        except Exception as e:
            print(f"⚠️ edge-tts कोशिश {attempt}/2 फेल ({role}): {str(e)[:120]}")
            if out_mp3.exists():
                out_mp3.unlink(missing_ok=True)
            time.sleep(1.5 * attempt)

    # 2. Automatic guaranteed fallback: Google TTS (gTTS Hindi) + character pitch/tempo FX
    print(f"🔄 gTTS हिंदी बैकअप आवाज़ इस्तेमाल हो रही है ({role})...")
    from gtts import gTTS
    raw_mp3 = out_mp3.with_suffix(".raw.mp3")
    gTTS(text=text, lang="hi", tld="co.in", slow=False).save(str(raw_mp3))
    _apply_voice_fx(raw_mp3, out_mp3, role)
    raw_mp3.unlink(missing_ok=True)
    if not (out_mp3.exists() and out_mp3.stat().st_size > 1000):
        raise RuntimeError(f"ऑडियो नहीं बन पाया: {out_mp3}")
    return out_mp3


def concat_audio_files(parts: list[Path], out_m4a: Path) -> Path:
    if len(parts) == 1:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(parts[0]), "-ar", str(SAMPLE_RATE), "-ac", "2",
             "-c:a", "aac", "-b:a", "192k", str(out_m4a)],
            check=True,
        )
        return out_m4a

    inputs: list[str] = []
    labels = []
    filters = []
    for idx, p in enumerate(parts):
        inputs += ["-i", str(p)]
        filters.append(f"[{idx}:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,apad=pad_dur=0.18[a{idx}]")
        labels.append(f"[a{idx}]")
    filters.append(f"{''.join(labels)}concat=n={len(parts)}:v=0:a=1[out]")
    subprocess.run(
        ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
         "-map", "[out]", "-c:a", "aac", "-b:a", "192k", str(out_m4a)],
        check=True,
    )
    return out_m4a


def mix_scene_audio(voice_m4a: Path, bgm_wav: Path, sfx_events: list[tuple[float, Path, float]], out_m4a: Path) -> Path:
    voice_dur = get_duration(voice_m4a)
    total_dur = voice_dur + 0.35

    inputs = ["-i", str(voice_m4a), "-stream_loop", "-1", "-i", str(bgm_wav)]
    fade_out_start = max(0.0, total_dur - 0.6)
    filters = [
        f"[0:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,apad=pad_dur=0.35,asplit=2[vo_mix][vo_sc]",
        f"[1:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,atrim=0:{total_dur:.3f},"
        f"asetpts=PTS-STARTPTS,volume=0.22,afade=t=out:st={fade_out_start:.3f}:d=0.6[bgm_raw]",
        "[bgm_raw][vo_sc]sidechaincompress=threshold=0.03:ratio=6.0:attack=25:release=280:makeup=1[bgm_ducked]",
    ]
    mix_labels = ["[vo_mix]", "[bgm_ducked]"]

    for idx_off, (delay_sec, sfx_path, vol) in enumerate(sfx_events, start=2):
        inputs += ["-i", str(sfx_path)]
        delay_ms = max(0, int(delay_sec * 1000))
        lbl = f"[sfx{idx_off}]"
        filters.append(
            f"[{idx_off}:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,"
            f"volume={vol:.3f},adelay={delay_ms}|{delay_ms}{lbl}"
        )
        mix_labels.append(lbl)

    filters.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:"
        f"dropout_transition=0:normalize=0,alimiter=limit=0.95[out]"
    )
    subprocess.run(
        ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters),
         "-map", "[out]", "-t", f"{total_dur:.3f}", "-c:a", "aac", "-b:a", "192k", str(out_m4a)],
        check=True,
    )
    return out_m4a


def render_shot_clip(image_png: Path, audio_m4a: Path, motion: str, out_mp4: Path) -> Path:
    duration = get_duration(audio_m4a)
    total_frames = max(1, int(round(duration * FPS)))

    base = f"scale={VID_W*2}:{VID_H*2}:force_original_aspect_ratio=increase,crop={VID_W*2}:{VID_H*2}"
    if motion == "zoom_in_fast":
        zp = f"zoompan=z='min(zoom+0.0022,1.20)':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={VID_W}x{VID_H}:fps={FPS}"
    elif motion == "zoom_out":
        zp = f"zoompan=z='if(lte(on,1),1.15,max(1.0,zoom-0.0012))':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={VID_W}x{VID_H}:fps={FPS}"
    elif motion == "pan_down":
        zp = f"zoompan=z='1.12':d={total_frames}:x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(on/{total_frames})':s={VID_W}x{VID_H}:fps={FPS}"
    elif motion == "shake_zoom":
        zp = f"zoompan=z='min(zoom+0.0018,1.18)':d={total_frames}:x='iw/2-(iw/zoom/2)+sin(on*1.7)*6':y='ih/2-(ih/zoom/2)+cos(on*2.3)*5':s={VID_W}x{VID_H}:fps={FPS}"
    else:  # zoom_in
        zp = f"zoompan=z='min(zoom+0.0011,1.14)':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={VID_W}x{VID_H}:fps={FPS}"

    vf = f"{base},{zp},format=yuv420p"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(image_png),
            "-i", str(audio_m4a),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{duration:.3f}",
            "-movflags", "+faststart",
            str(out_mp4),
        ],
        check=True,
    )
    return out_mp4


def concat_video_clips(clips: list[Path], out_mp4: Path) -> Path:
    list_file = OUT_DIR / "concat_list.txt"
    list_file.write_text("".join(f"file '{c.resolve()}'\n" for c in clips), encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out_mp4)],
        check=True,
    )
    return out_mp4


def has_libass_subtitles() -> bool:
    import re
    res = subprocess.run(["ffmpeg", "-filters"], capture_output=True, text=True)
    return bool(re.search(r"\bsubtitles\b", res.stdout))


def burn_hindi_subtitles(in_mp4: Path, srt_path: Path, out_mp4: Path) -> bool:
    if not has_libass_subtitles():
        print("ℹ️ ffmpeg में libass subtitles फ़िल्टर नहीं है — बिना सबटाइटल के क्लीन वीडियो दिया जा रहा है।")
        shutil.copyfile(in_mp4, out_mp4)
        return False
    # Install Noto Devanagari font silently if on Debian/Colab
    if shutil.which("apt-get") and not Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf").exists():
        subprocess.run(["apt-get", "-qq", "install", "-y", "fonts-noto-core"], check=False)
    style = "FontName=Noto Sans Devanagari,FontSize=15,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1,Alignment=2,MarginV=45"
    srt_escaped = str(srt_path.resolve()).replace("\\", "/").replace(":", "\\:")
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(in_mp4),
                "-vf", f"subtitles='{srt_escaped}':force_style='{style}'",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                "-c:a", "copy", "-movflags", "+faststart", str(out_mp4),
            ],
            check=True,
        )
        return True
    except subprocess.CalledProcessError as e:
        print(f"⚠️ सबटाइटल बर्न नहीं हुए ({e}), क्लीन MP4 रखा जा रहा है।")
        shutil.copyfile(in_mp4, out_mp4)
        return False


def ensure_deps() -> None:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg नहीं मिला! पहले Colab में सेल 2 चलाएं।")
    missing = []
    if not shutil.which("edge-tts"):
        missing.append("edge-tts")
    try:
        import gtts  # noqa: F401
    except ImportError:
        missing.append("gTTS")
    if missing:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)


def main() -> None:
    for d in (OUT_DIR, SCENES_DIR, AUDIO_DIR, CLIPS_DIR):
        d.mkdir(parents=True, exist_ok=True)
    ensure_deps()

    started_proc = start_comfy_if_needed()
    try:
        ckpt = detect_checkpoint()
        print(f"🎨 Checkpoint: {ckpt} | Size: {GEN_W}x{GEN_H} -> {VID_W}x{VID_H} (9:16)")

        # 1. Generate all 9 consistent scene images via ComfyUI
        scene_pngs: list[Path] = []
        for idx, shot in enumerate(SHOTS):
            png_path = SCENES_DIR / f"{shot['id']}.png"
            generate_comfy_image(shot["prompt"], BASE_SEED + idx * 7, ckpt, png_path)
            scene_pngs.append(png_path)
    finally:
        if started_proc is not None and started_proc.poll() is None:
            started_proc.terminate()
            try:
                started_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                started_proc.kill()
            print("ℹ️ अस्थायी ComfyUI सर्वर बंद कर दिया गया।")

    # 2. Generate TTS, SFX, BGM, and render each 9:16 clip
    srt_entries: list[tuple[float, float, str]] = []
    timeline_cursor = 0.0
    clips: list[Path] = []
    bgm_cache: dict[str, Path] = {}

    for shot, img_png in zip(SHOTS, scene_pngs):
        sid = shot["id"]
        line_mp3s: list[Path] = []
        shot_line_start = timeline_cursor
        for l_idx, (role, text) in enumerate(shot["lines"]):
            mp3 = AUDIO_DIR / f"{sid}_line{l_idx}.mp3"
            synth_line(role, text, mp3)
            dur = get_duration(mp3)
            srt_entries.append((shot_line_start, shot_line_start + dur, text))
            shot_line_start += dur + (0.18 if len(shot["lines"]) > 1 else 0.0)
            line_mp3s.append(mp3)

        voice_m4a = AUDIO_DIR / f"{sid}_voice.m4a"
        concat_audio_files(line_mp3s, voice_m4a)

        mood = shot["bgm_mood"]
        if mood not in bgm_cache:
            bgm_wav = AUDIO_DIR / f"bgm_{mood}.wav"
            generate_ambient_bgm(mood, 18.0, bgm_wav)
            bgm_cache[mood] = bgm_wav

        sfx_events: list[tuple[float, Path, float]] = []
        for s_kind, delay, vol in shot["sfx"]:
            s_wav = generate_sfx(s_kind, AUDIO_DIR / f"sfx_{s_kind}.wav")
            sfx_events.append((delay, s_wav, vol))

        mixed_m4a = AUDIO_DIR / f"{sid}_mixed.m4a"
        mix_scene_audio(voice_m4a, bgm_cache[mood], sfx_events, mixed_m4a)
        clip_dur = get_duration(mixed_m4a)
        timeline_cursor += clip_dur

        clip_mp4 = CLIPS_DIR / f"{sid}.mp4"
        render_shot_clip(img_png, mixed_m4a, shot["motion"], clip_mp4)
        clips.append(clip_mp4)
        print(f"🎬 क्लिप तैयार: {sid}.mp4 ({clip_dur:.1f}s)")

    # 3. Concatenate + subtitles + auto-download
    write_srt(srt_entries, SRT_PATH)
    raw_mp4 = OUT_DIR / "sonu_chudail_raw_9x16.mp4"
    concat_video_clips(clips, raw_mp4)
    sub_ok = burn_hindi_subtitles(raw_mp4, SRT_PATH, FINAL_MP4)

    total_sec = get_duration(FINAL_MP4)
    size_mb = FINAL_MP4.stat().st_size / (1024 * 1024)
    print("=" * 65)
    print(f"🎉 फाइनल 9:16 वीडियो तैयार है! ({total_sec:.1f}s, {size_mb:.2f} MB)")
    print(f"📁 वीडियो: {FINAL_MP4}")
    print(f"📝 सबटाइटल SRT: {SRT_PATH} (burned={sub_ok})")
    print("=" * 65)

    # Only attempt Colab browser download when running directly inside an IPython kernel.
    # When invoked as a subprocess from a notebook cell, the outer cell handles files.download().
    try:
        from IPython import get_ipython
        ipy = get_ipython()
        if ipy is not None and getattr(ipy, "kernel", None) is not None:
            from google.colab import files
            files.download(str(FINAL_MP4))
            print("⬇️ वीडियो सीधे आपके Downloads में भेज दिया गया!")
    except Exception:
        pass


if __name__ == "__main__":
    main()
