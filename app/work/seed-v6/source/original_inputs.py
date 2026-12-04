import portable_paths as _portable
from pathlib import Path
from file_hashes import sha
from beta_support import STAGE as STAGE_SHA,ATLASES as ATLAS_HASHES
def pinned_input(candidates,expected):
 for p in map(Path,candidates):
  if p.is_file():
   if sha(p)!=expected:raise ValueError('Preserved original hash differs: '+str(p))
   return dict(path=str(p.resolve()),sha256=expected)
 raise FileNotFoundError('Missing original game input. Verify the game files in Steam.')
def resolve_stage(vanilla_stage=None):return pinned_input([_portable.game()/'ZOE2/STAGE.DAT'],STAGE_SHA)
def resolve(game,vanilla_stage=None,*,verified_inputs=None):
 game=Path(game).resolve()
 def resource(relative,expected):
  path=game/relative
  if verified_inputs is not None and verified_inputs.get(relative)==expected:
   return dict(path=str(path.resolve(strict=True)),sha256=expected)
  return pinned_input([path],expected)
 return dict(format=1,game_root=str(game),stage=resource('ZOE2/STAGE.DAT',STAGE_SHA),atlases={n:resource('atlas/'+n,h) for n,h in ATLAS_HASHES.items()},source_access='steam-read-only',original_hashes_verified=True)
