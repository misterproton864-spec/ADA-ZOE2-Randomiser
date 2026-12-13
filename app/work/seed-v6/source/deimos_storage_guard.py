"""Reject Deimos pools that index beyond the ENE loader's declared rows."""
import struct
from scx_bytecode import native_calls
from scx_call_arguments import call_arguments
from scx_manager_chain_adapter import MANAGER_TYPES

def validate(files):
    counts=[]
    for name,data in files.items():
        if not name.endswith('.ene'):
            continue
        if len(data)<32:
            raise ValueError('Deimos ENE header is truncated: '+name)
        count=struct.unpack_from('<H',data,2)[0]
        base=struct.unpack_from('<I',data,4)[0]
        if base!=32 or not count or len(data)<base+count*112:
            raise ValueError('Deimos declared ENE storage is invalid: '+name)
        counts.append(count)
    if not counts:
        raise ValueError('Deimos has no declared ENE table')
    limit=min(counts)
    pools=[]
    for name,data in files.items():
        if not name.endswith('.scx'):
            continue
        for offset,command in native_calls(data):
            if command not in MANAGER_TYPES:
                continue
            args=call_arguments(data,offset)
            capacity=next((a for i,a in enumerate(args) if i and args[i-1]['kind']==0xdd and a['kind']==0xc0),None)
            if capacity is None or type(capacity['value']) is not int or not 1<=capacity['value']<=limit:
                raise ValueError('Deimos pool exceeds declared ENE rows: '+name+' at '+str(offset)+
                                 '; capacity='+str(None if capacity is None else capacity['value'])+'; rows='+str(limit))
            pools.append(dict(type=MANAGER_TYPES[command],capacity=capacity['value']))
    if not pools:
        raise ValueError('Deimos enemy managers could not be verified')
    return dict(declared_record_limit=limit,pools=pools,gameplay_verified=False)
