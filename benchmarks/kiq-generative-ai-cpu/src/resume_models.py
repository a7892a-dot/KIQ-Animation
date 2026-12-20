"""Resume three large pinned Hugging Face weights with checked byte ranges."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from sdcpp_trials import MODELS, EVID

# Source revisions, LFS sizes and SHA-256 published by the model host.
WEIGHTS=(
 ('ov-openpose/unet/model.onnx',1724656160,'76472685e58e6ec08c9b78eb5e0b8ab7fcdc29d6cde01c65e0a502fd267de0c0',
  'jdp8/stable-diffusion-1-5-openpose-v11p-onnx/resolve/22abc46c62b073fd1a46a996cc521570ac7818c5/unet/model.onnx'),
 ('sd15.safetensors',4265146304,'6ce0161689b3853acaa03779ec93eafe75a02f4ced659bee03f50797806fa2fa',
  'stable-diffusion-v1-5/stable-diffusion-v1-5/resolve/451f4fe16113bff5a5d2269ed5ad43b0592e9a14/v1-5-pruned-emaonly.safetensors'),
 ('clip_vision_h.safetensors',2528373448,'6ca9667da1ca9e0b0f75e46bb030f7e011f44f86cbfb8d5a36590fcd7507b030',
  'h94/IP-Adapter/resolve/018e402774aeeddd60609b4ecdb7e298259dc729/models/image_encoder/model.safetensors'),
)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def fetch(part,location,start,end):
    cmd=['curl','--disable','-fsSL','--proto','=https','--proto-redir','=https','--retry','1',
         '--max-time','110','--range',f'{start}-{end}','--write-out','%{http_code}','-o',part,
         f'https://huggingface.co/{location}?download=true&kiq_range={start}']
    status=subprocess.check_output(cmd,text=True).strip()
    assert status=='206' and part.stat().st_size==end-start+1,(status,part.name)
    return part


def main():
    start_time=time.monotonic()
    evidence={}
    with tempfile.TemporaryDirectory(dir=MODELS,prefix='kiq-ranges-') as temp, ThreadPoolExecutor(10) as pool:
        work=Path(temp)
        futures={}
        specs={}
        for i,(name,size,digest_expected,location) in enumerate(WEIGHTS):
            dest=MODELS/name
            if dest.exists():
                assert dest.stat().st_size==size and digest(dest)==digest_expected
                evidence[name]=dict(bytes=size,sha256=digest_expected,reused_file=True)
                continue
            dest.parent.mkdir(parents=True,exist_ok=True)
            prefix=dest.with_name(dest.name+'.part')
            n=prefix.stat().st_size if prefix.exists() else 0
            assert n<=size
            pieces=[]
            for offset in range(n,size,128*1024*1024):
                final=min(size-1,offset+128*1024*1024-1)
                segment=work/f'{i}-{offset}'
                pieces.append(segment)
                futures[pool.submit(fetch,segment,location,offset,final)]=i
            specs[i]=(dest,prefix,n,size,digest_expected,pieces)
        completed={i:0 for i in specs}
        verified=set()
        def finish(i):
            dest,prefix,n,size,expected,parts=specs[i]
            with prefix.open('ab') as out:
                for f in parts:
                    with f.open('rb') as piece:
                        shutil.copyfileobj(piece,out,4*1024*1024)
            assert prefix.stat().st_size==size and digest(prefix)==expected,dest
            os.replace(prefix,dest)
            verified.add(i)
            name=str(dest.relative_to(MODELS))
            evidence[name]=dict(bytes=size,sha256=expected,resumed_prefix_bytes=n,
                                elapsed_s=time.monotonic()-start_time)
            print(f'{name} verified {size} bytes',flush=True)
        for i,spec in specs.items():
            if not spec[-1]:
                finish(i)
        for future in as_completed(futures):
            future.result()
            i=futures[future]
            completed[i]+=1
            if completed[i]==len(specs[i][-1]) and i not in verified:
                finish(i)
    (EVID/'model-transfer-resume.json').write_text(json.dumps(evidence,indent=2)+'\n')


if __name__=='__main__':
    main()
