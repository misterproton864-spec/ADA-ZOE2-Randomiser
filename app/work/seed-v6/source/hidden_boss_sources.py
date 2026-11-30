"""Verify native spawn sources for New Game Plus bosses and Jehuty frames."""

import hashlib
import math
import struct

from scx_bytecode import instructions
from scx_call_arguments import call_arguments
from randomizer_settings import HIDDEN_AUMAAN


HIDDEN_AUMAAN_FACTORY = 0xbfe5f360
HIDDEN_JEHUTY_FACTORY = 0xff9c5ffe
SOURCES = (
    (HIDDEN_AUMAAN, 'ex02', '6c393b07.scx',
     '0f094bf2181ace847afa0c3ec271ea989f2cc8407060a7ae9ab38fc582d30ea1',
     2513, HIDDEN_AUMAAN_FACTORY, 0xffffd577, (0xb1, 0xb1, 0xe2, 0xc5), 1302),
    ('Naked Jehuty', 'ex03', '36ccd275.scx',
     '25e770955a1503e382d841406826a0c0f727cad68cb903e4b6407c2da97f9cc3',
     2439, 0xff9c5ffe, 0xe5f680a9, (0xc0, 0xc0, 0xdf, 0xc5), 1203),
)

_COMPLETION = {
    # Aumaan's shared initializer parses E2 into actor+0x16ac and selects the
    # alternate death path. Jehuty's CPU factory parses DF on its controller.
    'ex02': (0xe2, 1076, 1145, 1070),
    'ex03': (0xdf, 1013, 1082, 993),
}

# Versus stages also use these factories. They register a player slot, so an
# ordinary Story boss handoff must not invoke them as generic enemy factories.
JEHUTY_FACTORIES = (
    ('Normal Jehuty', 0xfffccb5c, (4204, 5218)),
    ('Jehuty Ver.2', 0xa631a33a, (4304, 5318)),
    ('Damaged Jehuty', 0x86b11f69, (4404, 5418)),
    ('Naked Jehuty', 0xefc9ce69, (4517, 5531)),
)
VERSUS_FILE = '0c1b6201.scx'
VERSUS_SHA256 = '274f299aeddbe10cbd84aa6c957845054ff8315191622bbaacab0c44877ff914'


def audit_jehuty_frames(archive):
    from mixed_boss_catalog import payloads

    script = payloads(archive, 'ex04')[VERSUS_FILE]
    if hashlib.sha256(script).hexdigest() != VERSUS_SHA256:
        raise ValueError('ex04: original Versus spawn script differs')
    rows = []
    for label, command, offsets in JEHUTY_FACTORIES:
        for offset, actor in zip(offsets, (0xffffd577, 0xffffe8d4)):
            if script[offset:offset + 5] != struct.pack('<BI', 0x88, command):
                raise ValueError(label + ': Versus factory differs')
            args = call_arguments(script, offset)
            if (tuple(arg['kind'] for arg in args) != (0xc0,) + (0xb1,) * 8 + (0xc0,)
                    or args[0]['value'] != actor or args[-1]['value'] != 3):
                raise ValueError(label + ': Versus player argument frame differs')
        rows.append(dict(variant=label, stage='ex04', file=VERSUS_FILE,
                         source_sha256=VERSUS_SHA256, factory=f'{command:08x}',
                         player_spawn_offsets=list(offsets)))
    return rows


def audit(archive):
    from mixed_boss_catalog import payloads

    rows = []
    for label, stage, file, digest, offset, command, actor, tail, callback in SOURCES:
        script = payloads(archive, stage)[file]
        if hashlib.sha256(script).hexdigest() != digest:
            raise ValueError(stage + ': original hidden boss script differs')
        if script[offset:offset + 5] != struct.pack('<BI', 0x88, command):
            raise ValueError(stage + ': hidden boss factory differs')
        args = call_arguments(script, offset)
        if tuple(arg['kind'] for arg in args) != (0xc0, 0xc0) + (0xc1,) * 6 + tail:
            raise ValueError(stage + ': hidden boss argument frame differs')
        if (args[0]['value'], args[1]['value'], args[-1]['value']) != (actor, 2, callback):
            raise ValueError(stage + ': hidden boss actor, mode or script callback differs')
        transforms = [struct.unpack('<f', struct.pack('<I', arg['value']))[0] for arg in args[2:8]]
        if not all(map(math.isfinite, transforms)):
            raise ValueError(stage + ': hidden boss transform is invalid')
        boundaries = {pos: raw for pos, _, raw in instructions(script)}
        tag, finish, camera_call, camera_finish = _COMPLETION[stage]
        if (args[-2]['kind'] != tag
                or boundaries.get(callback) != struct.pack('<BI', 0x87, finish)
                or boundaries.get(callback + 5) != b'\x89'
                or finish not in boundaries):
            raise ValueError(stage + ': hidden boss defeat procedure differs')
        if boundaries.get(camera_call) != bytes.fromhex('88d462feff') or camera_finish not in boundaries:
            raise ValueError(stage + ': hidden boss victory camera callback differs')
        camera_args = call_arguments(script, camera_call)[-2:]
        if [(arg['kind'], arg['value']) for arg in camera_args] != [(0xdf, None), (0xc5, camera_finish)]:
            raise ValueError(stage + ': hidden boss victory camera callback differs')
        if stage == 'ex02':
            # The native factory receives two local variables after the six
            # transform literals. Pin their assignments as well as their use.
            if (tuple(arg['reference'] for arg in args[8:10]) != (0x85ff, 0x8604)
                    or script[2409:2435] != bytes.fromhex(
                        '80b0c00400000082b10486000080b0c0e803000082b1ff850000')
                    or script[2491:2503] != bytes.fromhex('80b1ff85000080b104860000')):
                raise ValueError(stage + ': hidden Aumaan HP or spawn parameter differs')
            hp, spawn_parameter = 1000, 4
        else:
            hp, spawn_parameter = (arg['value'] for arg in args[8:10])
            if (hp, spawn_parameter) != (1000, 8):
                raise ValueError(stage + ': hidden Jehuty HP or spawn parameter differs')
        rows.append(dict(variant=label, stage=stage, file=file, source_sha256=digest,
                         factory=f'{command:08x}', actor_id=actor, mode=2,
                         spawn_offset=offset, script_callback=callback,
                         completion_option=f'{tag:02x}', victory_procedure=finish,
                         victory_camera_command=camera_call, victory_camera_callback=camera_finish,
                         native_hp_argument=hp, native_spawn_parameter=spawn_parameter))
    return rows
