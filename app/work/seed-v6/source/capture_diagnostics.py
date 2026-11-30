import portable_paths as _portable
"""Build the read-only recorder with seed and pre-entry resource diagnostics."""
import json, subprocess
from pathlib import Path
from archive_tools import W

CSC = _portable.compiler()

def build(out, seed, archive_sha256):
    out = Path(out)
    source = (W/'progression-v4/source/CaptureEncounter.cs').read_text()
    marker = 'var snapshot=Obj("utc",'
    assert source.count(marker) == 1
    source = source.replace(marker, 'var snapshot=Obj("candidate_seed",'+json.dumps(str(seed))+',"archive_sha256",'+json.dumps(archive_sha256)+',"utc",')
    marker = '      "registry_count",'
    assert source.count(marker) == 1
    combat = ''' static object PlayerCombat() {
  long player=Ptr(VA(0x14156d710));
  if(player==0||Read(player+0x9b,1)[0]!=0)return Obj("jehuty_present",false);
  return Obj("jehuty_present",true,"actor_serial",U32(player+8),
   "motion",Read(player+0x99,1)[0],"state",U32(player+0x12a0),"pending_state",U32(player+0x12a4),
   "combat_flags",U32(player+0xbec),"frame_flags",Hex(Ptr(player+0x18a0)),
   "scene_flags",U32(VA(0x1415357f8)),"secondary_scene_flags",U32(VA(0x1415357fc)));
 }
 static void RecordCombat(Process game, JavaScriptSerializer serializer,string folder) {
  var timer=Stopwatch.StartNew();
  Console.WriteLine("Recording Jehuty combat for up to 90 seconds: "+folder);
  using(var stream=new StreamWriter(Path.Combine(folder,"jehuty-combat.jsonl"))) {
   stream.AutoFlush=true;
   while(timer.ElapsedMilliseconds<90000) {
    if(game.HasExited)break;
    long at=timer.ElapsedMilliseconds;
    var sample=Obj("elapsed_ms",at,"candidate_seed",SEED_LITERAL,"archive_sha256",ARCHIVE_LITERAL,
     "stage",Try(delegate{return System.Text.Encoding.ASCII.GetString(Read(VA(0x141535830),16)).Split((char)0)[0];}),
     "registry_count",Try(delegate{return U16(VA(0x14153f4e4));}),"player_combat",Try(PlayerCombat),
     "viper_runtime",Try(ViperRuntime));
    stream.WriteLine(serializer.Serialize(sample));
    long wait=at+50-timer.ElapsedMilliseconds;
    if(wait>0)Thread.Sleep((int)wait);
   }
  }
 }
'''
    combat = combat.replace('SEED_LITERAL', json.dumps(str(seed))).replace('ARCHIVE_LITERAL', json.dumps(archive_sha256))
    marker_main = ' static int Main(string[] args) {'
    marker_watch = '   bool watch=args.Length>0&&args[0]=="--watch";'
    assert source.count(marker_main) == source.count(marker_watch) == 1
    source = source.replace(marker_main,combat+marker_main).replace(marker_watch,'''
   if(args.Length==1&&args[0]=="--combat") {
    try {RecordCombat(game,serializer,folder);}finally{CloseHandle(handle);}
    return 0;
   }
'''+marker_watch)
    fields = '''      "loading_stage",Try(delegate{return System.Text.Encoding.ASCII.GetString(Read(VA(0x141542708),16)).Split((char)0)[0];}),
      "resource_phase",Try(delegate{return U32(Ptr(VA(0x1415441d8))+0x5c);}),
      "resource_part",Try(delegate{return U32(VA(0x1410f1d7c));}),
      "player_combat",Try(PlayerCombat),
      "scripted_arena_clamp",Try(delegate{long clamp=Ptr(VA(0x141535930));return Obj("enabled_mask",U32(clamp+0x64),"inner_bounds_hex",BitConverter.ToString(Read(clamp,32)),"outer_bounds_hex",BitConverter.ToString(Read(clamp+0x20,32)));}),
      "sky_resource_filter_entry_hex",Try(delegate{return BitConverter.ToString(Read(VA(0x14008a9c0),7));}),
'''
    source = source.replace(marker, fields+marker)
    source = source.replace('string current=serializer.Serialize(snapshot["current_stage"]);',
                            'string current=serializer.Serialize(Obj("current_stage",snapshot["current_stage"],"loading_stage",snapshot["loading_stage"],"resource_phase",snapshot["resource_phase"],"resource_part",snapshot["resource_part"]));')
    from encounter_counters import augment
    source = augment(source)
    from viper_diagnostics import augment as augment_viper
    source = augment_viper(source)
    from viola_diagnostics import augment as augment_viola
    source = augment_viola(source,seed)
    from aumaan_diagnostics import augment as augment_aumaan
    source = augment_aumaan(source)
    from inhert_diagnostics import augment as augment_inhert
    source = augment_inhert(source)
    from native_pool_diagnostics import augment as augment_native_pool
    source = augment_native_pool(source)
    path = out/'CaptureEncounter.cs'
    path.write_text(source)
    subprocess.run([CSC,'/nologo','/platform:x64','/optimize+','/r:System.Web.Extensions.dll','/out:'+str(out/'CaptureEncounter.exe'),str(path)],check=True)
    subprocess.run([str(out/'CaptureEncounter.exe'),'--self-test'],check=True)
    (out/'Record Jehuty combat.cmd').write_text('@echo off\n"%~dp0CaptureEncounter.exe" --combat\necho Exit code: %errorlevel%\npause\n')
