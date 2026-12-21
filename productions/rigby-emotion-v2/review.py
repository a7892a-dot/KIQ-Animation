"""Write the expression atlas and verify the full decoded video and the same-time before/after."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont, ImageOps


HERE=Path(__file__).resolve().parent


def render_frame(path, timestamp):
    content=subprocess.check_output(['ffmpeg','-v','error','-ss',str(timestamp),'-i',str(path),
                                     '-frames:v','1','-f','image2pipe','-c:v','png','-threads','1','-'])
    return Image.open(io.BytesIO(content)).convert('RGB')


def atlas(gallery):
    data=json.loads((HERE/'expressions.json').read_text())
    rows, cols = 3, 4
    card_w,card_h=256,285
    sheet=Image.new('RGB',(cols*card_w,rows*card_h),'#1b2335')
    d=ImageDraw.Draw(sheet)
    font=ImageFont.load_default(size=19)
    fingerprints=set()
    for i,entry in enumerate(data['presets']):
        p=Path(gallery)/f'face_{i:04}.png'
        x=i%cols*card_w
        y=i//cols*card_h
        with Image.open(p) as picture:
            frame=picture.crop((275,505,758,1110))
            fingerprints.add(hashlib.sha256(frame.tobytes()).hexdigest())
            sheet.paste(ImageOps.contain(frame,(card_w-14,card_h-30),Image.Resampling.LANCZOS),(x+7,y+6))
        d.text((x+8,y+card_h-25),entry['id'].replace('-',' ').title(),font=font,fill='white')
    sheet.save(HERE/'expression-gallery.jpg',quality=93,subsampling=0)
    if len(fingerprints) != len(data['presets']):
        raise RuntimeError('The expression renders are not all distinct.')
    return len(fingerprints)


def comparison():
    sources=[HERE.parent/'rigby-gym-run/kiq-gym-run.mp4',HERE/'kiq-gym-run-v2.mp4']
    timestamps=[.25,1.23,2.20,3.56,4.9]
    tile_w,tile_h=216,384
    header=32
    grid=Image.new('RGB',(len(timestamps)*tile_w,2*(tile_h+header)),'#1b2335')
    d=ImageDraw.Draw(grid)
    font=ImageFont.load_default(size=16)
    for r,(source,label) in enumerate(zip(sources,('V1','V2'))):
        y=r*(tile_h+header)
        for i,t in enumerate(timestamps):
            picture=render_frame(source,t).resize((tile_w,tile_h),Image.Resampling.LANCZOS)
            grid.paste(picture,(i*tile_w,y+header))
            d.text((i*tile_w+8,y+7),f'{label}  {t:.2f}s',font=font,fill='white')
    grid.save(HERE/'v1-v2-comparison.jpg',quality=92,subsampling=0)


def verify(expressions):
    info=json.loads((HERE/'mp4-probe.json').read_text())
    streams={s['codec_type']:s for s in info['streams']}
    v,a=streams['video'],streams['audio']
    assert (v['codec_name'],v['width'],v['height'],v['nb_read_frames'],v['avg_frame_rate'])==('h264',1080,1920,'150','30/1')
    assert (a['codec_name'],a['sample_rate'],a['channels'])==('aac','48000',2)
    assert all(float(s['duration'])==5.0 for s in (v,a))
    p=subprocess.check_output(['ffmpeg','-v','error','-i',str(HERE/'kiq-gym-run-v2.mp4'),'-map','0:v:0','-f','framemd5','-'],text=True)
    hashes=[row.rsplit(',',1)[1].strip() for row in p.splitlines() if not row.startswith('#')]
    assert len(hashes)==len(set(hashes))==150
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(HERE/'kiq-gym-run-v2.mp4'),
                    '-map','0:a:0','-f','null','-'],check=True)
    (HERE/'decode-check.json').write_text(json.dumps({'decodedFrames':len(hashes),'uniqueFrames':len(set(hashes)),
        'durationSeconds':5,'audioDecoded':True,'uniqueExpressionRenders':expressions},indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('gallery',type=Path)
    args=parser.parse_args()
    expression_count=atlas(args.gallery)
    comparison()
    verify(expression_count)
