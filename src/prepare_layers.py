"""Extract registered raster layers from approved art 01 and background 06."""
import json
import re
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT=Path(__file__).resolve().parents[1]
LAYERS=ROOT/'project/layers'
MASTER=ROOT/'originals/01_KIQ_master_treadmill.png'
BACK=ROOT/'originals/06_empty_treadmill_background.png'
# Mask coordinates are in the 1152 x 768 artist's registration image.
MASKS={
'head':('M 436 169 C 458 128 503 100 557 95 C 572 93 590 94 606 97 '
        'C 666 97 700 127 716 153 C 741 175 755 217 752 251 '
        'C 752 288 747 305 766 326 C 789 355 802 390 780 433 '
        'C 768 455 748 469 728 467 L 722 427 C 702 429 677 437 655 453 '
        'L 628 457 C 604 438 565 420 520 409 L 486 391 '
        'C 472 375 465 355 463 331 C 445 320 427 286 425 254 '
        'C 421 232 427 213 426 196 Q 428 183 436 169'),
'antenna':('M 584 109 C 592 104 596 90 600 79 C 594 73 585 57 585 44 '
           'C 583 21 602 2 625 1 C 647 -1 670 12 675 34 C 681 54 670 76 653 83 '
           'Q 646 86 636 85 L 623 120 Q 606 126 584 109'),
'jacket':('M 439 365 C 454 382 474 401 510 400 C 557 407 601 435 626 448 '
          'C 657 424 686 418 711 417 Q 727 422 730 447 C 738 471 730 501 715 511 '
          'C 677 529 633 530 598 524 C 553 519 513 523 480 508 '
          'C 461 505 450 486 455 461 L 432 427 Z'),
'towel':('M 456 336 C 465 334 471 340 480 351 C 490 369 495 378 505 387 '
         'C 520 409 520 433 521 454 C 520 469 512 478 496 480 '
         'C 479 480 466 469 449 470 C 435 478 422 470 421 460 '
         'C 419 447 425 432 430 417 C 440 391 443 371 447 351 Z'),
'near_arm':('M 781 419 C 790 403 793 389 791 373 L 778 364 '
            'C 768 353 765 338 773 331 C 763 318 772 306 787 305 '
            'C 799 283 819 277 838 286 C 869 295 873 320 858 343 '
            'C 855 353 850 362 842 370 C 838 396 826 420 803 433 Q 784 443 772 441 Z'),
'far_arm':('M 454 352 C 439 334 409 332 388 343 C 367 351 356 365 346 378 '
           'C 346 388 340 399 337 405 C 325 418 321 441 333 454 '
           'C 342 470 363 479 380 476 C 400 470 410 454 410 439 '
           'Q 408 425 414 412 C 420 402 433 402 441 408 Q 452 392 454 352'),
'front_leg':('M 465 486 C 489 479 513 481 535 494 Q 557 501 579 515 '
             'C 598 529 603 542 615 556 L 637 589 L 605 627 L 569 618 '
             'C 564 607 558 599 551 598 Q 525 613 503 601 C 477 588 461 558 459 535 '
             'Q 454 505 465 486'),
'rear_leg':('M 606 493 Q 651 503 704 496 L 686 528 Q 661 551 627 562 '
            'C 579 568 536 564 495 582 Q 478 595 462 586 C 449 581 450 559 461 547 '
            'Q 511 511 558 504 Z'),
'trainer':('M 611 579 C 623 576 633 580 641 589 C 659 573 678 566 698 569 '
           'C 720 573 737 593 732 614 C 732 637 708 662 693 674 '
           'C 676 688 645 699 621 705 C 602 711 589 702 581 684 '
           'C 573 667 570 651 574 635 C 574 617 582 607 592 598 '
           'Q 599 586 611 579')
}
# Registered per-layer crop includes pixels used by the rig. Original files are read-only.
registry={}


def photo_mask(path,width,height,factor=1):
    # The masks are continuous artist curves. Rasterizing them is separate from drawing the character.
    commands=re.findall(r'[MLCQZ]|-?\d+(?:\.\d+)?',path)
    points=[]
    i=0
    counts={'M':2,'L':2,'C':6,'Q':4,'Z':0}
    while i<len(commands):
        verb=commands[i]
        n=counts[verb]
        values=[float(v) for v in commands[i+1:i+n+1]]
        i+=n+1
        if verb in ('M','L'):
            points.append(tuple(values))
        elif verb in ('Q','C'):
            p=points[-1]
            for j in range(1,19):
                t=j/18
                u=1-t
                if verb=='Q':
                    points.append(tuple(u*u*p[k]+2*u*t*values[k]+t*t*values[k+2] for k in range(2)))
                else:
                    points.append(tuple(u**3*p[k]+3*u*u*t*values[k]+3*u*t*t*values[k+2]+t**3*values[k+4] for k in range(2)))
    mask=Image.new('L',(width*2,height*2))
    ImageDraw.Draw(mask).polygon([(round(x*factor*2),round(y*factor*2)) for x,y in points],fill=255)
    return mask.resize((width,height),Image.Resampling.LANCZOS)


def save_crop(name,photo,mask,factor):
    rect=mask.getbbox()
    assert rect
    art=photo.crop(rect).convert('RGBA')
    art.putalpha(mask.crop(rect))
    art.save(LAYERS/f'{name}.png',compress_level=6)
    registry[name]=[round(k/factor,6) for k in rect]


def make():
    LAYERS.mkdir(parents=True,exist_ok=True)
    source=Image.open(MASTER)
    factor=source.width/1152
    for name,path in MASKS.items():
        save_crop(name,source,photo_mask(path,*source.size,factor),factor)
    # A separately placed distant sneaker reuses the same detailed master raster.
    trainer=Image.open(LAYERS/'trainer.png')
    rear=ImageEnhance.Brightness(trainer.convert('RGB')).enhance(.86)
    rear.putalpha(trainer.getchannel('A'))
    rear.save(LAYERS/'trainer_far.png')
    registry['trainer_far']=registry['trainer']
    background=Image.open(BACK)
    bg=background.resize((1080,1920),Image.Resampling.LANCZOS)
    bg.save(LAYERS/'background.png',compression_level=5)

    # Re-composite the original treadmill rail in front of the character on the right.
    rail=('M 301 496 L 360 489 L 385 476 L 408 437 Q 413 428 423 427 '
          'L 470 425 Q 487 428 487 440 L 459 498 Q 452 510 436 519 '
          'L 458 574 L 500 639 L 466 643 L 432 603 L 409 554 L 396 526 '
          'L 342 527 Q 326 526 325 516 L 305 518 Q 295 517 295 508 Z')
    save_crop('foreground',bg,photo_mask(rail,*bg.size,2),2)

    # Lid colours come from the face raster; the mask only paints a brief closed pose.
    blink=Image.new('RGBA',source.size)
    eye_regions=[
      ((446,200,649,374),(512,270),(477,270,613,315)),
      ((618,219,749,334),(696,280),(641,260,722,298)),
    ]
    for box,seed,arc in eye_regions:
        bounds=tuple(round(i*factor) for i in box)
        tile=np.asarray(source.crop(bounds).convert('RGB')).astype(np.int16)
        near_white=(tile.min(axis=2)>155)&((tile.max(axis=2)-tile.min(axis=2))<55)
        connected=Image.fromarray(near_white.astype(np.uint8)*255).copy()
        point=tuple(round(k*factor)-o for k,o in zip(seed,bounds))
        assert connected.getpixel(point)==255
        ImageDraw.floodfill(connected,point,128)
        filled=connected.point(lambda v:255 if v==128 else 0)
        # The original pupils and highlights are enclosed by the same eye white.
        ImageDraw.floodfill(filled,(0,0),128)
        filled=filled.point(lambda v:0 if v==128 else 255).filter(ImageFilter.MaxFilter(5))
        mask=Image.new('L',source.size)
        mask.paste(filled,bounds[:2])
        sample=source.getpixel((round(550*factor),round(204*factor)))
        color=Image.new('RGBA',source.size,(*sample,255))
        ImageDraw.Draw(color).arc(tuple(round(z*factor) for z in arc),4,176,fill='#152338',width=round(6*factor))
        color.putalpha(mask)
        blink.alpha_composite(color)
    save_crop('blink',blink,blink.getchannel('A'),factor)

    # Transparent soft shadow is separate from the painted background and running pose.
    shade=Image.new('RGBA',(244,60))
    ImageDraw.Draw(shade).ellipse((22,14,222,46),fill=(13,21,37,128))
    shade=shade.filter(ImageFilter.GaussianBlur(9))
    shade.save(LAYERS/'shadow.png')
    streak=Image.new('RGBA',(48,6))
    ImageDraw.Draw(streak).rounded_rectangle((3,1,44,4),2,fill=(150,170,208,110))
    streak=streak.filter(ImageFilter.GaussianBlur(1.05))
    streak.save(LAYERS/'belt-streak.png')
    (LAYERS/'registration.json').write_text(json.dumps(registry,indent=2)+'\n')


if __name__=='__main__':
    make()
