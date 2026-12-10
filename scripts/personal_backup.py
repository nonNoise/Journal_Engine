"""CLI for restoring a fork using a separate private GitHub backup."""
import argparse
import getpass
import os
from pathlib import Path
import sys
import zipfile
import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fastapi import HTTPException
from app.services.personal_backup import make_snapshot, restore_snapshot, repo_config, send_snapshot, receive_snapshot, MAX_ZIP
from app.services.upload_transports import PublishError
from app.services.publisher import get_config


def main(argv=None):
    parser = argparse.ArgumentParser(description='Private GitHub personal backup / restore')
    parser.add_argument('command', choices=('backup','restore'))
    parser.add_argument('--repo', help='OWNER/PRIVATE_REPOSITORY; defaults to configured article repository')
    parser.add_argument('--file',type=Path,help='Downloaded snapshot ZIP (restore only; no GitHub token needed)')
    parser.add_argument('--branch', help='Defaults to configured branch, otherwise main')
    args = parser.parse_args(argv)
    try:
        if (ROOT / '.runtime/server.json').exists():
            raise PublishError('Stop Journal first: python journal.py stop')
        if args.file:
            if args.command!='restore' or args.repo or args.branch:
                raise PublishError('--file is for restore only and cannot be combined with --repo/--branch.')
            if args.file.stat().st_size > MAX_ZIP:
                raise PublishError('Snapshot exceeds 95 MB.')
            count=restore_snapshot(args.file.read_bytes())
            print(f'Restored {count} files. Start with: python journal.py')
            return 0
        saved = get_config()['github_source']
        repository = args.repo or (saved['owner'] + '/' + saved['repo'] if saved['owner'] and saved['repo'] else '')
        branch = args.branch or (saved['branch'] if not args.repo else 'main')
        config = repo_config(repository, branch)
        if args.command == 'backup':
            payload, count = make_snapshot()
            print(f'Backup: {count} files, {len(payload)/1024/1024:.2f} MB -> {repository} ({branch})', flush=True)
        token = os.environ.get('JOURNAL_GITHUB_TOKEN') or getpass.getpass('GitHub token (not saved): ')
        if not token:
            raise PublishError('GitHub token is required.')
        if args.command == 'backup':
            result = send_snapshot(config, token, payload, lambda n,p: print('Snapshot transferred', flush=True))
            print(result['message'])
        else:
            payload = receive_snapshot(config, token)
            count = restore_snapshot(payload)
            print(f'Restored {count} files. Start with: python journal.py')
            print('Re-enter authentication credentials and select the local SSH key if needed. Regenerate HTML/PDF.')
        return 0
    except (PublishError, HTTPException, OSError, ValueError, zipfile.BadZipFile, httpx.HTTPError) as exc:
        print('Backup/restore failed: ' + str(getattr(exc, 'detail', exc)), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
