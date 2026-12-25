# Local AI moderation

New place posts, reels, 24-hour moments, and edited travel experiences run through local model inference before they can be shared. If the models or video-frame tool are missing or error, a submitted item is saved as a private owner-only draft and is not distributed. Ordinary comments continue to work for people who can view the post. Staff approval remains required for public items; the admin approval actions recheck them locally.

The app does not send text, photos, or videos to an AI service. Public model artifacts are fetched only by the setup script below. This implementation uses the pinned ONNX export of [Xenova/toxic-bert](https://huggingface.co/Xenova/toxic-bert) for English text and [the Apache-2.0 Marqo NSFW ONNX export](https://huggingface.co/kasimtmc/nsfw-image-detection-384-onnx) for image frames. The image classifier can flag swimwear and artwork; it can also miss unsafe material. A model pass is not a guarantee of safety.

## Install locally

From the project root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r moderation-requirements.txt
.\.venv\Scripts\python.exe setup_local_moderation.py
```

The model files go only under `models\moderation`. They are not database rows or user uploads. The image model is SHA-256 checked. The text model uses a pinned repository revision. No remote code is loaded.

For video uploads, install `ffmpeg` and `ffprobe` on PATH. The server samples four frames across clips up to three minutes. The server rejects every video containing an audio stream, then checks four frames across clips up to three minutes.

Restart the local server after installation, then run the synthetic test:

```powershell
.\.venv\Scripts\python.exe moderation_smoke_test.py
```

The text model is English-only. Non-English script text is held back rather than treated as approved. Subtle abuse, sarcasm, context, and image mistakes are possible; staff review remains necessary for public content. If AI checks are unavailable, a new place post, reel, moment, or experience can still be saved as private for its owner. It is not shared with others. Ordinary comments continue to work for people who can view the post.

## Current machine status

CPU runtime 1.32.0 and Tokenizers 0.22.2 are installed in the project virtual environment. The pinned English text model (110,720,344 bytes) and the Apache-2.0 image model (6,661,897 bytes) are installed and SHA-256 checked. `moderation_smoke_test.py` passed a synthetic safe caption, blocked a synthetic abusive caption, and passed a synthetic safe image through CPU inference. FFmpeg/ffprobe 9.1 were installed with WinGet. The verified Golden Temple catalogue WebM has a video stream and no audio stream; its four sampled frames passed local CPU image inference. A synthetic WebM with an audio stream was rejected. A scratch-database end-to-end test confirmed safe public post, moment, and experience submissions stay queued until staff rechecks them, then become visible; an abusive caption was blocked. When the model directory is missing or a check fails, submissions are saved privately for the owner only. Comments continue to work. The text classifier checks English toxicity, the image classifier checks NSFW probability, and the video check samples four frames. These models do not decide whether content is tourist-relevant, and neither classifier is a guarantee of safety. Public staff review is still required.
