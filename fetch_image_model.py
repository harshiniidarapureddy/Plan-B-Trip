import hashlib,os,urllib.request
from pathlib import Path
url='https://huggingface.co/kasimtmc/nsfw-image-detection-384-onnx/resolve/main/nsfw_vit_tiny_384_int8.onnx'
dest=Path(r'C:\Users\Harshini\Downloads\New folder (2)\Plan B Trip\models\moderation\image-model.onnx');dest.parent.mkdir(parents=True,exist_ok=True);part=dest.with_suffix('.onnx.part');expected='20cc99a8986320972273253325975203f2a647ca0010a1ac9c869a0dbb9eb77d';chunk=1024*1024
for retry in range(4):
 start=part.stat().st_size if part.exists() else 0
 req=urllib.request.Request(url,headers={'User-Agent':'PlanBTrip-local-moderation/1.0','Range':f'bytes={start}-{start+chunk-1}','Accept-Encoding':'identity'})
 try:
  with urllib.request.urlopen(req,timeout=35) as r:
   cr=r.headers.get('Content-Range','');print('range',r.status,cr,flush=True)
   if r.status!=206 or not cr.startswith(f'bytes {start}-'):raise RuntimeError('Unexpected Content-Range')
   data=r.read();actual_end=start+len(data)-1
   if not cr.startswith(f'bytes {start}-{actual_end}/'):raise RuntimeError('Range body length mismatch')
   with part.open('ab') as f:f.write(data)
   total=int(cr.rsplit('/',1)[1]);print('bytes',part.stat().st_size,'of',total,flush=True)
   if part.stat().st_size<total:continue
   if part.stat().st_size!=total:raise RuntimeError('File length mismatch')
   digest=hashlib.sha256(part.read_bytes()).hexdigest();print('sha256',digest,flush=True)
   if digest!=expected:raise RuntimeError('SHA256 mismatch')
   os.replace(part,dest);print('installed',dest);break
 except Exception as e:print('retry',retry,type(e).__name__,str(e),flush=True)
else:raise SystemExit('Image model download did not complete')
