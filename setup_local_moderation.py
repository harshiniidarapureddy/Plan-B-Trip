"""Download pinned public ONNX moderation models; no user content is sent."""
import hashlib
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent / 'models' / 'moderation'
ROOT.mkdir(parents=True, exist_ok=True)
TEXT_REV = '132a7637ce88346530d630e92dfa72a285cd502e'
FILES = {
    'text-model.onnx': f'https://huggingface.co/Xenova/toxic-bert/resolve/{TEXT_REV}/onnx/model_quantized.onnx',
    'tokenizer.json': f'https://huggingface.co/Xenova/toxic-bert/resolve/{TEXT_REV}/tokenizer.json',
    'text-config.json': f'https://huggingface.co/Xenova/toxic-bert/resolve/{TEXT_REV}/config.json',
    'image-model.onnx': 'https://huggingface.co/kasimtmc/nsfw-image-detection-384-onnx/resolve/main/nsfw_vit_tiny_384_int8.onnx',
}
IMAGE_SHA256 = '20cc99a8986320972273253325975203f2a647ca0010a1ac9c869a0dbb9eb77d'
TEXT_SHA256 = '620012c9bed13e3c58b9c959d160d955ff033a1a27528212b9da5b0aa4ac3f73'
TEXT_SIZE = 110720344

def download(name, url):
    dest = ROOT / name
    part = dest.with_suffix(dest.suffix + '.part')
    expected_size = TEXT_SIZE if name == 'text-model.onnx' else None
    chunk = 4 * 1024 * 1024
    while True:
        existing = part.stat().st_size if part.exists() else 0
        headers = {'User-Agent': 'PlanBTrip-local-moderation/1.0', 'Accept-Encoding': 'identity', 'Range': f'bytes={existing}-{existing + chunk - 1}'}
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as response:
            content_range = response.headers.get('Content-Range', '')
            if response.status != 206 or not content_range.startswith(f'bytes {existing}-'):
                raise RuntimeError(f'{name}: server did not return the requested byte range ({response.status}, {content_range})')
            body = response.read()
            span = content_range.split(' ', 1)[-1].split('/', 1)[0]
            first, last = map(int, span.split('-', 1))
            if first != existing or last - first + 1 != len(body):
                raise RuntimeError(f'{name}: Content-Range did not match the received bytes')
            with part.open('ab') as out:
                out.write(body)
            total = int(content_range.rsplit('/', 1)[1])
            if expected_size is not None and total != expected_size:
                raise RuntimeError(f'{name}: unexpected model size {total}')
        if part.stat().st_size == total:
            break
        if part.stat().st_size > total:
            raise RuntimeError(f'{name}: downloaded more than the server file size')
    digest = hashlib.sha256(part.read_bytes()).hexdigest()
    expected_digest = IMAGE_SHA256 if name == 'image-model.onnx' else TEXT_SHA256 if name == 'text-model.onnx' else None
    if expected_digest and digest != expected_digest:
        raise RuntimeError(f'{name}: SHA-256 mismatch; refusing this file')
    if name.endswith('.json'):
        json.loads(part.read_text(encoding='utf-8'))
    os.replace(part, dest)
    print(f'Installed {name} ({dest.stat().st_size:,} bytes; SHA-256 {digest})', flush=True)

for filename, url in FILES.items():
    if (ROOT / filename).exists():
        print(f'Keeping existing {filename}')
        continue
    print(f'Downloading {filename} from its pinned public model repository...')
    download(filename, url)

print('Models staged locally. Run `python manage.py check` and a moderation smoke test next.')
