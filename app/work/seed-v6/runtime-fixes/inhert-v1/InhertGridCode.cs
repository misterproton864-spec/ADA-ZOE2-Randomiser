using System;
using System.Collections.Generic;

internal static class InhertGridCode {
    internal const long Site = 0x146c4271e;
    internal const long NativeMidpoint = 0x140407f50;
    internal const int CaveOffset = 0x2000;
    internal static readonly byte[] Expected = {0xe8, 0x2d, 0x58, 0x7c, 0xf9};

    // The native D1 parser has just set both bounds and left RCX pointing to
    // Inhert. Preserve the four-lane midpoint calculation and the parser's
    // registers. Only generated foreign phase-one spawns supply D1.
    internal static byte[] Build(long origin, long midpoint, long continuation) {
        var code = new List<byte>();
        RelativeBranch(code, origin, 0xe8, midpoint);
        Emit(code, "9c 50 4883ec40");                    // save flags, RAX and XMM3/4
        Emit(code, "0f111c24 0f11642410");
        Emit(code, "0f2899c0140000 0f5c99b0140000");    // span = upper - lower
        Emit(code, "b80000003e 660f6ee0 0fc6e400 0f59dc"); // span * 0.125
        Emit(code, "f30f5bdb 0f115c2420");              // signed integer steps

        var invalid = new List<int>();
        for(int axis=0;axis<3;axis++) {
            code.AddRange(new byte[] {0x8b,0x44,0x24,(byte)(0x20+4*axis)});
            Emit(code, "83f801"); Branch(code,0x8c,invalid); // step < 1
            Emit(code, "3d00200000"); Branch(code,0x8f,invalid); // step > 8192
        }
        Emit(code, "0f5be3 0f58a1b0140000 0f11642430");  // origin = lower + step
        for(int axis=0;axis<3;axis++) {
            CopyLane(code,(byte)(0x20+axis*4),0x141c+axis*4);
            CopyLane(code,(byte)(0x30+axis*4),0x1410+axis*4);
        }
        foreach(int offset in invalid) {
            var relative=BitConverter.GetBytes(code.Count-(offset+4));
            for(int i=0;i<4;i++)code[offset+i]=relative[i];
        }
        Emit(code, "0f101c24 0f10642410 4883c440 58 9d");
        RelativeBranch(code, origin, 0xe9, continuation);
        return code.ToArray();
    }

    static void CopyLane(List<byte> code,byte source,int field) {
        code.AddRange(new byte[] {0x8b,0x44,0x24,source,0x89,0x81});
        code.AddRange(BitConverter.GetBytes(field));
    }

    static void Branch(List<byte> code,byte condition,List<int> placeholders) {
        code.AddRange(new byte[] {0x0f,condition});
        placeholders.Add(code.Count);
        code.AddRange(new byte[4]);
    }

    static void RelativeBranch(List<byte> code,long origin,byte opcode,long target) {
        long displacement=target-(origin+code.Count+5);
        code.Add(opcode);
        code.AddRange(BitConverter.GetBytes(checked((int)displacement)));
    }

    static void Emit(List<byte> code,string hex) {
        string bytes=hex.Replace(" ","");
        for(int i=0;i<bytes.Length;i+=2)code.Add(Convert.ToByte(bytes.Substring(i,2),16));
    }
}
