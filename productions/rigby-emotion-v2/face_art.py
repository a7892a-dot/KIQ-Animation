"""Separate KIQ's facial controls from the approved painted head and preserve its silhouette."""

import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter
import numpy as np


HERE = Path(__file__).resolve().parent
OLD = HERE.parent / 'rigby-gym-run' / 'art'
ART = HERE / 'character'
INK = '#080e19'
S = 3


def canvas(width, height):
    return Image.new('RGBA', (width*S, height*S))


def box(values):
    return tuple(round(v*S) for v in values)


def polygon(draw, points, color):
    draw.polygon([box(p) for p in points], fill=color)


def cubic(points, count=22):
    return [tuple(sum(w*p[k] for w,p in zip(((1-t)**3,3*(1-t)**2*t,3*(1-t)*t*t,t**3),points))
                  for k in range(2)) for t in (i/count for i in range(count+1))]


def clean_head():
    ref = Image.open(OLD/'head.png').convert('RGBA')
    x0,y0,x1,y1 = json.loads((OLD/'registration.json').read_text())['head']
    sx,sy = ref.width/(x1-x0),ref.height/(y1-y0)
    def xy(p):
        return (round((p[0]-x0)*sx),round((p[1]-y0)*sy))

    mask=Image.new('L',ref.size)
    draw=ImageDraw.Draw(mask)
    def mark(points):
        draw.polygon([xy(p) for p in points],fill=255)

    # The masks trace the features only. Reflections, headband, antenna, cyan contour and yellow spots come from the original.
    for bounds in [(496,205,650,356),(636,222,736,331)]:
        draw.ellipse((*xy(bounds[:2]),*xy(bounds[2:])),fill=255)
    mark([(533,194),(548,187),(562,183),(577,180),(590,179),(607,188),(619,197),
          (613,209),(600,206),(580,194),(564,192),(545,200),(533,202)])
    mark([(641,211),(654,198),(674,186),(691,184),(706,187),(705,201),
          (690,200),(677,205),(661,219),(647,225),(642,221)])
    mark([(508,353),(519,343),(531,341),(539,350),(574,354),(609,345),
          (637,335),(667,324),(697,311),(715,303),(726,299),(737,308),
          (739,322),(734,335),(729,342),(745,353),(755,367),(761,389),
          (761,407),(752,423),(739,433),(723,434),(708,431),(691,419),
          (677,409),(663,389),(629,398),(597,399),(571,395),(548,384),
          (530,371),(524,363),(512,367),(507,362)])
    fill=Image.new('RGBA',ref.size)
    color=ImageDraw.Draw(fill)
    # Slight shading across the face matches the original cyan without painting over the outer edges.
    for x in range(ref.width):
        past=max(0,1-abs(x-ref.width*.57)/(ref.width*.45))
        color.line((x,0,x,ref.height),fill=(0,round(225+8*past),round(247+6*past),255))
    alpha=np.asarray(ref)
    yellow=(alpha[:,:,0]>150)&(alpha[:,:,1]>151)&(alpha[:,:,2]<100)
    keep=Image.fromarray(np.where(yellow,0,255).astype('uint8'))
    fill.putalpha(ImageChops.multiply(mask.filter(ImageFilter.GaussianBlur(1.05)),keep))
    result=Image.alpha_composite(ref,fill)
    result.putalpha(ref.getchannel('A'))
    result.save(ART/'head_clean.png')


def eye(name, width, height):
    img=canvas(width,height)
    d=ImageDraw.Draw(img)
    d.ellipse(box((2,2,width-2,height-2)),fill=INK)
    d.ellipse(box((9,9,width-9,height-9)),fill='#f7f9ff')
    d.ellipse(box((10,9,width-9,height-13)),fill='#fdfdff')
    img.save(ART/f'{name}.png')


def pupil(name, diameter):
    img=canvas(diameter,diameter)
    d=ImageDraw.Draw(img)
    d.ellipse(box((1,1,diameter-1,diameter-1)),fill='#03050a')
    r=diameter*.085
    k=diameter*.29
    d.ellipse(box((k-r,k-r,k+r,k+r)),fill='white')
    img.save(ART/f'{name}.png')


def brow(name, width):
    img=canvas(width,26)
    d=ImageDraw.Draw(img)
    pts=cubic([(6,20),(width*.34,-1),(width*.69,-1),(width-6,20)])
    d.line([box(p) for p in pts],fill=INK,width=8*S,joint='curve')
    for x,y in (pts[0],pts[-1]):
        d.ellipse(box((x-3.7,y-3.7,x+3.7,y+3.7)),fill=INK)
    img.save(ART/f'{name}.png')


def lid(name,width):
    img=canvas(width,22)
    d=ImageDraw.Draw(img)
    pts=cubic([(5,10),(width*.30,22),(width*.73,22),(width-5,8)])
    d.line([box(p) for p in pts],fill=INK,width=6*S,joint='curve')
    for x,y in (pts[0],pts[-1]):
        d.ellipse(box((x-2.7,y-2.7,x+2.7,y+2.7)),fill=INK)
    img.save(ART/f'{name}.png')


def mouth():
    img=canvas(178,85)
    d=ImageDraw.Draw(img)
    top=cubic([(6,32),(28,24),(143,23),(170,16)])
    bottom=cubic([(170,16),(171,65),(53,97),(6,32)])
    polygon(d,top+bottom,INK)
    top=cubic([(16,34),(51,29),(140,28),(162,24)])
    bottom=cubic([(162,24),(155,63),(64,85),(16,34)])
    polygon(d,top+bottom,'#291526')
    teeth=cubic([(16,34),(51,29),(140,28),(162,24)])
    teeth+=cubic([(162,24),(147,49),(66,63),(16,34)])
    polygon(d,teeth,'#fffdfc')
    for pts in [((48,32),(51,46)),((78,30),(81,49)),((109,29),(112,46)),((137,27),(141,39))]:
        d.line([box(p) for p in pts],fill=INK,width=3*S)
    tongue=cubic([(73,61),(83,48),(126,46),(139,52)])
    tongue+=cubic([(139,52),(125,64),(95,73),(73,61)])
    polygon(d,tongue,'#f67696')
    d.line([box(p) for p in cubic([(105,65),(104,61),(107,57),(111,54)])], fill='#c53967',width=2*S)
    img.save(ART/'mouth.png')


def blush():
    img=canvas(37,18)
    d=ImageDraw.Draw(img)
    d.ellipse(box((2,3,35,16)),fill=(255,133,180,176))
    for x in (9,17,25):
        d.line([box((x,12)),box((x+3,7))],fill=(255,223,216,218),width=2*S)
    img.filter(ImageFilter.GaussianBlur(.7)).save(ART/'blush.png')


def main():
    ART.mkdir(exist_ok=True)
    clean_head()
    eye('eye_big',149,143)
    eye('eye_small',88,91)
    pupil('pupil_big',38)
    pupil('pupil_small',25)
    brow('brow_big',76)
    brow('brow_small',55)
    lid('lid_big',115)
    lid('lid_small',69)
    mouth()
    blush()


if __name__ == '__main__':
    main()
