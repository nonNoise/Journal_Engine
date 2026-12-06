import json
import subprocess
from app.config import ROOT

def render(markdown, publish=False, details=False):
    result = subprocess.run(['node', str(ROOT/'scripts/render.mjs')],
                            input=json.dumps(dict(markdown=markdown, publish=publish, details=details)),
                            text=True, encoding='utf-8', capture_output=True, cwd=ROOT, timeout=40)
    if result.returncode:
        raise RuntimeError('Markdown変換に失敗しました: ' + result.stderr[-1000:])
    return json.loads(result.stdout)
