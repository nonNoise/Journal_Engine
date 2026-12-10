"""Download an isolated Node.js LTS runtime using only Python's standard library."""
import hashlib
import os
from pathlib import Path
import platform
import re
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile


def target(system=None, machine=None):
    system = system or platform.system()
    machine = (machine or platform.machine()).lower()
    os_name = {'Windows': 'win', 'Darwin': 'darwin', 'Linux': 'linux'}.get(system)
    arch = {'amd64': 'x64', 'x86_64': 'x64', 'arm64': 'arm64', 'aarch64': 'arm64'}.get(machine)
    if not os_name or not arch:
        raise RuntimeError(f'Unsupported platform: {system} {machine}. Use 64-bit Windows, macOS or Linux.')
    return os_name, arch


def activate(root):
    directory = Path(root) / '.runtime/node'
    binary = directory / ('node.exe' if os.name == 'nt' else 'bin/node')
    if binary.is_file():
        os.environ['PATH'] = str(binary.parent) + os.pathsep + os.environ.get('PATH', '')
    return binary


def download(url, destination):
    print('Downloading ' + url, flush=True)
    with urllib.request.urlopen(url, timeout=120) as response, destination.open('wb') as output:
        shutil.copyfileobj(response, output)


def unpack(archive, destination):
    if archive.suffix == '.zip':
        with zipfile.ZipFile(archive) as bundle:
            for item in bundle.infolist():
                path = Path(item.filename)
                if '\\' in item.filename or not (destination / path).resolve().is_relative_to(destination.resolve()):
                    raise RuntimeError('Unsafe archive path')
                if (item.external_attr >> 16) & 0o170000 == 0o120000:
                    raise RuntimeError('Unexpected ZIP symlink')
            bundle.extractall(destination)
    else:
        with tarfile.open(archive) as bundle:
            bundle.extractall(destination, filter='data')


def install(root):
    os_name, arch = target()
    runtime = Path(root) / '.runtime'
    runtime.mkdir(exist_ok=True)
    destination = runtime / 'node'
    if destination.exists():
        raise RuntimeError('Local Node installation is incomplete. Rename .runtime/node and retry setup.')
    # Resolve the current Node 22 LTS archive name once, then use its immutable URL.
    with tempfile.TemporaryDirectory(prefix='node-setup-', dir=runtime) as temporary:
        stage = Path(temporary)
        manifest = stage / 'SHASUMS256.txt'
        download('https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt', manifest)
        extension = 'zip' if os_name == 'win' else 'tar.gz'
        pattern = rf'node-v22\.\d+\.\d+-{os_name}-{arch}\.{re.escape(extension)}'
        entries = [line.split() for line in manifest.read_text('utf-8').splitlines()]
        match = next((entry for entry in entries if len(entry) == 2 and re.fullmatch(pattern, entry[1])), None)
        if not match or not re.fullmatch('[a-fA-F0-9]{64}', match[0]):
            raise RuntimeError('No verified Node.js archive is available for this platform.')
        digest, name = match
        version = name.split('-')[1]
        archive = stage / name
        download(f'https://nodejs.org/dist/{version}/{name}', archive)
        with archive.open('rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual.lower() != digest.lower():
            raise RuntimeError('Node.js checksum mismatch; installation cancelled.')
        unpack(archive, stage)
        extracted = stage / name.removesuffix('.' + extension)
        binary = extracted / ('node.exe' if os_name == 'win' else 'bin/node')
        npm = extracted / ('node_modules/npm/bin/npm-cli.js' if os_name == 'win' else 'lib/node_modules/npm/bin/npm-cli.js')
        if not binary.is_file() or not npm.is_file():
            raise RuntimeError('Node.js archive is incomplete.')
        extracted.rename(destination)
    activate(root)
