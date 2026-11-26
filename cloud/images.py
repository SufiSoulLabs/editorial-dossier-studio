"""Isolated Python 3.11 CUDA Modal images for Dollar Mechanics v2 (Simplicity Law <=300 lines)."""

from __future__ import annotations

import modal

APP_NAME = "dollar-mechanics-v2-studio"
VOLUME_NAME = "dm-v2-model-cache"

app = modal.App(APP_NAME)
model_cache = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)

_BASE_ENV = {
    "DEBIAN_FRONTEND": "noninteractive",
    "HF_HOME": "/cache/ml/huggingface",
    "TORCH_HOME": "/cache/ml/torch",
}
_TORCH_INDEX = "https://download.pytorch.org/whl/cu124"


def _cuda_py311_base() -> modal.Image:
    return (
        modal.Image.from_registry("nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04", add_python="3.11")
        .env(_BASE_ENV)
        .apt_install("ffmpeg", "libsndfile1", "libatomic1", "git")
    )


# 1. Qwen3-TTS-12Hz-1.7B-CustomVoice (Apache 2.0, L4 bfloat16, sdpa)
qwen_tts_image = (
    _cuda_py311_base()
    .pip_install("torch==2.6.0", "torchaudio==2.6.0", index_url=_TORCH_INDEX)
    .pip_install("qwen-tts", "soundfile", "numpy", "scipy")
    .add_local_python_source("cloud")
)

# 2. Resemble AI Chatterbox TTS (MIT, T4 + perth.DummyWatermarker guard)
chatterbox_image = (
    _cuda_py311_base()
    .pip_install("torch==2.6.0", "torchaudio==2.6.0", index_url=_TORCH_INDEX)
    .pip_install("chatterbox-tts", "soundfile", "numpy", "scipy")
    .add_local_python_source("cloud")
)

# 3. ACE-Step 1.5 XL (MIT, strictly L4 bfloat16 — see SCARS.md)
acestep_image = (
    _cuda_py311_base()
    .pip_install("torch==2.6.0", "torchaudio==2.6.0", index_url=_TORCH_INDEX)
    .pip_install(
        "git+https://github.com/huggingface/diffusers.git",
        "transformers",
        "accelerate",
        "soundfile",
        "numpy",
    )
    .add_local_python_source("cloud")
)

# 4. Faster-Whisper large-v3-turbo Gate 2 WER + EBU R128 Mastering
audio_qa_image = (
    modal.Image.from_registry("nvidia/cuda:12.4.1-cudnn-runtime-ubuntu22.04", add_python="3.11")
    .env({"DEBIAN_FRONTEND": "noninteractive", "HF_HOME": "/cache/ml/huggingface"})
    .apt_install("ffmpeg", "libsndfile1", "libatomic1")
    .pip_install("faster-whisper", "soundfile", "numpy", "scipy")
    .add_local_python_source("cloud")
)
