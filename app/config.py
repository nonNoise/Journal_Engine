import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(ROOT / '.runtime' / 'browsers'))
DATA = Path(os.environ.get('AN_JOURNAL_DATA', ROOT / 'workspace')).resolve()
EXPORT = Path(os.environ.get('AN_JOURNAL_EXPORT', ROOT / 'export')).resolve()
DEFAULTS = dict(footer_banner='', footer_banner_url='', footer_banner_alt='', footer_license_enabled=True, footer_license_label='ライセンス',port=8765, company='ArtifactNoise', author='ArtifactNoise', accent='#2585dc',
                google_analytics_id='', logo='', subtitle='ENGINEERING JOURNAL', base_url='', back_url='', autosave_seconds=5, max_upload_mb=50,
                ai_shortcut='Ctrl-Shift-v', preview_shortcut='Ctrl-Shift-p',
                intro_eyebrow='YOUR ENGINEERING NOTEBOOK',
                intro_title='技術の過程を、記録する。',
                intro_description='実験、発見、考察。次の開発につながる技術日誌。',
                profile_enabled=True, profile_name='', profile_bio='', profile_avatar='',
                profile_github='', profile_x='', profile_website='', profile_rss='')

def settings():
    import json
    conf = ROOT / 'config.toml'
    values = DEFAULTS | (tomllib.loads(conf.read_text('utf-8')) if conf.exists() else {})
    custom = DATA / 'settings.json'
    if custom.exists():
        values.update(json.loads(custom.read_text('utf-8')))
    return values
