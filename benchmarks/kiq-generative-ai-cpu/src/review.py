"""Summarize generated pixels, without using pixel differences as quality scores."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from sdcpp_trials import BASE, EVID, LAB

REF=BASE/'inputs/reference-01.png'
A=BASE/'generated/a'
B=BASE/'generated/b'
C=BASE/'generated/c'
OUT=BASE/'output'


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def load_rgb(path):
    with Image.open(path) as im:
        return np.asarray(im.convert('RGB')).astype(np.float32)


def compare(group):
    base=load_rgb(REF)
    results=[]
    prev=None
    for f in group:
        pix=load_rgb(f)
        if pix.shape!=base.shape:
            with Image.open(REF) as ref:
                target=np.asarray(ref.convert('RGB').resize((pix.shape[1],pix.shape[0]),Image.Resampling.BILINEAR)).astype(np.float32)
        else:
            target=base
        results.append(dict(name=f.name,resolution=[pix.shape[1],pix.shape[0]],sha256=sha(f),
                            mae_against_reference=float(np.abs(pix-target).mean()),
                            mae_against_previous=float(np.abs(pix-prev).mean()) if prev is not None else None))
        prev=pix
    return results


def board(title,items,name,cols=4):
    if not items:
        return
    w,h=220,264
    gap=9
    header=32
    rows=(len(items)+cols-1)//cols
    result=Image.new('RGB',(cols*(w+gap)+gap,header+rows*(h+28+gap)),'#202538')
    draw=ImageDraw.Draw(result)
    draw.text((gap,10),title,fill='#ffffff')
    for i,(label,path) in enumerate(items):
        left=gap+(i%cols)*(w+gap)
        top=header+(i//cols)*(h+28+gap)
        draw.text((left,top+5),label,fill='#fff6d9')
        with Image.open(path) as im:
            tile=ImageOps.contain(im.convert('RGB'),(w,h),Image.Resampling.LANCZOS)
            result.paste(tile,(left+(w-tile.width)//2,top+22))
    result.save(OUT/name,quality=94)


def main():
    afiles=sorted(A.glob('*.png'))
    bfiles=[B/f'{f}.png' for f in ('left-plant','right-plant','airborne') if (B/f'{f}.png').exists()]
    board('IP-Adapter Plus | SD.cpp CPU | 320x384', [('Approved 01 reference crop',REF)]+
          [(f.stem,f) for f in afiles], 'a-keyposes.jpg')
    if bfiles:
        labeled=[('Approved 01 reference crop',REF)]
        for f in bfiles:
            labeled.extend(((f'{f.stem}: OpenPose',BASE/f'inputs/pose-{f.name}'),(f'{f.stem}: CPU output',f)))
        board('OpenVINO SD1.5 + ControlNet | CPU | 320x384',labeled,'b-pose-control.jpg',3)
    c_result={}
    movie=C/'kiq-animatediff-native.avi'
    if movie.is_file():
        probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_streams','-of','json',movie]))
        stream=probe['streams'][0]
        target=OUT/'kiq-animatediff-native-preview.mp4'
        subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-i',movie,'-c:v','libx264','-threads','3',
                        '-preset','fast','-crf','16','-profile:v','baseline','-pix_fmt','yuv420p',
                        '-movflags','+faststart','-an',target],check=True)
        expected=int(stream['nb_read_frames'])
        with tempfile.TemporaryDirectory(prefix='kiq-c-',dir=LAB/'work') as shots:
            directory=Path(shots)
            subprocess.run(['ffmpeg','-v','error','-nostdin','-i',target,'-threads','1',
                            '-start_number','0',str(directory/'%02d.png')],check=True)
            cfiles=sorted(directory.glob('*.png'))
            assert len(cfiles)==expected
            board(f'AnimateDiff CPU | {expected} frames | {stream["width"]}x{stream["height"]}',
                  [('Approved 01 reference crop',REF)]+[(f'Generated frame {int(p.stem)}',p) for p in cfiles],
                  'c-native-frames.jpg')
            c_result=dict(stream=stream,preview_sha256=sha(target),frames=compare(cfiles),native_avi_sha256=sha(movie))
    metrics=dict(note='Pixel differences measure change, not identity, posture accuracy, or natural motion.',
                 a=compare(afiles),b=compare(bfiles),c=c_result)
    (EVID/'image-review.json').write_text(json.dumps(metrics,indent=2)+'\n')
    print({k:len(v) if isinstance(v,list) else len(v.get('frames',[])) for k,v in metrics.items() if k!='note'})


if __name__=='__main__':
    main()
