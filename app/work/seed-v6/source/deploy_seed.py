"""Apply a verified compact seed directly to the existing Steam files."""
import argparse
from contextlib import ExitStack
import hashlib
import mmap
import os
from pathlib import Path
from time import perf_counter

from build_info import BUILD_ID
from install_state import read, save
from stage_instructions import INDEX, PAYLOAD, StageInstructions
from vanilla_restore import safe_relative


def inside(root, relative):
    result = (root / relative).resolve()
    if not result.is_relative_to(root):
        raise ValueError('File escapes its expected directory: ' + relative)
    return result


def digest_stream(stream):
    stream.seek(0)
    return hashlib.file_digest(stream, 'sha256').hexdigest()


def checked_metadata(package, game):
    result = read(package / 'build-result.json')
    if result.get('build_id') != BUILD_ID:
        raise ValueError('Rebuild this seed with the current ADA release before applying')
    if not result.get('installable') or not result.get('payloads_complete'):
        raise ValueError('Build is blocked: ' + '; '.join(result.get('blocked_reasons', [])))
    seal = read(package / 'build-provenance.json')
    if not seal.get('source_snapshot_stable') or (seal['seed'], seal['build_id']) != (result['seed'], result['build_id']):
        raise ValueError('Build provenance does not match the selected seed')
    checked = {'manifest.json', 'installation-plan.json', 'original-inputs.json',
               'build-result.json', 'compact-payloads.json', INDEX}
    hashes = seal['package_hashes']
    for relative in checked:
        if hashlib.sha256(inside(package, relative).read_bytes()).hexdigest() != hashes[relative]:
            raise ValueError('Build metadata changed: ' + relative)
    inputs = read(package / 'original-inputs.json')
    if inputs.get('source_access') != 'steam-read-only' or Path(inputs['game_root']).resolve() != game:
        raise ValueError('Build a new seed from the selected Steam installation')
    manifest = read(package / 'manifest.json')
    if manifest.get('deploy_mode') != 'in-place' or manifest.get('seed') != result['seed']:
        raise ValueError('Build manifest does not support in-place Apply')
    return result, read(package / 'installation-plan.json'), hashes


def write_atlas(stream, header, old_offset):
    old_size = stream.seek(0, os.SEEK_END)
    body_size = old_size - old_offset
    new_size = len(header) + body_size
    if new_size > old_size:
        stream.truncate(new_size)
    with mmap.mmap(stream.fileno(), max(old_size, new_size), access=mmap.ACCESS_WRITE) as data:
        if len(header) != old_offset and body_size:
            data.move(len(header), old_offset, body_size)
        data[:len(header)] = header
        data.flush()
    if new_size < old_size:
        stream.truncate(new_size)


def deploy(package, game, require_closed):
    started = perf_counter()
    package, game = Path(package).resolve(), Path(game).resolve()
    require_closed()
    result, plan, hashes = checked_metadata(package, game)
    info = read(package / 'compact-payloads.json')
    recipes = {row['file']: row for row in info['files']}
    if info['format'] != 1 or len(recipes) != len(info['files']):
        raise ValueError('Invalid atlas instruction list')
    stage_name = 'ZOE2/STAGE.DAT'
    atlas_names = {'atlas_pc_Zlib.pac', 'atlas_pc_jp_Zlib_ps2.pac'}
    rows = plan['files']
    targets = {}
    payloads = {}
    receipt_rows = []
    journal = package / 'installation-journal.json'

    with ExitStack() as stack:
        print('Checking seed and existing Steam files.', flush=True)
        for row in rows:
            relative = safe_relative(row['relative_path'])
            if relative.casefold() in targets or not row['expected_before_sha256']:
                raise ValueError('Apply requires one existing Steam file per instruction: ' + relative)
            target = inside(game, relative)
            stream = stack.enter_context(target.open('r+b'))
            targets[relative.casefold()] = stream
            before = row['expected_before_sha256']
            if digest_stream(stream) != before:
                raise ValueError('Steam input changed: ' + relative + '. Verify game files in Steam, then build again.')
            patched = row['patched_sha256']
            name = row['package_path']
            if relative == stage_name:
                if name != 'STAGE.DAT' or patched != result['archive_sha256'] or PAYLOAD not in hashes:
                    raise ValueError('Compact stage instructions do not match this seed')
                instructions = StageInstructions(package, target)
                with instructions.open('rb') as source:
                    payload = source.read()
            elif name in recipes:
                recipe = recipes[name]
                if name not in atlas_names or relative != 'atlas/' + name or Path(recipe['original_path']).resolve() != target:
                    raise ValueError('Atlas instructions target the wrong file')
                header = inside(package, recipe['header']).read_bytes()
                old_offset = int(recipe['original_data_offset'])
                if (recipe['original_sha256'] != before or recipe['patched_sha256'] != patched
                        or hashlib.sha256(header).hexdigest() != hashes[recipe['header']]
                        or not 0 < old_offset <= stream.seek(0, os.SEEK_END)
                        or len(header) + stream.tell() - old_offset != recipe['expanded_bytes']):
                    raise ValueError('Atlas recipe or header differs from the build')
                payload = (header, old_offset)
            else:
                if hashes.get(name) != patched:
                    raise ValueError('Payload is missing from the build seal: ' + name)
                payload = inside(package, name).read_bytes()
            if isinstance(payload, bytes) and hashlib.sha256(payload).hexdigest() != patched:
                raise ValueError('Seed payload checksum differs: ' + name)
            if before != patched:
                payloads[relative.casefold()] = payload
            receipt_rows.append(dict(relative_path=relative, original_sha256=before, patched_sha256=patched))
        if stage_name.casefold() not in targets:
            raise ValueError('Seed has no stage action')
        for dependency in plan['dependencies']:
            relative = safe_relative(dependency['relative_path'])
            with inside(game, relative).open('rb') as stream:
                if digest_stream(stream) != dependency['sha256']:
                    raise ValueError('Steam dependency changed: ' + relative)
        require_closed()
        receipt = dict(status='applying', mode='in-place', game_root=str(game),
                       seed=result['seed'], files=receipt_rows)
        save(journal, receipt)
        try:
            print('Writing seed changes in place.', flush=True)
            for relative, payload in payloads.items():
                stream = targets[relative]
                if isinstance(payload, tuple):
                    write_atlas(stream, *payload)
                else:
                    stream.seek(0)
                    stream.write(payload)
                    stream.truncate()
                stream.flush()
                os.fsync(stream.fileno())
            print('Verifying the installed seed.', flush=True)
            for row in receipt_rows:
                key = row['relative_path'].casefold()
                if key in payloads and digest_stream(targets[key]) != row['patched_sha256']:
                    raise ValueError('Installed checksum differs: ' + row['relative_path'])
        except BaseException:
            receipt['status'] = 'interrupted'
            save(journal, receipt)
            raise
    receipt.update(status='installed', apply_seconds=round(perf_counter() - started, 2),
                   apply_target_seconds=plan['apply_target_seconds'])
    save(journal, receipt)
    return receipt


if __name__ == '__main__':
    from beta_support import choose_game, running
    import portable_paths

    def require_closed():
        if running():
            raise ValueError('Close ZOE2 completely before applying.')

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', required=True, type=Path)
    args = parser.parse_args()
    receipt = deploy(args.package, choose_game(portable_paths.game()), require_closed)
    save(portable_paths.STATE / 'last-applied.json', dict(package=str(args.package.resolve())))
    print(f"Applied and verified in {receipt['apply_seconds']:.2f} seconds.", flush=True)
