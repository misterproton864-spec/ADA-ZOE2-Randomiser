"""Offline variant edits for the native hidden Jehuty CPU spawn routine.

Keep the hidden encounter's spawn command, CPU setup and stage script.
The caller supplies the original executable bytes through a virtual-address
reader. These edits are experimental until combat and the unlock are tested.
"""

import hashlib
import struct
import subprocess
from pathlib import Path
from randomizer_settings import JEHUTY_VARIANTS

STAGE = 'ex03'
HELPER = 'HiddenJehutyAdapter.exe'
IMAGE_BASE = 0x140000000
ATTACK_POLICY = 'ranged-pressure-v1'
_RANGED_DECISION = 0x149cf3983
_ORIGINAL_RANGED_DECISION = bytes.fromhex('83f80c0f8e91040000')


_MODEL_INSTRUCTION = 0x149d23659
_FLAGS_INSTRUCTION = 0x149d23787
_HIDDEN_FIGHT_FLAG = 0x2000000000000000
_FRAMES = {
    'Normal Jehuty': (0x140d25d30, b'jeh_def.mdz', 0),
    'Jehuty Ver.2': (0x140d25d30, b'jeh_def.mdz', 0x0100000000000000),
    'Damaged Jehuty': (0x140d47bd0, b'jeh_brk_game.mdz', 0x0200000000000000),
    'Naked Jehuty': (0x140d47be8, b'jeh_naked.mdz', 0x0400000000000000),
}
_FRAME_DONOR = {
    'Normal Jehuty': 'jehuty',
    'Jehuty Ver.2': 'jehuty',
    'Damaged Jehuty': 'jeh_brk',
    'Naked Jehuty': 'jeh_naked',
}

_FRAME_FLOW_PREFIX = {
    'jehuty': 'jeh',
    'jeh_brk': 'jeh_brk',
    'jeh_naked': 'jeh_naked',
}

# The CPU factory hashes a J-prefixed name from the executable. These
# null-terminated suffixes have no resource ID in the stock archive.
_CPU_MODEL = {
    'Normal Jehuty': (0x140d1f0c1, 'jef_def_end.mdz'),
    'Jehuty Ver.2': (0x140d1f0c1, 'jef_def_end.mdz'),
    'Damaged Jehuty': (0x140d1f0a9, 'jef_brk_end.mdz'),
    'Naked Jehuty': (0x140d25c6f, 'j_tr_ab_bk.mdz'),
}

def cpu_visual_keys(variant, texture):
    from archive_tools import strcode32
    model_name=_CPU_MODEL[variant][1]
    return (f'{strcode32(model_name):08x}.mdz', f'{strcode32("ada_cpu_"+texture):08x}.tex')

def separate_cpu_visuals(variant, info, donor):
    model_key,texture_key=cpu_visual_keys(variant,info['texture'])
    original=struct.pack('<I',int(info['texture'][:8],16))
    replacement=struct.pack('<I',int(texture_key[:8],16))
    result={}
    # MDZ's texture-bank reference is at 32. TEX's bank ID is at 16.
    for key,source,offset in ((model_key,info['model'],32),(texture_key,info['texture'],16)):
        data=donor[source]
        if data[offset:offset+4]!=original or data.count(original)!=1:
            raise ValueError('Unexpected Jehuty texture bank reference: '+source)
        result[key]=data[:offset]+replacement+data[offset+4:]
    return result,texture_key

def verify_cpu_visual_ids(archive, frames):
    keys={key[:8] for name,info in frames.items() for key in cpu_visual_keys(name,info['texture'])}
    original={row['name'][:8] for stage in archive.stages for group in archive.groups(stage) for row in group['files']}
    if keys & original:raise ValueError('CPU Jehuty resource ID already exists in the original archive')


def frame_flows(stage):
    from archive_tools import strcode32

    prefix = _FRAME_FLOW_PREFIX[stage]
    return [f'{strcode32(f"{prefix}_{color}.flw"):08x}.flw'
            for color in ('blue', 'yellow', 'red')]


def audit_resources(archive):
    """Resolve the CPU model, texture, health-dependent flows and default motion."""
    from archive_tools import L, strcode32
    from mixed_boss_catalog import payloads

    hidden = payloads(archive, 'ex03')
    donors = {stage: payloads(archive, stage) for stage in set(_FRAME_DONOR.values())}
    motion_key = f'{strcode32("jeh_def.mts"):08x}.mts'
    motion = donors['jehuty'][motion_key]
    pointer = struct.unpack_from('<I', motion)[0]
    if not 0 <= pointer < len(motion) or motion[pointer:].split(b'\0', 1)[0] != b'jeh_def.mtl':
        raise ValueError('Hidden Jehuty default motion library differs')
    library_key = f'{strcode32("jeh_def.mtl"):08x}.mtl'
    library = donors['jehuty'][library_key]
    if any(files.get(motion_key) != motion or files.get(library_key) != library for files in donors.values()):
        raise ValueError('Hidden Jehuty CPU motion differs between the player frame banks')
    indexes = {
        label: {line.split('\t', 1)[0] for line in (L/'Loader-Test'/f'{label}-index.txt').read_text().splitlines()}
        for label in ('main', 'small')
    }

    result = {}
    for variant, (_, model_name, frame_flag) in _FRAMES.items():
        source = _FRAME_DONOR[variant]
        files = donors[source]
        model_key = f'{strcode32(model_name.decode()):08x}.mdz'
        model = files[model_key]
        texture_key = f'{struct.unpack_from("<I", model, 32)[0]:08x}.tex'
        texture = files[texture_key]
        native_model = model_key in hidden
        if native_model and (hidden[model_key] != model or hidden.get(texture_key) != texture):
            raise ValueError('Hidden Jehuty stage has a different model or texture: '+variant)
        flows = frame_flows(source)
        for key in flows:
            if key not in files:
                raise ValueError('CPU Jehuty is missing a health-dependent flow: '+variant+'/'+key)
            if key in hidden and hidden[key] != files[key]:
                raise ValueError('Hidden Jehuty uses a different health-dependent flow: '+variant+'/'+key)
        archive_source = 'ex03' if native_model else source
        suffix = texture_key[:-4]
        names = [f'@{archive_source}_{suffix}{ext}' for ext in ('.dat', '.tbl')]
        if any(not set(names) <= index for index in indexes.values()):
            raise ValueError('Hidden Jehuty texture missing from an atlas: '+variant)
        aliases = {f'@ex03_{suffix}{ext}': name for ext, name in zip(('.dat', '.tbl'), names)}
        result[variant] = dict(
            model=model_key, model_sha256=hashlib.sha256(model).hexdigest(),
            texture=texture_key, texture_sha256=hashlib.sha256(texture).hexdigest(),
            donor=archive_source, stage_imports=[key for key in (texture_key, model_key, *flows) if key not in hidden],
            flow_donor=source, flows={key: hashlib.sha256(files[key]).hexdigest() for key in flows},
            atlas_aliases={} if native_model else aliases, frame_flag=f'{frame_flag:016x}',
            motion_script=motion_key, motion_script_sha256=hashlib.sha256(motion).hexdigest(),
            motion_library=library_key, motion_library_sha256=hashlib.sha256(library).hexdigest(),
        )
    return result


def native_edits(read, variant):
    """Return verified (virtual address, original bytes, replacement bytes) edits."""
    model_address, model_name, frame_flag = _FRAMES[variant]
    if read(model_address, len(model_name) + 1) != model_name + b'\0':
        raise ValueError('Jehuty model name differs from the expected executable')

    # Keep the factory's own string-to-model hashing and model loading.
    # The shared constructor clears the new actor's flags before adding its
    # common bits. This factory then ORs in the hidden marker and frame bits.
    if (read(0x14071efbf, 7) != bytes.fromhex('4889bba0180000')
            or read(_FLAGS_INSTRUCTION + 10, 7) != bytes.fromhex('480983a0180000')):
        raise ValueError('Hidden Jehuty actor flag initialization differs')
    model_before = bytes.fromhex('4c 8d 0d 88 45 02 f7')
    model_after = model_before[:3] + struct.pack('<i', model_address - (_MODEL_INSTRUCTION + 7))
    flags_before = bytes.fromhex('48 b8 00 00 00 00 00 00 00 24')
    flags_after = flags_before[:2] + struct.pack('<Q', _HIDDEN_FIGHT_FLAG | frame_flag)
    edits = (
        (_MODEL_INSTRUCTION, model_before, model_after),
        (_FLAGS_INSTRUCTION, flags_before, flags_after),
    )
    for address, expected, _ in edits:
        if read(address, len(expected)) != expected:
            raise ValueError(f'Hidden Jehuty CPU factory bytes differ at {address:#x}')
    return tuple(edit for edit in edits if edit[1] != edit[2])


def plan(archive, seed, settings):
    from mixed_boss_catalog import payloads
    if settings['boss_mode'] != 'shuffle_test':
        return None, {}
    enabled = [name for name in JEHUTY_VARIANTS if name in settings['enabled_bosses']]
    if not enabled:
        return None, {}
    variant = min(enabled, key=lambda name: hashlib.sha256(f'{seed}\0hidden-jehuty\0{name}'.encode()).digest())
    resources = audit_resources(archive)[variant]
    donor = payloads(archive, resources['donor'])
    flow_donor = payloads(archive, resources['flow_donor'])
    added = {key: (flow_donor if key in resources['flows'] else donor)[key]
             for key in resources['stage_imports']}
    report = dict(stage=STAGE, identity='Jehuty', variant=variant, candidates=enabled,
                  resources=resources, helper=HELPER if variant != 'Naked Jehuty' else None)
    return report, added


def runtime_stages(hidden, rows, *, all_frames=False):
    stages = {STAGE: hidden['variant']} if hidden else {}
    for row in rows:
        for site in row['sites']:
            variant = site.get('replacement_variant', row.get('variant'))
            if variant not in JEHUTY_VARIANTS:
                continue
            stage = row['stage']
            if stage in stages and stages[stage] != variant:
                raise ValueError('One Jehuty CPU frame is supported per arena')
            stages[stage] = variant
    return {stage: name for stage, name in sorted(stages.items())
            if all_frames or name != 'Naked Jehuty'}


def install_adapter(out, stages, exe, *, separate_visual_stages=()):
    import portable_paths
    from beta_support import EXE

    image = Path(exe).read_bytes()
    if hashlib.sha256(image).hexdigest() != EXE:
        raise ValueError('Hidden Jehuty adapter requires the verified Steam executable')
    pe = struct.unpack_from('<I', image, 0x3c)[0]
    table = pe + 24 + struct.unpack_from('<H', image, pe+20)[0]
    sections = [
        struct.unpack_from('<III', image, table+i*40+12)
        for i in range(struct.unpack_from('<H', image, pe+6)[0])
    ]

    def read(address, size):
        rva = address - IMAGE_BASE
        va, _, raw = next(s for s in sections if s[0] <= rva and rva+size <= s[0]+s[1])
        offset = raw + rva-va
        return image[offset:offset+size]

    if read(_RANGED_DECISION, len(_ORIGINAL_RANGED_DECISION)) != _ORIGINAL_RANGED_DECISION:
        raise ValueError('Jehuty ranged decision bytes differ')

    rules = []
    for stage, name in stages.items():
        if not stage.isascii() or not 1 <= len(stage) <= 7 or not stage.replace('_','').isalnum():
            raise ValueError('Invalid Jehuty target arena')
        native_edits(read, name)
        model, _, flags = _FRAMES[name]
        if stage in separate_visual_stages:
            model,alias=_CPU_MODEL[name]
            if read(model,len(alias)+1)!=alias.encode('ascii')+b'\0':
                raise ValueError('CPU Jehuty model lookup string differs')
        rules.append(f'new Frame("{stage}", 0x{model:x}L, 0x{(_HIDDEN_FIGHT_FLAG | flags):x}UL)')
    source = Path(__file__).with_name('HiddenJehutyAdapter.cs').read_text()
    output = Path(out)/'runtime'/HELPER
    generated = output.with_suffix('.cs')
    generated.write_text(source.replace('/* SeedFrames */', ',\n'.join(rules)).replace('PINNED_EXE_HASH', EXE))
    subprocess.run([portable_paths.compiler(), '/nologo', '/platform:x64', '/optimize+',
                    '/out:'+str(output), str(generated)], check=True)
    subprocess.run([str(output), '--self-test'], check=True)
