"""Review preservation and timing against the withheld true 30 FPS evidence."""
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw
from experiment import LAB, ROI, OUT, INPUTS, EVIDENCE, image, path_for, write_json

REGIONS={
    'whole':(0,0,360,640),
    'style_roi':ROI,
    'head_box':(109,208,244,342),
    'lower_body_box':(98,338,240,444),
}
MID=tuple(range(1,88,2))


def stack(name):
    return np.stack([np.asarray(image(path_for(LAB/name,n))) for n in range(90)])


def score(actual,ref,positions):
    values={}
    for label,(x0,y0,x1,y1) in REGIONS.items():
        delta=actual[positions,y0:y1,x0:x1].astype(np.float32)-ref[positions,y0:y1,x0:x1]
        mse=float(np.mean(delta**2))
        values[label]=dict(mae=float(np.mean(np.abs(delta))),psnr_db=10*math.log10(255**2/mse) if mse else None)
    return values


def average_neighbor(array,region=ROI):
    x0,y0,x1,y1=region
    a=array[:,y0:y1,x0:x1].astype(np.float32)
    frame=np.abs(np.diff(a,axis=0)).mean((1,2,3))
    return dict(mean_rgb_delta=float(frame.mean()),p95_rgb_delta=float(np.percentile(frame,95)),
                max_rgb_delta=float(frame.max()),identical_adjacent=int(np.sum(frame==0)))


def sheet(col_names,row_names,cells,out,width,height):
    left=100 if any(row_names) else 0
    top=26
    gutter=6
    canvas=Image.new('RGB',(left+len(col_names)*(width+gutter)+gutter,
                            top+len(row_names)*(height+gutter)+gutter),'#202438')
    draw=ImageDraw.Draw(canvas)
    for j,name in enumerate(col_names):
        draw.text((left+gutter+j*(width+gutter),7),name,fill='#f9faff')
    for i,name in enumerate(row_names):
        y=top+gutter+i*(height+gutter)
        draw.text((6,y+7),name,fill='#f9faff')
        for j,im in enumerate(cells[i]):
            pic=im.copy()
            pic.thumbnail((width,height),Image.Resampling.LANCZOS)
            canvas.paste(pic,(left+gutter+j*(width+gutter)+(width-pic.width)//2,y+(height-pic.height)//2))
    canvas.save(out,quality=92)


def main():
    truth=stack('truth')
    rife=stack('rife')
    ebs=stack('ebsynth')
    combo=stack('ebsynth-rife')
    ref_mid=truth[list(MID)]
    before=truth[[n-1 for n in MID]]
    after=truth[[n+1 for n in MID]]
    blend=np.rint((before.astype(np.float32)+after)/2).astype(np.uint8)
    i=np.arange(len(MID))
    odd={
        'nearest_left':score(before,ref_mid,i),
        'linear_blend':score(blend,ref_mid,i),
        'rife':score(rife[list(MID)],ref_mid,i),
        'ebsynth':score(ebs[list(MID)],ref_mid,i),
        'ebsynth_rife':score(combo[list(MID)],ref_mid,i),
    }
    anchor=[*range(0,90,2),89]
    assert np.array_equal(truth[anchor],rife[anchor])
    assert np.array_equal(ebs[anchor],combo[anchor])
    x0,y0,x1,y1=ROI
    assert np.array_equal(truth[:,:y0],ebs[:,:y0])
    assert np.array_equal(truth[:,y1:],ebs[:,y1:])
    assert np.array_equal(truth[:,:,:x0],ebs[:,:,:x0])
    assert np.array_equal(truth[:,:,x1:],ebs[:,:,x1:])
    write_json(EVIDENCE/'image-comparison.json',dict(
        interpretation='Original Synfig video is withheld source motion, not human-animation ground truth. RGB values 0–255.',
        indices=tuple(MID),midpoint_scores=odd,
        all_frame_scores={k:score(v,truth,range(90)) for k,v in [('rife',rife),('ebsynth',ebs),('ebsynth_rife',combo)]},
        roi_adjacent_differences={k:average_neighbor(v) for k,v in [('truth',truth),('rife',rife),('ebsynth',ebs),('ebsynth_rife',combo)]},
        kept_anchor_frames=len(anchor),ebsynth_exterior_unchanged_preencode=True))
    chosen=(13,25,51,59,77)
    detail=(51,164,311,444)
    versions=('truth','rife','ebsynth','ebsynth-rife')
    sheet([f'Frame {n} / {n/30:.2f}s' for n in chosen],['Original 30','RIFE','EbSynth','EbSynth + RIFE'],
          [[image(path_for(LAB/name,n)).crop(detail) for n in chosen] for name in versions],
          OUT/'kiq-comparison.jpg',160,173)
    end=('03-running','05-stretching')
    sheet(['01 pose','25%','50%','75%','Target pose'],['01 to 03','01 to 05'],
          [[image(INPUTS/'01-running.png'),
            *(image(EVIDENCE/f'rife-art-{slug}-{n}.png') for n in (25,50,75)),image(INPUTS/f'{slug}.png')]
           for slug in end],OUT/'kiq-key-art-comparison.jpg',182,200)


if __name__=='__main__':
    main()
