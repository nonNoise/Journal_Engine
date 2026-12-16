import re
from urllib.parse import urlparse
from fastapi import HTTPException
from app.services import storage as s


def image_name(data):
    import hashlib
    import io
    from PIL import Image, UnidentifiedImageError
    if not data or len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, 'ロゴ画像は10MB以下で指定してください')
    try:
        with Image.open(io.BytesIO(data)) as image:
            fmt = image.format
            if fmt not in ('PNG','JPEG','WEBP'):
                raise ValueError('Unsupported image')
            image.verify()
        with Image.open(io.BytesIO(data)) as image:
            image.load()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise HTTPException(400, '有効なPNG・JPEG・WebP画像を選択してください') from exc
    name = 'logo-' + hashlib.sha256(data).hexdigest() + '.' + {'PNG':'png','JPEG':'jpg','WEBP':'webp'}[fmt]
    return name


def validate_settings(values, ROOT, staged=()):
    if not isinstance(values['footer_license_enabled'],bool): raise HTTPException(422,'ライセンスリンク表示の指定が不正です')
    for key,limit in (('footer_banner',200),('footer_banner_url',2000),('footer_banner_alt',200),('footer_license_label',80)):
        if not isinstance(values[key],str) or len(values[key])>limit: raise HTTPException(422,'フッター設定が不正です')
    banner=values['footer_banner']
    if banner:
        if '/' in banner or '\\' in banner: raise HTTPException(422,'バナー画像は参照して取り込んでください')
        file=s.safe(ROOT/'app/static/branding',banner)
        if file.suffix.lower() not in ('.png','.jpg','.jpeg','.webp') or (banner not in staged and not file.is_file()): raise HTTPException(422,'バナー画像は参照して取り込んでください')
    link=values['footer_banner_url']
    parsed=urlparse(link)
    if link and (parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password or any(c.isspace() for c in link)):
        raise HTTPException(422,'バナーのリンク先はhttp/httpsのURLで指定してください')
    analytics=values['google_analytics_id']
    if not isinstance(analytics,str) or len(analytics)>20000: raise HTTPException(422,'Google Analyticsの設定が不正です')
    analytics=analytics.strip()
    if analytics:
        ids=set(re.findall(r'\b(?:GTM|G)-[A-Z0-9]{4,32}\b',analytics))
        if len(ids)!=1: raise HTTPException(422,'G-またはGTM-で始まるIDを1つ、またはそのIDを含む設置コードを貼り付けてください')
        analytics=ids.pop()
    values['google_analytics_id']=analytics
    if not isinstance(values['profile_enabled'],bool):
        raise HTTPException(422,'プロフィール表示の指定が不正です')
    for key, limit in (('profile_name',120),('profile_bio',2000)):
        if not isinstance(values[key],str) or len(values[key])>limit:
            raise HTTPException(422,f'プロフィールは名前120文字・自己紹介2000文字以内で入力してください')
    for key in ('profile_github','profile_x','profile_website','profile_rss'):
        value=values[key]
        if not isinstance(value,str) or len(value)>2000:
            raise HTTPException(422,'プロフィールのURLが不正です')
        parsed=urlparse(value)
        if value and (parsed.scheme not in ('https','http') or not parsed.hostname or parsed.username or parsed.password):
            raise HTTPException(422,'プロフィールのリンクはhttp/httpsの完全なURLで指定してください')
    avatar=values['profile_avatar']
    if not isinstance(avatar,str): raise HTTPException(422,'プロフィール画像が不正です')
    if avatar:
        if '/' in avatar or '\\' in avatar: raise HTTPException(422,'プロフィール画像はファイル名のみ指定してください')
        image=s.safe(ROOT/'app/static/branding',avatar)
        if image.suffix.lower() not in ('.png','.jpg','.jpeg','.webp') or (avatar not in staged and not image.is_file()):
            raise HTTPException(422,'プロフィール画像を参照して取り込んでください')
    if not isinstance(values['subtitle'],str) or len(values['subtitle']) > 120:
        raise HTTPException(422,'サブタイトルは120文字以内で入力してください')
    for key, label, limit in (('intro_eyebrow','記事一覧の英字見出し',120),('intro_title','記事一覧のメイン見出し',200),('intro_description','記事一覧の説明文',1000)):
        if not isinstance(values[key],str) or len(values[key]) > limit:
            raise HTTPException(422,f'{label}は{limit}文字以内で入力してください')
    if not isinstance(values['port'],int) or not 1024<=values['port']<=65535: raise HTTPException(422,'Invalid port')
    if not isinstance(values['autosave_seconds'],int) or not 1<=values['autosave_seconds']<=300: raise HTTPException(422,'Invalid autosave')
    if not isinstance(values['max_upload_mb'],int) or not 1<=values['max_upload_mb']<=500: raise HTTPException(422,'Invalid size')
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',values['accent']): raise HTTPException(422,'Invalid color')
    if values['logo']:
        if '/' in values['logo'] or '\\' in values['logo']: raise HTTPException(422,'ロゴはファイル名のみ指定してください')
        logo=s.safe(ROOT/'app/static/branding',values['logo'])
        if logo.suffix.lower() not in ('.png','.jpg','.jpeg','.webp') or (values['logo'] not in staged and not logo.is_file()): raise HTTPException(422,'app/static/brandingにロゴ画像を置いてください')
    for key in ('back_url','base_url'):
        if values[key] and urlparse(values[key]).scheme not in ('http','https'): raise HTTPException(422,'URLはhttp/httpsを指定してください')
    return values
