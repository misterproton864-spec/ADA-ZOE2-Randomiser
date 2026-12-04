import portable_paths as _portable
"""Build the read-only recorder with seed and pre-entry resource diagnostics."""
import json, subprocess
from pathlib import Path
from archive_tools import W

CSC = _portable.compiler()

def build(out, seed, archive_sha256):
    out = Path(out)
    from arena_runtime_support import CONTRACT
    aumaan = next(row for row in CONTRACT['contracts'] if row['name'] == 'FakeAumaanReachAdapter')
    aumaan_stages = {stage for stage, _ in aumaan['bindings']}
    aumaan_stages.update(aumaan['panel_gate']['factory_preserved_in'])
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
 static object ArenaClampSnapshot(byte[] data) {
  uint mask=BitConverter.ToUInt32(data,0x64);
  var bounds=new Dictionary<string,object>();
  // Native clamp 14520ad90 tests X/Z as pairs and floor/ceiling separately.
  string[] sides={"min_x","min_y","min_z","max_x","max_y","max_z"};
  int[] offsets={0x20,0x24,0x28,0x30,0x34,0x38};
  uint[] masks={9,0x10,0x24,9,2,0x24};
  for(int i=0;i<sides.Length;i++) {
   if((mask&masks[i])==0)continue;
   float limit=BitConverter.ToSingle(data,offsets[i]);
   if(float.IsNaN(limit)||float.IsInfinity(limit))throw new Exception("Invalid arena limit "+sides[i]);
   bounds.Add(sides[i],limit);
  }
  return Obj("enabled_mask",mask,"outer_bounds",bounds,
   "inner_bounds_hex",BitConverter.ToString(data,0,32),"outer_bounds_hex",BitConverter.ToString(data,0x20,32));
 }
 static object ReadArenaClamp() {
  long clamp=Ptr(VA(0x141535930));
  return clamp==0?null:ArenaClampSnapshot(Read(clamp,0x68));
 }
 static string[] OutsideArenaClamp(float[] position,Dictionary<string,object> bounds) {
  var outside=new List<string>();
  string[] axes={"x","y","z"};
  for(int i=0;i<axes.Length;i++) {
   object limit;
   string min="min_"+axes[i],max="max_"+axes[i];
   if(bounds.TryGetValue(min,out limit)&&position[i]<(float)limit)outside.Add(min);
   if(bounds.TryGetValue(max,out limit)&&position[i]>(float)limit)outside.Add(max);
  }
  return outside.ToArray();
 }
 static object AnubisClampSample(float[] position,float[] actorPosition) {
  var clamp=ReadArenaClamp() as Dictionary<string,object>;
  if(clamp==null)return null;
  var bounds=(Dictionary<string,object>)clamp["outer_bounds"];
  return Obj("enabled_mask",clamp["enabled_mask"],"outer_bounds",bounds,
   "position_outside",OutsideArenaClamp(position,bounds),
   "actor_position_outside",OutsideArenaClamp(actorPosition,bounds));
 }
 static void ArenaClampSelfTest() {
  byte[] data=new byte[0x68];data[0x64]=0x2f;
  string[] sides={"min_x","min_z","max_x","max_y","max_z"};
  int[] offsets={0x20,0x28,0x30,0x34,0x38};
  for(int i=0;i<offsets.Length;i++)BitConverter.GetBytes((float)(i+1)).CopyTo(data,offsets[i]);
  var snapshot=(Dictionary<string,object>)ArenaClampSnapshot(data);
  var bounds=(Dictionary<string,object>)snapshot["outer_bounds"];
  if(bounds.Count!=5)throw new Exception("Wrong vc01 arena limit mask");
  for(int i=0;i<sides.Length;i++)if((float)bounds[sides[i]]!=i+1)throw new Exception("Swapped arena limits");
  data[0x64]=0x10;snapshot=(Dictionary<string,object>)ArenaClampSnapshot(data);
  bounds=(Dictionary<string,object>)snapshot["outer_bounds"];
  if(bounds.Count!=1||!bounds.ContainsKey("min_y"))throw new Exception("Floor mask differs");
  Array.Clear(data,0,data.Length);data[0x64]=2;
  BitConverter.GetBytes(1000f).CopyTo(data,0x34);
  snapshot=(Dictionary<string,object>)ArenaClampSnapshot(data);
  bounds=(Dictionary<string,object>)snapshot["outer_bounds"];
  if(bounds.Count!=1||(float)bounds["max_y"]!=1000f)throw new Exception("Wrong wn01 ceiling");
 }
 static string AnubisForm(long vtable,long actor) {
  if(vtable==VA(0x140d80868))return "Anubis 2";
  if(vtable==VA(0x140d80330))return "Aumaan Anubis family";
  // The Fake and compressed-space factories share a class and set this
  // discriminator before the first combat update.
  uint mode=U32(actor+0x1634);
  return mode==0?"Fake Anubis":mode==1?"Compressed-space Anubis":"Unknown Anubis form";
 }
 static object FakeHeightSample(uint state,uint flags,float y,float targetY) {
  // wn01's ceiling is 1000. The native Fake AI still checks the fa01 band
  // at 147848923 before it can request state 5. Samples span multiple reads.
  bool outside=y<7500f||y>12000f;
  float gap=Math.Abs(y-targetY);
  return Obj("outside_native_height_band",outside,"target_height_gap",gap,
   "matches_state_5_height_conditions",outside&&gap>500f&&state!=5&&state!=21&&state!=22&&(flags&4)==0);
 }
 static object AnubisRuntime(long nativeVtable) {
  var actors=new List<object>();
  var seen=new HashSet<long>();
  long end=VA(0x1433fe270)+4*0xf8;
  long current=Ptr(VA(0x1433fe300)+4*0xf8);
  while(current!=0&&current!=end&&seen.Count<4096&&seen.Add(current)) {
   long actor=current;
   byte[] header=Read(actor,40);
   current=BitConverter.ToInt64(header,24);
   long vtable=BitConverter.ToInt64(header,0);
   if(vtable!=VA(nativeVtable))continue;
   string form=AnubisForm(vtable,actor);
   uint flags=U32(actor+0xbec);
   float[] position=FiniteVec3(actor+0x980);
   uint state=U32(actor+0x12a0);
   float[] actorPosition=FiniteVec3(actor+0xb0);
   var sample=Obj("variant",form,"actor_id",Hex(U32(actor+0x78)),"serial",U32(actor+8),
    "position",position,"actor_position",actorPosition,
    "state",state,"pending_state",U32(actor+0x12a4),
    "combat_flags",flags,"native_clamp_bypass",(flags&0x40000)!=0,
    "native_clamp_enabled",(Read(actor+0xbe8,1)[0]&0x10)!=0,
    "hp",U32(actor+0xc20),"max_hp",U32(actor+0xc24));
   if(form=="Anubis 2")
    sample.Add("clamp_observation",Try(delegate{return AnubisClampSample(position,actorPosition);}));
   if(form=="Fake Anubis") {
    sample.Add("height_check",Try(delegate{
     uint slot=U32(actor+0x165c);
     long target=slot<=1?Ptr(VA(0x14156d710)+8*slot):0;
     return target==0?null:FakeHeightSample(state,flags,position[1],FiniteVec3(target+0x980)[1]);
    }));
   }
   actors.Add(sample);
  }
  long player=Ptr(VA(0x14156d710));
  return Obj("actors",actors,"player_position",player==0?null:FiniteVec3(player+0x980));
 }
 static void AnubisFormSelfTest() {
  var bounds=Obj("min_x",-9300f,"max_x",-3300f,"max_y",2000f,"min_z",-9000f,"max_z",-3000f);
  if(OutsideArenaClamp(new float[]{-9300f,2000f,-3000f},bounds).Length!=0||
     String.Join(",",OutsideArenaClamp(new float[]{-9301f,2001f,-2999f},bounds))!="min_x,max_y,max_z"||
     OutsideArenaClamp(new float[]{-6000f,-5000f,-6000f},bounds).Length!=0)
   throw new Exception("Incorrect Anubis arena clamp observation");
  Func<uint,uint,float,float,bool> matches=delegate(uint state,uint flags,float y,float targetY) {
   return (bool)((Dictionary<string,object>)FakeHeightSample(state,flags,y,targetY))["matches_state_5_height_conditions"];
  };
  if(!matches(6,0,950f,400f)||matches(6,0,950f,450f)||matches(6,0,7500f,400f)||
     matches(6,0,12000f,400f)||!matches(6,0,12001f,400f)||matches(6,4,950f,400f)||
     matches(5,0,950f,400f)||matches(21,0,950f,400f)||matches(22,0,950f,400f))
   throw new Exception("Incorrect native Fake Anubis height conditions");
  IntPtr value=Marshal.AllocHGlobal(4);
  try {
   long actor=value.ToInt64()-0x1634;
   string[] forms={"Fake Anubis","Compressed-space Anubis","Unknown Anubis form"};
   for(int i=0;i<forms.Length;i++) {
    Marshal.WriteInt32(value,i);
    if(AnubisForm(VA(0x140d80700),actor)!=forms[i])throw new Exception("Incorrect Anubis form");
   }
   if(AnubisForm(VA(0x140d80868),0)!="Anubis 2"||AnubisForm(VA(0x140d80330),0)!="Aumaan Anubis family")
    throw new Exception("Incorrect Anubis class");
  } finally {Marshal.FreeHGlobal(value);}
 }
 static readonly HashSet<string> AumaanCaptureStages=new HashSet<string>{ AUMAAN_CAPTURE_STAGES };
 static void RecordCombat(Process game, JavaScriptSerializer serializer,string folder) {
  var timer=Stopwatch.StartNew();
  Console.WriteLine("Recording Jehuty combat for up to 90 seconds: "+folder);
  using(var stream=new StreamWriter(Path.Combine(folder,"jehuty-combat.jsonl"))) {
   stream.AutoFlush=true;
   long nextPanelSample=0;
   while(timer.ElapsedMilliseconds<90000) {
    if(game.HasExited)break;
    long at=timer.ElapsedMilliseconds;
    object stage=Try(delegate{return System.Text.Encoding.ASCII.GetString(Read(VA(0x141535830),16)).Split((char)0)[0];});
    string stageName=stage as string;
    bool violaArena=stageName=="fr02";
    bool teleportArena=stageName=="wn01"||stageName=="vs_wn01"||stageName=="vc01"||stageName=="vs_vc01";
    var sample=Obj("elapsed_ms",at,"candidate_seed",SEED_LITERAL,"archive_sha256",ARCHIVE_LITERAL,
     "stage",stage,
     "registry_count",Try(delegate{return U16(VA(0x14153f4e4));}),"player_combat",Try(PlayerCombat),
     "viper_runtime",Try(ViperRuntime),"anubis2_runtime",teleportArena?Try(delegate{return AnubisRuntime(0x140d80868);}):null,
     "fake_anubis_runtime",teleportArena?Try(delegate{return AnubisRuntime(0x140d80700);}):null,
     "scripted_arena_clamp",teleportArena?Try(ReadArenaClamp):null,
     "viola_deletion",violaArena?Try(ViolaState):null);
    if(at>=nextPanelSample&&AumaanCaptureStages.Contains(stageName)) {
     sample.Add("aumaan_actors",Try(delegate{return AnubisRuntime(0x140d80330);}));
     sample.Add("aumaan_runtime",Try(AumaanRuntime));
     sample.Add("aumaan_panels",Try(AumaanPanels));
     nextPanelSample=at+250;
    }
    stream.WriteLine(serializer.Serialize(sample));
    if(violaArena)DrainViolaEvents(folder);
    long wait=at+50-timer.ElapsedMilliseconds;
    if(wait>0)Thread.Sleep((int)wait);
   }
  }
 }
'''
    combat = combat.replace('SEED_LITERAL', json.dumps(str(seed))).replace('ARCHIVE_LITERAL', json.dumps(archive_sha256))
    combat = combat.replace('AUMAAN_CAPTURE_STAGES', ','.join(map(json.dumps, sorted(aumaan_stages))))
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
      "anubis2_runtime",Try(delegate{return AnubisRuntime(0x140d80868);}),
      "fake_anubis_runtime",Try(delegate{return AnubisRuntime(0x140d80700);}),
      "aumaan_actors",Try(delegate{return AnubisRuntime(0x140d80330);}),
      "scripted_arena_clamp",Try(ReadArenaClamp),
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
    if source.count('     CounterSelfTest();')!=1:raise ValueError('Capture self-test boundary changed')
    source=source.replace('     CounterSelfTest();','     CounterSelfTest();\n     ArenaClampSelfTest();\n     AnubisFormSelfTest();')
    path = out/'CaptureEncounter.cs'
    path.write_text(source)
    subprocess.run([CSC,'/nologo','/platform:x64','/optimize+','/r:System.Web.Extensions.dll','/out:'+str(out/'CaptureEncounter.exe'),str(path)],check=True)
    subprocess.run([str(out/'CaptureEncounter.exe'),'--self-test'],check=True)
    (out/'Record Jehuty combat.cmd').write_text('@echo off\n"%~dp0CaptureEncounter.exe" --combat\necho Exit code: %errorlevel%\npause\n')
