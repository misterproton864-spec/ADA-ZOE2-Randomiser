"""Use an authored fortress visibility profile for foreign phase-two bosses."""

import hashlib

from scx_call_arguments import call_arguments
from scx_bytecode import native_calls
import struct


FILE = '1df8525b.scx'
SOURCE_SHA256 = 'f9d00d3eb78e0b19d2425b7918653494352d260a923622d095e1b9d17cd00cd0'
PHASE_TWO_SPAWN = 939
# These command pairs set fog colour and distance/density. The donor pair is
# also authored in fr04g, the neighbouring fortress combat stage.
FOG_CALLS = ((1055, 43109, 0xbffd6229, 3), (1090, 43144, 0x6ff9323f, 4))


def adapt(stage, name, original, script, sites):
    if stage != 'fr02':
        return script, None
    phase = [site for site in sites if site['source_call']==PHASE_TWO_SPAWN]
    if len(phase)!=1:
        raise ValueError('Missing Inhert phase-two assignment')
    if phase[0]['replacement_identity']=='Inhert':
        return script, None
    if name!=FILE or hashlib.sha256(original).hexdigest()!=SOURCE_SHA256:
        raise ValueError('Original Inhert arena script differs')
    result=bytearray(script)
    commands=dict(native_calls(original))
    edits=[]
    for target, donor, command, count in FOG_CALLS:
        if commands.get(target)!=command or commands.get(donor)!=command:
            raise ValueError('Inhert fog command differs')
        target_args=call_arguments(original,target)
        donor_args=call_arguments(original,donor)
        if len(target_args)!=count or len(donor_args)!=count:
            raise ValueError('Inhert fog argument count differs')
        for old, new in zip(target_args,donor_args):
            if old['kind']!=0xc1 or new['kind']!=0xc1:
                raise ValueError('Inhert fog must use float literals')
            offset=old['offset']
            before=struct.pack('<I',old['value'])
            after=struct.pack('<I',new['value'])
            if result[offset:offset+4]!=before:
                raise ValueError('Inhert fog literal already changed')
            result[offset:offset+4]=after
            edits.append(dict(offset=offset,before=before.hex(),after=after.hex()))
    return bytes(result),dict(source_phase_call=PHASE_TWO_SPAWN,edits=edits,gameplay_verified=False)


def verify_prefix(stage,name,original,script,sites,report):
    expected,proof=adapt(stage,name,original,original,sites)
    if report!=proof:
        raise ValueError('Inhert arena visibility report differs')
    if proof is None:
        return set()
    allowed=set()
    for edit in proof['edits']:
        offset=edit['offset']
        if script[offset:offset+4]!=expected[offset:offset+4]:
            raise ValueError('Inhert arena visibility literal differs')
        allowed.update(range(offset,offset+4))
    return allowed
