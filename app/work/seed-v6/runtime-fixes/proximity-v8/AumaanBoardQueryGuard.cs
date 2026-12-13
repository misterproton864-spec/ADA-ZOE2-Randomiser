using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

// Crash 11952: Aumaan board debris -> nearest-object query dereferences
// arena manager 0x14156d5c8 when it is absent in the fr02 host.
// Guard this call only; retain native query behaviour when the manager exists.
internal static class AumaanBoardQueryGuard {
    internal const long Site = 0x1476c24c0;
    internal const long Query = 0x1406e7dd0;
    internal const long Manager = 0x14156d5c8;
    internal const int CaveOffset = 0x3000;
    internal static readonly byte[] Expected = {0xe8,0x0b,0x59,0x02,0xf9};

    internal static byte[] Build(long origin,long manager,long query,long continuation) {
        var b=new List<byte>();
        b.AddRange(new byte[]{0x9c,0x41,0x53,0x49,0xbb}); // flags, R11; manager slot
        b.AddRange(BitConverter.GetBytes(manager));
        b.AddRange(new byte[]{0x49,0x83,0x3b,0x00,0x0f,0x84});
        int missing=b.Count;b.AddRange(new byte[4]);
        b.AddRange(new byte[]{0x41,0x5b,0x9d});
        Relative(b,origin,0xe8,query);
        Relative(b,origin,0xe9,continuation);
        byte[] displacement=BitConverter.GetBytes(b.Count-missing-4);
        for(int i=0;i<4;i++)b[missing+i]=displacement[i];
        b.AddRange(new byte[]{0x41,0x5b,0x9d,0x31,0xc0}); // no result: caller exits before using output
        Relative(b,origin,0xe9,continuation);
        return b.ToArray();
    }
    static void Relative(List<byte> b,long origin,byte op,long target) {
        long delta=target-origin-b.Count-5;
        b.Add(op);b.AddRange(BitConverter.GetBytes(checked((int)delta)));
    }

    [DllImport("kernel32.dll",SetLastError=true)] static extern IntPtr VirtualAlloc(IntPtr address,UIntPtr size,uint type,uint protection);
    [DllImport("kernel32.dll")] static extern bool VirtualFree(IntPtr address,UIntPtr size,uint type);
    [UnmanagedFunctionPointer(CallingConvention.Winapi)] delegate int Probe();
    internal static void SelfTest() {
        IntPtr memory=VirtualAlloc(IntPtr.Zero,(UIntPtr)4096,0x3000,0x40);
        if(memory==IntPtr.Zero)throw new Exception("Cannot allocate self-process guard test");
        try {
            long address=memory.ToInt64();
            // A normal function entry has RSP%16==8; reserve 40 bytes to
            // reproduce the original call site's alignment and shadow space.
            byte[] entry={0x48,0x83,0xec,0x28,0xe9,0x17,0,0,0};
            Marshal.Copy(entry,0,memory,entry.Length);
            byte[] code=Build(address+32,address+512,address+256,address+384);
            Marshal.Copy(code,0,new IntPtr(address+32),code.Length);
            byte[] native={0xb8,7,0,0,0,0xc3};
            Marshal.Copy(native,0,new IntPtr(address+256),native.Length);
            byte[] exit={0x48,0x83,0xc4,0x28,0xc3};
            Marshal.Copy(exit,0,new IntPtr(address+384),exit.Length);
            var probe=(Probe)Marshal.GetDelegateForFunctionPointer(memory,typeof(Probe));
            Marshal.WriteInt64(new IntPtr(address+512),0);
            if(probe()!=0)throw new Exception("Missing manager did not return no result");
            Marshal.WriteInt64(new IntPtr(address+512),1);
            if(probe()!=7)throw new Exception("Present manager did not call native query");
            foreach(long image in new long[]{0x140000000,0x180000000,0x7ff600000000})
                foreach(long offset in new long[]{0x20000000,0x20010000,0x60000000})
                    Build(image+offset+CaveOffset,image+Manager-0x140000000,image+Query-0x140000000,image+Site-0x140000000+Expected.Length);
            Console.WriteLine("PASS Aumaan query guard: missing manager exits, present manager calls native query; relocated at nine addresses; self-process only.");
        } finally {VirtualFree(memory,UIntPtr.Zero,0x8000);}
    }
}
