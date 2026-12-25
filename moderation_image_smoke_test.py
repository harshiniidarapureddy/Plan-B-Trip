from io import BytesIO
from pathlib import Path
import numpy as np, onnxruntime as ort
from PIL import Image
import plans.moderation as m
session=ort.InferenceSession(str(Path(__file__).resolve().parent/'models'/'moderation'/'image-model.onnx'),providers=['CPUExecutionProvider'])
m._runtime=np;m._image_session=session;m._load=lambda:None
buf=BytesIO();Image.new('RGB',(64,64),(42,128,96)).save(buf,'JPEG');buf.seek(0)
m._moderate_image(buf)
print('moderation._moderate_image passed synthetic safe image via CPU ONNX inference')
try:m.moderate_text('Lovely visit and scenic walk.')
except m.ModerationUnavailable as e:print('full text moderation correctly unavailable:',str(e))
else:raise SystemExit('unexpected full text moderation pass without text model')
