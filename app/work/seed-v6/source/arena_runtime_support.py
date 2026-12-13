import portable_paths as _portable
"""Hash-checked local proximity fixes; game files are never patched here."""
import hashlib,json,shutil
from pathlib import Path
STORE=Path(__file__).resolve().parents[1]/'runtime-fixes/proximity-v8'
CONTRACT={'version': '6.4.15-local.27-aumaan-native-movement-and-healing-dispatch', 'contracts': [{'name': 'FakeAumaanReachAdapter', 'stage': 'shuffled combat actors', 'bindings': [['am01g', 4294781001], ['am01g', 4294912100], ['ba02', 4294915707], ['ba03', 4294959705], ['ca02', 4294892883], ['cs01', 4294959705], ['cy02', 4294915707], ['ef01', 4294915707], ['ef02g', 4294892883], ['fa01', 4294959705], ['fr02', 4294932111], ['fr04g', 4294959705], ['vc01', 4294915707], ['vs_ba02', 4294915707], ['vs_ca02', 4294892883], ['vs_cs01', 4294959705], ['vs_cy02', 4294915707], ['vs_ef01', 4294915707], ['vs_ef02', 4294892883], ['vs_vc01', 4294915707], ['vs_wn01', 2146269963], ['wn01', 2146269963]], 'native_arena': 'am02', 'native_original_called_once': True, 'gameplay_verified': False, 'healing_states': [20, 21, 24], 'shared_motion_states': [22, 23], 'tick_entry': 432, 'heal_gate_entry': 0, 'hooks': [{'entry': '0x1404f4c90', 'offset': 0, 'stolen': 'e9abd22a07'}, {'entry': '0x14778e180', 'offset': 512, 'stolen': '4889742420'}, {'entry': '0x147790550', 'offset': 1024, 'stolen': '4889e048895808'}, {'entry': '0x147791970', 'offset': 1536, 'stolen': '48895c2410'}, {'entry': '0x147792e00', 'offset': 2048, 'stolen': '534883ec40'}, {'entry': '0x147794150', 'offset': 2560, 'stolen': '48895c2418'}, {'entry': '0x1477a902e', 'offset': 8192, 'stolen': 'e82d80d5f8'}, {'entry': '0x1491212da', 'offset': 7168, 'stolen': '0f29bde7ffffff'}, {'entry': '0x1476c24c0', 'offset': 12288, 'stolen': 'e80b5902f9'}, {'entry': '0x144d947da', 'offset': 13312, 'stolen': '8b83a4120000'}], 'exe_sha256': '944003af372514a8dfd3d832c4395c26c2e7dabf2bec0ebaab9db60454179e46', 'tick_sha256': 'd29b446ad19c47cb7cba7b87c984d5ac961806e251dcfa956ac5a9e9ff262f21', 'panel_gate': {'entry': '0x1477a902e', 'offset': 8192, 'stolen': 'e82d80d5f8', 'source_sha256': '6642d525740862e4578a6fea24a21b4f398f7a21d9d9fa1a557cf49153133a67', 'factory_preserved_in': ['am02', 'vs_am02', 'ex02'], 'gameplay_verified': False}, 'panel_travel': {'stages': ['am02', 'vs_am02'], 'world_y': -8192, 'approach_state': 0, 'gameplay_verified': False}, 'board_query_guard': {'entry': '0x1476c24c0', 'offset': 12288, 'stolen': 'e80b5902f9', 'manager': '0x14156d5c8', 'native_query': '0x1406e7dd0', 'source_sha256': 'c0f3cb49a5dac5a153d0199e4ce5c28b88216241ce9677ec52c309477cc33a82', 'missing_manager_result': 0, 'native_query_preserved_when_present': True, 'gameplay_verified': False}, 'movement_policy': 'native movement only; relocation and velocity writes disabled', 'healing_dispatch': {'entry': '0x144d947da', 'states': [20, 21, 24], 'fallback_state': 2, 'source_sha256': '1b67af044974a51a240c22b7bd611cde1ec97557218c7d931345cd5a853809e3', 'gameplay_verified': False}}], 'source_sha256': 'a01a616508fedd6a0d82d5837b42335df140bab8fce3d6121a78b8b614668a7e'}
LEGACY_CONTRACT_HASH='f9cfd54156ea8991a45196811081ddd664da3306e6f99209500836f19efa4de7'
PRIOR_CONTRACT_HASH='4ddf15549be07dcc2c778ad80805b6377cd7fe6480f1e9772205c77606fae06c'
HELPERS=frozenset(c['name']+'.exe' for c in CONTRACT['contracts'])
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def install(package):
 p=Path(package);(p/'runtime').mkdir(exist_ok=True)
 for c in CONTRACT['contracts']:
  name=c['name']+'.exe';source=STORE/name
  if sha(source)!=c['exe_sha256']:raise ValueError('Local proximity helper changed: '+name)
  shutil.copy2(source,p/'runtime'/name)
 (p/'proximity-fix-contract.json').write_text(json.dumps(CONTRACT,indent=2)+'\n',encoding='utf-8')
 return CONTRACT

def verify(package,manifest):
 p=Path(package)
 contract=manifest.get('proximity_fixes')
 if contract!=CONTRACT and hashlib.sha256(json.dumps(contract,sort_keys=True,separators=(',',':')).encode()).hexdigest()not in (LEGACY_CONTRACT_HASH, PRIOR_CONTRACT_HASH):
  raise ValueError('Proximity support contract missing or changed')
 if json.loads((p/'proximity-fix-contract.json').read_text(encoding='utf-8'))!=contract:raise ValueError('Packaged proximity contract differs')
 declared={h['file']:h['sha256'] for h in manifest['runtime_helpers']}
 for c in contract['contracts']:
  name=c['name']+'.exe'
  if declared.get(name)!=c['exe_sha256'] or sha(p/'runtime'/name)!=c['exe_sha256']:raise ValueError('Missing or altered proximity helper: '+name)
 return dict(passed=True,helpers=sorted(HELPERS),gameplay_verified=False)
