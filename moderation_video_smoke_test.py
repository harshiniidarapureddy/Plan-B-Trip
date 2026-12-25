import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django;django.setup()
from urllib.request import Request,urlopen
import shutil,subprocess,tempfile
from pathlib import Path
from django.test import override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from plans.moderation import moderate_upload, _which_tool
url='https://upload.wikimedia.org/wikipedia/commons/5/50/Golden_temple_timelapse.webm'
with urlopen(Request(url,headers={'User-Agent':'PlanBTrip local moderation verification/1.0'}),timeout=60) as response: data=response.read()
print('licensed silent sample bytes',len(data))
with override_settings(PLANB_MODERATION_DIR=r'C:\Users\Harshini\Downloads\New folder (2)\Plan B Trip\models\moderation'):
 moderate_upload(SimpleUploadedFile('golden-temple-silent.webm',data,content_type='video/webm'))
print('moderate_upload passed four sampled frames through local CPU image inference')
ffmpeg=_which_tool('ffmpeg')
if not ffmpeg:raise SystemExit('ffmpeg is not available on PATH')
with tempfile.TemporaryDirectory(prefix='planb-ai-audio-test-') as folder:
 path=Path(folder)/'synthetic-audio-track.webm'
 subprocess.run([ffmpeg,'-nostdin','-v','error','-f','lavfi','-i','color=c=green:s=64x64:d=1','-f','lavfi','-i','anullsrc=r=44100:cl=stereo','-shortest','-c:v','libvpx-vp9','-c:a','libopus',str(path)],check=True,timeout=30)
 try:
  with override_settings(PLANB_MODERATION_DIR=r'C:\Users\Harshini\Downloads\New folder (2)\Plan B Trip\models\moderation'):
   moderate_upload(SimpleUploadedFile('synthetic-audio-track.webm',path.read_bytes(),content_type='video/webm'))
 except Exception as e:
  from plans.moderation import ModerationRejected
  if not isinstance(e,ModerationRejected) or 'no audio track' not in str(e):raise
  print('synthetic video with an audio stream correctly rejected')
 else:raise SystemExit('audio track was not rejected')

