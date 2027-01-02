"""Replace default native-template splash images with existing QuantAI branding."""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT=Path(__file__).resolve().parent
platform=sys.argv[1]
paths=(list((ROOT/'android/app/src/main/res').glob('drawable*/splash.png')) if platform=='android'
       else list((ROOT/'ios/App/App/Assets.xcassets/Splash.imageset').glob('splash*.png')) if platform=='ios' else [])
if not paths:
    raise ValueError('No fresh native template splash assets found')
logo=Image.open(ROOT/'web/icons/quantai-512.png').convert('RGBA')
for path in paths:
    with Image.open(path) as original:
        width,height=original.size
    side=max(1,round(min(width,height)*0.22))
    canvas=Image.new('RGB',(width,height),'#05090c')
    mark=logo.resize((side,side),Image.Resampling.LANCZOS)
    canvas.paste(mark,((width-side)//2,(height-side)//2),mark)
    canvas.save(path,format='PNG',optimize=True)
print(f'{len(paths)} branded {platform} preview splash images generated.')
