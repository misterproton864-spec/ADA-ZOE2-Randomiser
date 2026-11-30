"""Package the checked Local.26 source using the pinned Local.25 tester ZIP."""
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_repository import audit

ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'ADA-Beta-Tester-Edition/'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def package(baseline_zip, output):
    result = audit()
    if not result['passed']:
        raise ValueError('Source audit failed: ' + repr(result['errors']))
    baseline_zip, output = Path(baseline_zip).resolve(), Path(output).resolve()
    if output.exists() or output == baseline_zip:
        raise FileExistsError('Choose a new output filename; existing packages are preserved')
    metadata = json.loads((ROOT / 'packaging/source-local26.json').read_text(encoding='utf-8'))
    if sha(baseline_zip.read_bytes()) != metadata['baseline_zip_sha256']:
        raise ValueError('Baseline ZIP SHA-256 does not match the pinned runtime input')
    rows = {}
    with zipfile.ZipFile(baseline_zip) as original:
        if original.testzip() is not None:
            raise ValueError('Baseline ZIP failed its CRC check')
        baseline_manifest = json.loads(original.read(PREFIX + 'package-manifest.json'))
        for info in original.infolist():
            if info.is_dir():
                continue
            if not info.filename.startswith(PREFIX):
                raise ValueError('Unexpected baseline archive root')
            name = info.filename[len(PREFIX):]
            if name.startswith('runtime/') or name == 'ADA Randomiser.exe':
                data = original.read(info)
                if sha(data) != baseline_manifest['files'][name]:
                    raise ValueError('Runtime hash mismatch: ' + name)
                rows[name] = data
    for name, expected in metadata['application_files'].items():
        data = (ROOT / name).read_bytes()
        if sha(data) != expected:
            raise ValueError('Source changed after audit: ' + name)
        rows[name] = data
    for target, source in {
        'README.md': 'docs/TESTER-GUIDE.md',
        'KNOWN-ISSUES.md': 'docs/KNOWN-ISSUES.md',
        'CHANGELOG.md': 'docs/CHANGELOG.md',
        'BUG-REPORT-TEMPLATE.md': 'docs/BUG-REPORT-TEMPLATE.md',
        'build-verification.json': 'docs/build-verification.json',
        'LICENSE': 'LICENSE',
        'THIRD-PARTY-NOTICES.txt': 'THIRD-PARTY-NOTICES.txt',
    }.items():
        rows[target] = (ROOT / source).read_bytes()
    rows['DISTRIBUTION-NOTE.txt'] = (ROOT / 'docs/DISTRIBUTION-NOTE.txt').read_bytes()
    hashes = {name: sha(data) for name, data in sorted(rows.items())}
    manifest = dict(format=1, edition='experimental-beta-test', version=metadata['version'],
                    distribution_revision=metadata['distribution_revision'],
                    baseline_zip_sha256=metadata['baseline_zip_sha256'],
                    runtime_source_zip=baseline_manifest.get('runtime_source_zip', metadata['baseline_zip']),
                    runtime_source_sha256=baseline_manifest.get('runtime_source_sha256', metadata['baseline_zip_sha256']),
                    game_assets_included=False, files=hashes)
    rows['package-manifest.json'] = (json.dumps(manifest, indent=2) + '\n').encode('utf-8')
    forbidden = {'.pac', '.wem', '.bnk', '.awb', '.mdz', '.scx', '.tex', '.wav', '.iso', '.dmp', '.zsv'}
    for name in rows:
        if Path(name).suffix.lower() in forbidden or Path(name).name.lower() in ('stage.dat', 'zoe2mars.exe'):
            raise ValueError('Refusing to distribute game/private asset: ' + name)
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as packaged:
        for name, data in sorted(rows.items()):
            packaged.writestr(PREFIX + name, data)
    with zipfile.ZipFile(output) as packaged:
        if packaged.testzip() is not None:
            raise ValueError('Output ZIP failed CRC')
        for name, expected in hashes.items():
            if sha(packaged.read(PREFIX + name)) != expected:
                raise ValueError('Output hash mismatch: ' + name)
    print(json.dumps(dict(passed=True, output=str(output), bytes=output.stat().st_size,
                         sha256=sha(output.read_bytes()), app_files=len(metadata['application_files']),
                         application_matches_snapshot=True, gameplay_verified=False), indent=2))

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-zip', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    package(args.baseline_zip, args.output)
