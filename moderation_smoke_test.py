import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()

"""Synthetic local-only smoke checks for the configured moderation models."""
from io import BytesIO
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from plans.moderation import moderate_text, moderate_upload, ModerationRejected

moderate_text('We had a lovely day visiting the lake and the path was clean.')
try:
    moderate_text('You are a worthless idiot and everyone hates you.')
except ModerationRejected:
    pass
else:
    raise SystemExit('Text model did not block the synthetic abusive sample')

buf = BytesIO()
Image.new('RGB', (64, 64), (42, 128, 96)).save(buf, 'JPEG')
moderate_upload(SimpleUploadedFile('synthetic-safe.jpg', buf.getvalue(), content_type='image/jpeg'))
print('Synthetic safe text passed; synthetic abusive text was blocked; synthetic safe image passed.')
