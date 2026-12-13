using System;
using System.Collections.Generic;
using System.Text;

internal static class AumaanPanelGate {
    internal const long Site = 0x1477a902e;
    internal const long NativeCreate = 0x140501060;
    internal const int CaveOffset = 0x2000;
    internal const int TravelOffset = 0x1c00;
    internal const long TravelSite = 0x1491212da;
    internal static readonly byte[] TravelExpected = {0x0f,0x29,0xbd,0xe7,0xff,0xff,0xff};
    internal static readonly byte[] Expected = {0xe8, 0x2d, 0x80, 0xd5, 0xf8};
    internal static readonly string[] ForeignArenas = {
        "am01g","ba02","ba03","ca02","cs01","cy02","ef01","ef02g","fa01",
        "fr02","fr04g","vc01","wn01","vs_ba02","vs_ca02","vs_cs01",
        "vs_cy02","vs_ef01","vs_ef02","vs_vc01","vs_wn01"
    };

    // Called from Aumaan's factory before its combat state gates run. The
    // controller creates and disables linked props using native arena assets.
    internal static byte[] Build(long origin,long stage,long create,long continuation) {
        var code=new List<byte>();
        Add(code,"9c 50 4150 4152");            // save flags and scratch registers
        Add(code,"49ba"); Qword(code,stage);    // R10 = stage name
        var matches=new List<int>();
        foreach(string name in ForeignArenas) {
            byte[] encoded=new byte[8];
            Encoding.ASCII.GetBytes(name,0,name.Length,encoded,0);
            ulong mask=UInt64.MaxValue>>(8*(7-name.Length));
            Add(code,"498b02 49b8"); Qword(code,unchecked((long)mask));
            Add(code,"4c21c0 49b8"); Qword(code,BitConverter.ToInt64(encoded,0));
            Add(code,"4c39c0 0f84");           // include the null terminator in the compare
            matches.Add(code.Count);
            code.AddRange(new byte[4]);
        }
        Add(code,"415a 4158 58 9d");
        Relative(code,origin,0xe8,create);
        Relative(code,origin,0xe9,continuation);
        foreach(int offset in matches) {
            byte[] displacement=BitConverter.GetBytes(code.Count-offset-4);
            for(int i=0;i<4;i++)code[offset+i]=displacement[i];
        }
        Add(code,"415a 4158 58 9d 31c0");       // same return value as an unavailable controller
        Relative(code,origin,0xe9,continuation);
        return code.ToArray();
    }

    // Publish the final world matrix used by the model and both board contact
    // volumes. The controller retains its logical trajectory and arrival test.
    internal static byte[] BuildTravel(long origin,long stage,long controller,long boardReturn,long continuation) {
        var code=new List<byte>(TravelExpected);
        var exits=new List<int>();
        Add(code,"9c 50 4152 4153");            // flags, RAX, R10, R11
        Add(code,"48b8"); Qword(code,boardReturn);
        Add(code,"4839455f");                  // caller's return PC at RBP+0x5f
        Branch(code,"0f85",exits);
        Add(code,"49ba"); Qword(code,stage);
        Add(code,"41813a 616d3032");           // am02
        var side=new List<int>();
        Branch(code,"0f85",side);
        Add(code,"41807a04 00");
        Branch(code,"0f85",exits);
        var matched=new List<int>();
        Branch(code,"e9",matched);
        Bind(code,side);
        Add(code,"48b8"); Qword(code,BitConverter.ToInt64(Encoding.ASCII.GetBytes("vs_am02\0"),0));
        Add(code,"493902");
        Branch(code,"0f85",exits);
        Bind(code,matched);
        Add(code,"49ba"); Qword(code,controller);
        Add(code,"4d8b12 4d85d2");
        Branch(code,"0f84",exits);
        Add(code,"4981c2 a0000000");           // first of sixteen controller rows
        Add(code,"4d8d99 30ffffff");           // R11 = board object (component - 0xd0)
        Add(code,"b8 10000000");
        int loop=code.Count;
        Add(code,"4d399a e0030000");           // linked board pointer
        var found=new List<int>();
        Branch(code,"0f84",found);
        Add(code,"4981c2 a0040000 ffc8");
        Add(code,"0f85"); code.AddRange(BitConverter.GetBytes(loop-code.Count-4));
        Branch(code,"e9",exits);
        Bind(code,found);
        Add(code,"4183ba 8c040000 00");        // state 0 approaches, 1 starts the attached orbit
        Branch(code,"0f85",exits);
        // HZT minimum Y is -5600 in both arenas. X/Z and orientation stay native.
        Add(code,"c745eb 000000c6 0f287de7");  // matrix.Y = -8192, reload XMM7
        Bind(code,exits);
        Add(code,"415b 415a 58 9d");
        Relative(code,origin,0xe9,continuation);
        return code.ToArray();
    }

    static void Branch(List<byte> code,string opcode,List<int> destinations) {
        Add(code,opcode);
        destinations.Add(code.Count);
        code.AddRange(new byte[4]);
    }
    static void Bind(List<byte> code,List<int> destinations) {
        foreach(int offset in destinations) {
            byte[] displacement=BitConverter.GetBytes(code.Count-offset-4);
            for(int i=0;i<4;i++)code[offset+i]=displacement[i];
        }
    }
    static void Relative(List<byte> code,long origin,byte op,long address) {
        long displacement=address-origin-code.Count-5;
        code.Add(op);
        code.AddRange(BitConverter.GetBytes(checked((int)displacement)));
    }
    static void Qword(List<byte> code,long value) {
        code.AddRange(BitConverter.GetBytes(value));
    }
    static void Add(List<byte> code,string hex) {
        string bytes=hex.Replace(" ","");
        for(int i=0;i<bytes.Length;i+=2)code.Add(Convert.ToByte(bytes.Substring(i,2),16));
    }
}
