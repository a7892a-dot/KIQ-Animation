"""Copy registered art from approved originals; paint only replacement expressions and effects."""

import json
from pathlib import Path
import shutil

from PIL import Image, ImageDraw, ImageFilter


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = REPO / 'project/layers'
OUT = HERE / 'art'
PARTS = ('background', 'foreground', 'shadow', 'head', 'antenna', 'jacket', 'towel',
         'near_arm', 'far_arm', 'front_leg', 'rear_leg', 'trainer', 'trainer_far', 'blink')
BBOX = (507, 300, 770, 443)


def mouth(name, excited):
    scale = 2
    x0, y0, x1, y1 = BBOX
    art = Image.new('RGBA', ((x1-x0)*scale, (y1-y0)*scale))
    ink = ImageDraw.Draw(art)

    def p(x, y):
        return ((x-x0)*scale, (y-y0)*scale)

    def ellipse(box, color):
        ink.ellipse((*p(*box[:2]), *p(*box[2:])), fill=color)

    mask = [(509,353), (519,343), (531,341), (539,350), (566,351), (600,346),
            (634,336), (664,324), (694,312), (714,303), (725,300), (735,308),
            (738,322), (733,336), (728,341), (744,353), (754,369), (759,388),
            (759,408), (751,421), (739,430), (723,433), (709,429), (692,418),
            (678,405), (666,391), (657,383), (628,391), (600,394), (575,393),
            (551,385), (533,371), (525,361), (513,367), (508,363)]
    alpha=Image.new('L',art.size)
    ImageDraw.Draw(alpha).polygon([p(*v) for v in mask],fill=255)
    skin=Image.new('RGBA',art.size,'#01e8fd')
    skin.putalpha(alpha.filter(ImageFilter.GaussianBlur(1.5*scale)))
    art.alpha_composite(skin)
    if excited:
        ellipse((603,342,713,410), '#141320')
        ellipse((612,350,704,400), '#381e33')
        ink.rounded_rectangle((*p(622,351), *p(691,365)), radius=7*scale, fill='#fffaff')
        ellipse((639,377,699,399), '#fd6589')
    else:
        ellipse((623,340,700,411), '#141320')
        ellipse((631,348,692,403), '#382337')
        ellipse((639,379,684,401), '#f4648a')
        ellipse((646,351,680,362), '#fff5fc')
    art.save(OUT/f'{name}.png')


def effects():
    sweat = Image.new('RGBA', (35, 52))
    paint = ImageDraw.Draw(sweat)
    paint.polygon([(17,1),(8,16),(2,31),(4,42),(11,50),(23,51),(31,44),(34,32),(28,20)], fill='#192c56')
    paint.polygon([(17,7),(11,21),(7,33),(10,42),(16,46),(25,44),(29,35),(24,23)], fill='#66eaff')
    paint.ellipse((10,28,16,40), fill='#efffff')
    sweat.save(OUT/'sweat.png')
    line = Image.new('RGBA', (112, 10))
    paint = ImageDraw.Draw(line)
    paint.polygon([(0,5),(20,2),(110,3),(112,6),(28,8)], fill=(187,207,255,164))
    line.save(OUT/'belt-line.png')


def main():
    OUT.mkdir(exist_ok=True)
    for name in PARTS:
        shutil.copyfile(SOURCE/f'{name}.png', OUT/f'{name}.png')
    register = json.loads((SOURCE/'registration.json').read_text())
    register.update(mouth_worry=BBOX, mouth_pant=BBOX)
    (OUT/'registration.json').write_text(json.dumps(register, indent=2)+'\n')
    mouth('mouth_worry', False)
    mouth('mouth_pant', True)
    effects()


if __name__ == '__main__':
    main()
