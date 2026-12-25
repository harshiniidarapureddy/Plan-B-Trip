"""Local-only, fail-closed moderation for new public social content.

Models are never fetched at request time. Install pinned ONNX files into
PLANB_MODERATION_DIR before enabling submissions. No remote inference occurs.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from django.conf import settings


class ModerationUnavailable(RuntimeError):
    pass


class ModerationRejected(ValueError):
    pass


_lock = threading.Lock()
_runtime = None
_text_session = None
_image_session = None
_tokenizer = None
_text_config = None


def _paths():
    root = Path(getattr(settings, 'PLANB_MODERATION_DIR', Path(settings.BASE_DIR) / 'models' / 'moderation'))
    return root, root / 'text-model.onnx', root / 'tokenizer.json', root / 'text-config.json', root / 'image-model.onnx'


def _load():
    global _runtime, _text_session, _image_session, _tokenizer, _text_config
    if _runtime is not None:
        return
    with _lock:
        if _runtime is not None:
            return
        root, text_model, tokenizer_file, config_file, image_model = _paths()
        missing = [str(p.name) for p in (text_model, tokenizer_file, config_file, image_model) if not p.is_file()]
        try:
            import numpy as np
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except Exception as exc:
            raise ModerationUnavailable('Local moderation runtime is not installed. Uploads are paused until it is ready.') from exc
        if missing:
            raise ModerationUnavailable('Local moderation models are not installed (' + ', '.join(missing) + '). Uploads are paused until they are ready.')
        try:
            tokenizer = Tokenizer.from_file(str(tokenizer_file))
            tokenizer.enable_truncation(max_length=256)
            with config_file.open('r', encoding='utf-8') as f:
                config = json.load(f)
            configured_labels = [str(v).lower() for v in config.get('id2label', {}).values()]
            if not configured_labels or not any(any(term in label for term in ('toxic', 'threat', 'insult', 'hate', 'obscene')) for label in configured_labels):
                raise ValueError('Text model config has no supported moderation labels')
            text_sess = ort.InferenceSession(str(text_model), providers=['CPUExecutionProvider'])
            image_sess = ort.InferenceSession(str(image_model), providers=['CPUExecutionProvider'])
            if not text_sess.get_inputs() or not image_sess.get_inputs():
                raise ValueError('ONNX model has no inputs')
        except Exception as exc:
            raise ModerationUnavailable('Local moderation models could not be loaded. Uploads are paused.') from exc
        _runtime, _tokenizer, _text_config, _text_session, _image_session = np, tokenizer, config, text_sess, image_sess


def moderate_text(text: str) -> None:
    text = (text or '').strip()
    # This pinned classifier is English-only. Keep unsupported scripts private
    # instead of treating an uncertain prediction as a pass.
    if any(ord(ch) > 0x024F and ch.isalpha() for ch in text):
        raise ModerationUnavailable('The local text model currently checks English only. This text was not shared.')
    if not text:
        _load()
        return
    _load()
    np = _runtime
    try:
        encoded = _tokenizer.encode(text)
        inputs = {}
        for spec in _text_session.get_inputs():
            name = spec.name
            if name == 'input_ids': values = encoded.ids
            elif name == 'attention_mask': values = encoded.attention_mask
            elif name == 'token_type_ids': values = encoded.type_ids
            else: raise ValueError('Unsupported text model input: ' + name)
            inputs[name] = np.asarray([values], dtype=np.int64)
        output = _text_session.run(None, inputs)[0][0]
        if not np.isfinite(output).all():
            raise ValueError('Non-finite text model output')
        logits = output.tolist()
        labels = _text_config.get('id2label', {})
        scores = {str(labels.get(str(i), labels.get(i, i))).lower(): 1.0 / (1.0 + __import__('math').exp(-max(-40.0, min(40.0, float(v))))) for i, v in enumerate(logits)}
        risk = ('toxic', 'severe_toxic', 'obscene', 'threat', 'insult', 'identity_hate', 'hate', 'harassment')
        risk_scores = [score for label, score in scores.items() if any(token in label for token in risk)]
        if not risk_scores:
            raise ValueError('Text model output labels are unsupported')
        if any(score >= 0.50 for score in risk_scores):
            raise ModerationRejected('The text needs editing before it can be shared. Please keep the post respectful and try again.')
    except ModerationRejected:
        raise
    except Exception as exc:
        raise ModerationUnavailable('The local text check failed. Nothing was shared; please try again later.') from exc


def _moderate_image(image) -> None:
    _load()
    np = _runtime
    from PIL import Image, ImageOps
    try:
        image.seek(0)
        with Image.open(image) as source:
            frame = ImageOps.exif_transpose(source).convert('RGB').resize((384, 384), Image.Resampling.BILINEAR)
            pixels = np.asarray(frame, dtype=np.float32)
            # Pinned Marqo NSFW ONNX model expects RGB scaled to [-1, 1].
            pixels = ((pixels / 255.0 - 0.5) / 0.5).transpose(2, 0, 1)[None, ...]
        spec = _image_session.get_inputs()[0]
        scores = _image_session.run(None, {spec.name: pixels})[0][0]
        if len(scores) != 2 or not np.isfinite(scores).all():
            raise ValueError('Unsupported image model output')
        # Model is pinned to kasimtmc/nsfw-image-detection-384-onnx; index 0=NSFW.
        shifted = scores - np.max(scores)
        probs = np.exp(shifted) / np.exp(shifted).sum()
        if float(probs[0]) >= 0.60:
            raise ModerationRejected('This image or video frame could not be approved for sharing. Choose another file.')
        image.seek(0)
    except ModerationRejected:
        raise
    except Exception as exc:
        raise ModerationUnavailable('The local image check failed. Nothing was shared; please try again later.') from exc


def _which_tool(name: str):
    found = shutil.which(name)
    if found or os.name != 'nt':
        return found
    # WinGet updates the user PATH, but an already-running dev server keeps
    # its old environment. Locate the installed per-user FFmpeg in place.
    local_app_data = os.environ.get('LOCALAPPDATA')
    if not local_app_data:
        return None
    packages = Path(local_app_data) / 'Microsoft' / 'WinGet' / 'Packages'
    if packages.is_dir():
        for candidate in packages.glob(f'Gyan.FFmpeg.Shared_*/ffmpeg-*/bin/{name}.exe'):
            if candidate.is_file():
                return str(candidate)
    return None


def moderate_upload(upload) -> None:
    """Inspect an uploaded image or up to four locally sampled video frames."""
    if upload is None:
        raise ModerationUnavailable('A media file is required for the local safety check.')
    name = str(getattr(upload, 'name', '')).lower()
    if name.endswith(('.jpg', '.jpeg', '.png', '.webp')):
        _moderate_image(upload)
        return
    if not name.endswith(('.mp4', '.webm')):
        raise ModerationRejected('Use a JPG, PNG, WebP, MP4, or WebM file.')
    ffmpeg = _which_tool('ffmpeg')
    ffprobe = _which_tool('ffprobe')
    if not ffmpeg or not ffprobe:
        raise ModerationUnavailable('Local video frame tools are not installed. Video uploads are paused; photo uploads may still work when local models are ready.')
    try:
        upload.seek(0)
        with tempfile.TemporaryDirectory(prefix='planb-mod-') as folder:
            source = Path(folder) / ('input' + ('.webm' if name.endswith('.webm') else '.mp4'))
            source.write_bytes(upload.read())
            probe = subprocess.run([ffprobe, '-v', 'error', '-show_entries', 'format=duration:stream=codec_type', '-of', 'json', str(source)], capture_output=True, text=True, timeout=10, check=False)
            if probe.returncode != 0:
                raise ModerationUnavailable('Video tracks and duration could not be checked. Nothing was shared.')
            metadata = json.loads(probe.stdout)
            stream_types = [stream.get('codec_type') for stream in metadata.get('streams', [])]
            if 'video' not in stream_types:
                raise ModerationRejected('The uploaded file does not contain a readable video stream.')
            if 'audio' in stream_types:
                raise ModerationRejected('Upload a silent video with no audio track. Audio cannot be reviewed here.')
            duration = float(metadata.get('format', {}).get('duration', 0))
            if not 0 < duration <= 180:
                raise ModerationRejected('Videos must be 3 minutes or shorter for the local safety check.')
            frames = []
            for index, fraction in enumerate((0.05, 0.35, 0.65, 0.95)):
                frame = Path(folder) / f'frame-{index:02d}.jpg'
                result = subprocess.run([ffmpeg, '-nostdin', '-v', 'error', '-ss', str(duration * fraction), '-i', str(source), '-frames:v', '1', '-vf', 'scale=384:384:force_original_aspect_ratio=decrease,pad=384:384:(ow-iw)/2:(oh-ih)/2', '-q:v', '3', str(frame)], capture_output=True, timeout=20, check=False)
                if result.returncode != 0 or not frame.is_file():
                    raise ModerationUnavailable('A sampled video frame could not be checked. Nothing was shared.')
                frames.append(frame)
            if not frames:
                raise ModerationUnavailable('Video frames could not be checked. Nothing was shared.')
            for frame in frames:
                with frame.open('rb') as f:
                    _moderate_image(f)
        upload.seek(0)
    except ModerationRejected:
        raise
    except Exception as exc:
        if isinstance(exc, ModerationUnavailable):
            raise
        raise ModerationUnavailable('Video checking failed. Nothing was shared; please try another file.') from exc


def moderate_submission(text: str, uploads) -> None:
    moderate_text(text)
    for upload in uploads:
        moderate_upload(upload)

