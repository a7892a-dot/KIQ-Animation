"""Register the approved reference image and draw OpenPose-format running guides."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

BASE=Path(__file__).resolve().parents[1]
REPO=BASE.parents[1]
INPUTS=BASE/'inputs'
W,H=320,384

# COCO 18-joint skeleton and the usual OpenPose body palette.
LIMBS=((1,2),(1,5),(2,3),(3,4),(5,6),(6,7),(1,8),(8,9),(9,10),(1,11),(11,12),(12,13),
       (1,0),(0,14),(14,16),(0,15),(15,17),(2,16),(5,17))
COLORS=((255,0,0),(255,85,0),(255,170,0),(255,255,0),(170,255,0),(85,255,0),
        (0,255,0),(0,255,85),(0,255,170),(0,255,255),(0,170,255),(0,85,255),
        (0,0,255),(85,0,255),(170,0,255),(255,0,255),(255,0,170),(255,0,85))
# Registered by hand to the approved cartoon proportions. These are control
# targets, not observations from an OpenPose detector.
COMMON={0:(168,168),1:(157,214),2:(123,221),5:(187,222),
        8:(136,273),11:(173,273),14:(152,151),15:(186,153),16:(118,149),17:(209,151)}
GUIDES={
 'left-plant':{3:(92,251),4:(91,223),6:(211,203),7:(225,175),
               9:(173,310),10:(189,347),12:(142,301),13:(113,312)},
 'right-plant':{3:(102,207),4:(124,176),6:(212,244),7:(218,215),
                9:(126,297),10:(103,314),12:(182,309),13:(196,347)},
 'airborne':{3:(106,247),4:(111,220),6:(215,203),7:(225,181),
             9:(163,288),10:(191,310),12:(150,306),13:(115,310)},
}


def guide(positions):
    canvas=Image.new('RGB',(W,H))
    draw=ImageDraw.Draw(canvas)
    for j,(p,q) in enumerate(LIMBS[:17]):
        col=tuple(round(c*.64) for c in COLORS[j])
        draw.line((positions[p],positions[q]),fill=col,width=6)
    for j,col in enumerate(COLORS):
        x,y=positions[j]
        draw.ellipse((x-3,y-3,x+3,y+3),fill=col)
    return canvas


def main():
    INPUTS.mkdir(exist_ok=True)
    master=Image.open(REPO/'originals/01_KIQ_master_treadmill.png').convert('RGB')
    # Crop the original still, avoiding the background mirror mascot.
    reference=ImageOps.fit(master.crop((399,0,1179,970)),(W,H),
                          method=Image.Resampling.LANCZOS,centering=(.5,.47))
    reference.save(INPUTS/'reference-01.png')
    vision=ImageOps.contain(reference,(320,320),Image.Resampling.LANCZOS)
    square=Image.new('RGB',(320,320),(82,115,155))
    square.paste(vision,((320-vision.width)//2,(320-vision.height)//2))
    square.save(INPUTS/'reference-ip-square.png')
    plates=Image.open(REPO/'originals/06_empty_treadmill_background.png').convert('RGB')
    plates.resize((W,H),Image.Resampling.LANCZOS).save(INPUTS/'approved-background-06-preview.png')
    all_positions={name:{**COMMON,**posed} for name,posed in GUIDES.items()}
    for name,positions in all_positions.items():
        guide(positions).save(INPUTS/f'pose-{name}.png')
    (INPUTS/'pose-points.json').write_text(json.dumps(all_positions,indent=2)+'\n')


if __name__=='__main__':
    main()
