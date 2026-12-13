"""Add read-only Aumaan combat and panel observations to the encounter report."""


def augment(source):
    main = ' static int Main(string[] args) {'
    snapshot = '      "registry_count",'
    method = ''' static object AumaanPanelY(byte[] data, int offset) {
  float value=BitConverter.ToSingle(data,offset);
  return Single.IsNaN(value)||Single.IsInfinity(value) ? null : (object)value;
 }
 const int FirstPanel=0xa0, PanelSize=0x4a0, PanelCount=16;
 // The native controller passes these identifiers to the board constructor
 // in slot order. The constructor stores the identifier at board+0xf0.
 static readonly uint[] BoardIds={
  0xab3cd3f4,0x690d55e5,0x0b0a1dee,0x4949a5e7,0xab3ce5e8,0x873d24e9,0x2909e3ea,0x8d0961eb,
  0x2d3e64ec,0x6b3a64ed,0x690d35f5,0x0b09fdee,0x494a25a7,0xab3d4558,0x873d25d9,0x290a639a
 };
 static Dictionary<string,object> BoardStatus(byte[] data,int slot) {
  uint id=BitConverter.ToUInt32(data,0);
  var result=Obj("board_id",id,"expected_board_id",BoardIds[slot],"identity_matches",id==BoardIds[slot]);
  if(id!=BoardIds[slot])return result;
  uint flags=BitConverter.ToUInt32(data,0x700-0xf0);
  result.Add("flags",flags);result.Add("native_abort_flags",flags&0x821);
  result.Add("native_disabled_flag",(flags&0x8000)!=0);
  result.Add("model_present",BitConverter.ToInt64(data,8)!=0);
  return result;
 }
 static Dictionary<string,object> AumaanPanelRows(byte[] data) {
  var missing=new List<int>();
  var panels=new List<object>();
  for(int i=0;i<PanelCount;i++) {
   int row=FirstPanel+i*PanelSize;
   long plate=BitConverter.ToInt64(data,row+0x3e0);
   if(plate==0){missing.Add(i);continue;}
   panels.Add(Obj("slot",i,"linked_plate",Hex(plate),"travel_y",AumaanPanelY(data,row+0x424),
    "render_y",AumaanPanelY(data,row+0x74),"state",BitConverter.ToInt32(data,row+0x48c),
    "timer",BitConverter.ToInt32(data,row+0x490),"visible",BitConverter.ToUInt32(data,row+0x494)!=0));
  }
  return Obj("linked_slots",panels.Count,"unlinked_slots",missing,"panels",panels);
 }
 static void AumaanPanelSelfTest() {
  byte[] data=new byte[FirstPanel+PanelCount*PanelSize];
  int last=FirstPanel+(PanelCount-1)*PanelSize;
  BitConverter.GetBytes(1234L).CopyTo(data,last+0x3e0);
  BitConverter.GetBytes(float.NaN).CopyTo(data,last+0x424);
  var rows=AumaanPanelRows(data);
  var missing=(List<int>)rows["unlinked_slots"];
  var panel=(Dictionary<string,object>)((List<object>)rows["panels"])[0];
  if((int)rows["linked_slots"]!=1||missing.Count!=15||missing[0]!=0||missing[14]!=14||
     (int)panel["slot"]!=15||panel["travel_y"]!=null)throw new Exception("Incorrect sparse Aumaan board snapshot");
  byte[] pool=new byte[64*0x30];
  for(int i=0;i<64;i++) {
   if(i==32&&BoardModelsAllocated(pool)!=32)throw new Exception("Incorrect reduced Aumaan board pool");
   BitConverter.GetBytes((long)(i+1)).CopyTo(pool,i*0x30+0x10);
  }
  if(BoardModelsAllocated(pool)!=64)throw new Exception("Incorrect full Aumaan board pool");
  byte[] board=new byte[0x704-0xf0];
  BitConverter.GetBytes(BoardIds[15]).CopyTo(board,0);
  BitConverter.GetBytes(0x8801u).CopyTo(board,0x700-0xf0);
  var status=BoardStatus(board,15);
  if((uint)status["native_abort_flags"]!=0x801||!(bool)status["native_disabled_flag"]||
     (bool)status["model_present"]||BoardStatus(board,0).ContainsKey("flags"))
   throw new Exception("Incorrect Aumaan panel identity or flags");
 }
 static int BoardModelsAllocated(byte[] rows) {
  int count=0;
  for(int i=0;i<64;i++)if(BitConverter.ToInt64(rows,i*0x30+0x10)!=0)count++;
  return count;
 }
 static object AumaanBoardPool() {
  long slot=VA(0x14154b008);
  long pool=Ptr(slot);
  if(pool==0)return Obj("present",false);
  long owner=Ptr(pool);
  if(owner!=pool-0x80||Ptr(owner)!=VA(0x140d80280))return Obj("present",true,"layout_matches",false);
  // The native factory clears 64 slots, then attempts either 32 or 64
  // model allocations. It publishes this pool only after successful setup.
  int allocated=BoardModelsAllocated(Read(pool+0x10,64*0x30));
  if(Ptr(slot)!=pool)return Obj("pool_changed",true);
  return Obj("present",true,"layout_matches",true,"allocated_models",allocated);
 }
 static object AumaanPanels() {
  object boardPool=Try(AumaanBoardPool);
  long controllerSlot=VA(0x14154a7c8);
  long controller=Ptr(controllerSlot);
  if(controller==0)return Obj("controller_present",false,"board_model_pool",boardPool);
  long owner=Ptr(controller);
  if(owner!=controller-0x80||Ptr(owner)!=VA(0x140d80578))
   return Obj("controller_present",true,"layout_matches",false,"board_model_pool",boardPool);
  byte[] data=Read(controller,FirstPanel+PanelCount*PanelSize);
  long target=BitConverter.ToInt64(data,0x90);
  object targetY=target==0 ? null : Try(delegate{return AumaanPanelY(Read(target+0x30,16),4);});
  var rows=AumaanPanelRows(data);
  foreach(Dictionary<string,object> panel in (List<object>)rows["panels"]) {
   int index=(int)panel["slot"];
   int offset=FirstPanel+index*PanelSize;
   long board=BitConverter.ToInt64(data,offset+0x3e0);
   panel.Add("board_status",Try(delegate{
    // The absorb routine checks these flags before advancing the slot.
    return BoardStatus(Read(board+0xf0,0x704-0xf0),index);
   }));
  }
  rows.Add("board_model_pool",boardPool);
  rows.Add("controller_present",true);rows.Add("layout_matches",true);
  rows.Add("target_present",target!=0);rows.Add("target_y",targetY);
  rows.Add("heal_tally",U32(VA(0x14154b248)));rows.Add("completed_panels",U32(VA(0x14154b24c)));
  if(Ptr(controllerSlot)!=controller)return Obj("controller_changed",true);
  return rows;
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
    test='     CounterSelfTest();'
    if source.count(test)!=1:raise ValueError('Aumaan panel self-test boundary changed')
    return source.replace(main, method+main).replace(snapshot, fields+snapshot).replace(test,test+'\n     AumaanPanelSelfTest();')
