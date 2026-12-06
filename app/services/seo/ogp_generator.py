import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
from app.config import ROOT

def generate(stage,meta,seo,config):
    if seo['ogp_image']:
        with Image.open(stage/seo['ogp_image']) as source:
            ImageOps.fit(source.convert('RGB'),(1200,630)).save(stage/'ogp.png')
        return
    image=Image.new('RGB',(1200,630),'#0b2238'); draw=ImageDraw.Draw(image)
    font_paths=[Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts/meiryo.ttc',Path('/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc')]
    path=next((p for p in font_paths if p.exists()),None)
    def font(size): return ImageFont.truetype(str(path),size) if path else ImageFont.load_default(size=size)
    if seo['cover_image']:
        with Image.open(stage/seo['cover_image']) as source:
            image.paste(ImageOps.fit(source.convert('RGB'),(360,630)),(840,0))
    width=750 if seo['cover_image'] else 1070
    title=seo['title']; lines=[];line=''
    for char in title:
        if draw.textlength(line+char,font=font(44))>width: lines.append(line);line=''
        line+=char
    if line: lines.append(line)
    if len(lines)>6: lines=lines[:6];lines[-1]=lines[-1][:-1]+'…'
    draw.rectangle((54,120,120,128),fill='#62d5cf')
    draw.text((54,48),seo['company'][:40],font=font(25),fill='white')
    draw.multiline_text((54,166),'\n'.join(lines),font=font(44),fill='white',spacing=12)
    draw.text((54,550),(meta['category']+'  '+seo['published_at'][:10])[:50],font=font(22),fill='#a1c4d9')
    logo=config.get('logo')
    if logo and not seo['cover_image']:
        with Image.open(ROOT/'app/static/branding'/logo) as source:
            source=source.convert('RGBA');source.thumbnail((140,70));image.paste(source,(1000,40),source)
    image.save(stage/'ogp.png')
    icon=image.copy(); ImageOps.fit(icon,(64,64)).save(stage/'favicon.png')
    # A custom OGP uses a separate favicon fallback at the call site.
