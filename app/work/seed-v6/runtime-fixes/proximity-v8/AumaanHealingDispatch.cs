using System;
using System.Collections.Generic;

// Redirect known healing states before the native dispatcher installs their
// entry/update callbacks. Leave its special-state override path untouched.
internal static class AumaanHealingDispatch {
    internal const long Site = 0x144d947da;
    internal const long Vtable = 0x140d80330;
    internal const int CaveOffset = 0x3400;
    internal static readonly byte[] Expected = {0x8b,0x83,0xa4,0x12,0,0};

    internal static byte[] Build(long origin, long vtable, long continuation) {
        var code = new List<byte>(Expected);  // EAX = pending state, RBX = actor
        var bypass = new List<int>();
        code.AddRange(new byte[]{0x9c,0x41,0x53}); // preserve flags and R11
        code.AddRange(new byte[]{0x83,0xf8,20,0x74,14,0x83,0xf8,21,0x74,9,0x83,0xf8,24});
        Branch(code,0x85,bypass);
        code.AddRange(new byte[]{0x49,0xbb});
        code.AddRange(BitConverter.GetBytes(vtable));
        code.AddRange(new byte[]{0x4c,0x39,0x1b}); // require the Aumaan class
        Branch(code,0x85,bypass);
        code.AddRange(new byte[]{0x80,0xbb,0x9b,0,0,0,10});
        Branch(code,0x85,bypass);
        code.AddRange(new byte[]{0x83,0xbb,0x20,0x0c,0,0,0}); // living actor
        Branch(code,0x8e,bypass);
        code.AddRange(new byte[]{0x83,0xbb,0xf8,0x14,0,0,0}); // leave scripted actors alone
        Branch(code,0x85,bypass);
        code.AddRange(new byte[]{0x83,0xbb,0x08,0x0c,0,0,2}); // state 2 must exist
        Branch(code,0x86,bypass);
        code.AddRange(new byte[]{0xb8,2,0,0,0,0x89,0x83,0xa4,0x12,0,0});
        foreach(int offset in bypass) {
            byte[] displacement = BitConverter.GetBytes(code.Count-offset-4);
            for(int i=0;i<4;i++) code[offset+i]=displacement[i];
        }
        code.AddRange(new byte[]{0x41,0x5b,0x9d,0xe9});
        code.AddRange(BitConverter.GetBytes(checked((int)(continuation-origin-code.Count-4))));
        return code.ToArray();
    }

    static void Branch(List<byte> code, byte condition, List<int> destinations) {
        code.Add(0x0f);
        code.Add(condition);
        destinations.Add(code.Count);
        code.AddRange(new byte[4]);
    }
}
