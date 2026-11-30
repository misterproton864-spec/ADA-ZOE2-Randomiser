"""Add read-only Aumaan combat and panel observations to the encounter report."""


def augment(source):
    main = ' static int Main(string[] args) {'
    snapshot = '      "registry_count",'
    method = ''' static object AumaanPanelY(byte[] data, int offset) {
  float value=BitConverter.ToSingle(data,offset);
  return Single.IsNaN(value)||Single.IsInfinity(value) ? null : (object)value;
 }
 static object AumaanPanels() {
  const int FirstPanel=0xa0, PanelSize=0x4a0, PanelCount=16;
  long controllerSlot=VA(0x14154a7c8);
  long controller=Ptr(controllerSlot);
  if(controller==0)return Obj("controller_present",false);
  long owner=Ptr(controller);
  if(owner!=controller-0x80||Ptr(owner)!=VA(0x140d80578))
   return Obj("controller_present",true,"layout_matches",false);
  byte[] data=Read(controller,FirstPanel+PanelCount*PanelSize);
  long target=BitConverter.ToInt64(data,0x90);
  object targetY=target==0 ? null : Try(delegate{return AumaanPanelY(Read(target+0x30,16),4);});
  var panels=new List<object>();
  for(int i=0;i<PanelCount;i++) {
   int row=FirstPanel+i*PanelSize;
   long plate=BitConverter.ToInt64(data,row+0x3e0);
   if(plate==0)continue;
   panels.Add(Obj("slot",i,"linked_plate",Hex(plate),"travel_y",AumaanPanelY(data,row+0x424),
    "render_y",AumaanPanelY(data,row+0x74),"state",BitConverter.ToInt32(data,row+0x48c),
    "timer",BitConverter.ToInt32(data,row+0x490),"visible",BitConverter.ToUInt32(data,row+0x494)!=0));
  }
  if(Ptr(controllerSlot)!=controller)return Obj("controller_changed",true);
  return Obj("controller_present",true,"layout_matches",true,"target_y",targetY,
   "heal_tally",U32(VA(0x14154b248)),"completed_panels",U32(VA(0x14154b24c)),"panels",panels);
 }
 static object AumaanRuntime() {
  long entry=VA(0x1404f4c90);
  byte[] redirect=Read(entry,5);
  if(redirect[0]!=0xe9)return Obj("status","not attached");
  long cave=entry+5+BitConverter.ToInt32(redirect,1);
  if(cave<image+0x20000000||cave>image+0x60000000)return Obj("status","native update");
  byte[] config=Read(cave+0x8000,288);
  if(BitConverter.ToInt64(config,16)!=VA(0x140d80330)||BitConverter.ToInt64(config,40)!=VA(0x14016d6d0))
   return Obj("status","different helper");
  return Obj("status","attached","variant","Aumaan Anubis",
    "last_arena",System.Text.Encoding.ASCII.GetString(config,64,8).Split((char)0)[0],
    "spawns",BitConverter.ToUInt32(config,48),"heal_entries_blocked",BitConverter.ToUInt32(config,52),
    "shared_motion_entries_blocked",BitConverter.ToUInt32(config,88),"last_blocked_state",BitConverter.ToUInt32(config,92),
    "returns_to_player",BitConverter.ToUInt32(config,56),"blocked_return_destinations",BitConverter.ToUInt32(config,60),
    "actor_id",BitConverter.ToUInt32(config,72),"state",BitConverter.ToUInt32(config,76),
    "pending_state",BitConverter.ToUInt32(config,80),"motion",BitConverter.ToUInt32(config,84));
 }
'''
    if source.count(main) != 1 or source.count(snapshot) != 1:
        raise ValueError('Aumaan capture recorder boundaries changed')
    fields = '      "aumaan_runtime",Try(AumaanRuntime),\n      "aumaan_panels",Try(AumaanPanels),\n'
    return source.replace(main, method+main).replace(snapshot, fields+snapshot)
