"""Build a visual comparison from the original, low-resolution, and new stills."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PRIOR = HERE.parent / 'kiq-generative-ai-cpu'
PANELS = (
    ('Approved reference', REPO / 'originals/01_KIQ_master_treadmill.png', (399, 0, 1179, 970)),
    ('Previous 320×384 · 10 steps', PRIOR / 'generated/a/02-left-plant.png', None),
    ('New 512×512 · 30 steps', HERE / 'kiq-left-landing-512.png', None),
)


def main():
    tile = 512
    gutter = 18
    label_height = 46
    board = Image.new('RGB', (tile * len(PANELS) + gutter * (len(PANELS) + 1),
                              gutter * 2 + label_height + tile), '#1d2230')
    labels = ImageDraw.Draw(board)
    font = ImageFont.load_default(size=22)
    for index, (label, path, crop) in enumerate(PANELS):
        left = gutter + index * (tile + gutter)
        labels.text((left, gutter), label, font=font, fill='white')
        with Image.open(path) as original:
            source = original.crop(crop) if crop is not None else original
            picture = ImageOps.contain(source.convert('RGB'), (tile, tile), Image.Resampling.LANCZOS)
            board.paste(picture, (left + (tile - picture.width) // 2,
                                  gutter + label_height + (tile - picture.height) // 2))
    board.save(HERE / 'comparison.jpg', quality=95, subsampling=0)


if __name__ == '__main__':
    main()
