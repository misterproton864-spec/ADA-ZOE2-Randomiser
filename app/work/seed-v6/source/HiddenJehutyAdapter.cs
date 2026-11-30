using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;

internal static class HiddenJehutyAdapter
{
    private const long ImageBase = 0x140000000L;
    private const string ExpectedExecutable = "PINNED_EXE_HASH";

    private sealed class Site
    {
        internal readonly long Address;
        internal readonly byte[] Original, Replacement;
        internal Site(long address, byte[] original, byte[] replacement)
        {
            Address = address;
            Original = original;
            Replacement = replacement;
        }
    }

    private sealed class Frame
    {
        internal readonly string Stage;
        internal readonly long Model;
        internal readonly ulong Flags;
        internal Frame(string stage, long model, ulong flags) { Stage = stage; Model = model; Flags = flags; }
    }

    private static readonly Frame[] Frames = { /* SeedFrames */ };
    private const long StageName = 0x141535830L;
    private const long ModelSite = 0x149d23659L;
    private const long FlagsSite = 0x149d23787L;
    private const long RangedDecisionSite = 0x149cf3983L;
    private const long WaitForAttack = 0x149cf3e1dL;
    private static readonly byte[] OriginalModel = { 0x4c,0x8d,0x0d,0x88,0x45,0x02,0xf7 };
    private static readonly byte[] OriginalFlags = { 0x48,0xb8,0,0,0,0,0,0,0,0x24 };
    private static readonly byte[] OriginalRangedDecision = { 0x83,0xf8,0x0c,0x0f,0x8e,0x91,0x04,0,0 };

    private static byte[] Selector(long image, long stageAddress, long resume, bool model)
    {
        // Preserve flags and R11. The original instructions write only R9 or RAX.
        var code = new List<byte> { 0x9c, 0x41, 0x53, 0x49, 0xbb };
        code.AddRange(BitConverter.GetBytes(stageAddress));
        var exits = new List<int>();
        foreach (Frame frame in Frames)
        {
            byte[] name = Encoding.ASCII.GetBytes(frame.Stage + "\0");
            var misses = new List<int>();
            for (byte i = 0; i < name.Length; i++)
            {
                code.AddRange(new byte[] { 0x41, 0x80, 0x7b, i, name[i], 0x75 });
                misses.Add(code.Count);
                code.Add(0);
            }
            LoadChoice(code, model, image, frame.Model, frame.Flags);
            code.Add(0xe9);
            exits.Add(code.Count);
            code.AddRange(new byte[4]);
            foreach (int miss in misses) code[miss] = checked((byte)(code.Count - miss - 1));
        }
        LoadChoice(code, model, image, 0x140d47be8L, 0x2400000000000000UL);
        int restore = code.Count;
        code.AddRange(new byte[] { 0x41, 0x5b, 0x9d, 0xff, 0x25, 0, 0, 0, 0 });
        code.AddRange(BitConverter.GetBytes(resume));
        byte[] result = code.ToArray();
        foreach (int exit in exits)
            Buffer.BlockCopy(BitConverter.GetBytes(restore - exit - 4), 0, result, exit, 4);
        return result;
    }

    private static void LoadChoice(List<byte> code, bool model, long image, long modelAddress, ulong flags)
    {
        code.AddRange(model ? new byte[] { 0x49, 0xb9 } : new byte[] { 0x48, 0xb8 });
        code.AddRange(model ? BitConverter.GetBytes(image + modelAddress - ImageBase) : BitConverter.GetBytes(flags));
    }

    private static byte[] RangedDecision(long stage, long attack, long wait)
    {
        // EAX already contains the native roll. This branch runs only after
        // the CPU has checked its target, range and current attack state.
        var code = new List<byte> { 0x41, 0x53, 0x49, 0xbb };
        code.AddRange(BitConverter.GetBytes(stage));
        var matches = new List<int>();
        foreach (Frame frame in Frames)
        {
            byte[] name = Encoding.ASCII.GetBytes(frame.Stage + "\0");
            var misses = new List<int>();
            for (byte i = 0; i < name.Length; i++)
            {
                code.AddRange(new byte[] { 0x41, 0x80, 0x7b, i, name[i], 0x75 });
                misses.Add(code.Count);
                code.Add(0);
            }
            code.Add(0xe9);
            matches.Add(code.Count);
            code.AddRange(new byte[4]);
            foreach (int miss in misses) code[miss] = checked((byte)(code.Count - miss - 1));
        }
        code.AddRange(new byte[] { 0x41, 0x5b, 0x83, 0xf8, 0x0c, 0xeb, 5 });
        int tuned = code.Count;
        code.AddRange(new byte[] { 0x41, 0x5b, 0x83, 0xf8, 8 });
        code.AddRange(new byte[] { 0x7e, 14, 0xff, 0x25, 0, 0, 0, 0 });
        code.AddRange(BitConverter.GetBytes(attack));
        code.AddRange(new byte[] { 0xff, 0x25, 0, 0, 0, 0 });
        code.AddRange(BitConverter.GetBytes(wait));
        byte[] result = code.ToArray();
        foreach (int match in matches)
            Buffer.BlockCopy(BitConverter.GetBytes(tuned - match - 4), 0, result, match, 4);
        return result;
    }

    private static Site Redirect(long image, long address, byte[] original, long cave)
    {
        byte[] bytes = Enumerable.Repeat((byte)0x90, original.Length).ToArray();
        bytes[0] = 0xe9;
        Buffer.BlockCopy(BitConverter.GetBytes(checked((int)(cave - (image + address - ImageBase) - 5))),
                         0, bytes, 1, 4);
        return new Site(address, original, bytes);
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
    [DllImport("kernel32.dll")]
    private static extern bool CloseHandle(IntPtr handle);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool ReadProcessMemory(IntPtr handle, IntPtr address, byte[] data, IntPtr size, out IntPtr count);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool WriteProcessMemory(IntPtr handle, IntPtr address, byte[] data, IntPtr size, out IntPtr count);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool VirtualProtectEx(IntPtr handle, IntPtr address, IntPtr size, uint protection, out uint previous);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool FlushInstructionCache(IntPtr handle, IntPtr address, IntPtr size);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr VirtualAllocEx(IntPtr handle, IntPtr address, IntPtr size, uint type, uint protection);
    [DllImport("kernel32.dll")]
    private static extern bool VirtualFreeEx(IntPtr handle, IntPtr address, IntPtr size, uint type);
    [DllImport("kernel32.dll")]
    private static extern IntPtr GetCurrentProcess();

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate ulong Selection();

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException(message);
    }

    private static void Apply(Site[] sites, Func<long, int, byte[]> read, Action<long, byte[]> write)
    {
        bool alreadyApplied = sites.All(site => read(site.Address, site.Original.Length).SequenceEqual(site.Replacement));
        if (alreadyApplied) return;
        foreach (Site site in sites)
            Require(read(site.Address, site.Original.Length).SequenceEqual(site.Original), "Hidden Jehuty factory bytes differ");
        var attempted = new Stack<Site>();
        try
        {
            foreach (Site site in sites)
            {
                attempted.Push(site);
                write(site.Address, site.Replacement);
                Require(read(site.Address, site.Original.Length).SequenceEqual(site.Replacement), "Hidden Jehuty write did not verify");
            }
        }
        catch (Exception error)
        {
            var failed = new List<Exception>();
            while (attempted.Count > 0)
            {
                Site site = attempted.Pop();
                try { write(site.Address, site.Original); }
                catch (Exception rollbackError) { failed.Add(rollbackError); }
            }
            if (failed.Count > 0)
            {
                failed.Insert(0, error);
                throw new AggregateException("Hidden Jehuty rollback failed. Restart the game.", failed);
            }
            throw;
        }
    }

    private static void Attach(int pid)
    {
        using (Process process = Process.GetProcessById(pid))
        {
            Require(process.ProcessName.Equals("Zoe2Mars", StringComparison.OrdinalIgnoreCase), "Unsupported game process");
            string hash;
            using (SHA256 sha = SHA256.Create())
            using (Stream executable = File.OpenRead(process.MainModule.FileName))
                hash = BitConverter.ToString(sha.ComputeHash(executable)).Replace("-", "").ToLowerInvariant();
            Require(hash == ExpectedExecutable, "Unsupported game executable");
            long image = process.MainModule.BaseAddress.ToInt64();
            IntPtr handle = OpenProcess(0x438, false, pid);
            Require(handle != IntPtr.Zero, "Could not open game process");
            try
            {
                Func<long, int, byte[]> read = (address, size) =>
                {
                    byte[] bytes = new byte[size];
                    IntPtr count;
                    Require(ReadProcessMemory(handle, new IntPtr(image + address - ImageBase), bytes,
                                              new IntPtr(size), out count) && count.ToInt64() == size,
                            "Could not read hidden Jehuty factory");
                    return bytes;
                };
                string stage = Encoding.ASCII.GetString(read(0x141535830L, 9)).Split('\0')[0];
                Require(stage == "ntitle" || stage == "title" || stage.Length == 0,
                        "Attach the hidden Jehuty variant from the main menu");
                Require(read(ModelSite, OriginalModel.Length).SequenceEqual(OriginalModel) &&
                        read(FlagsSite, OriginalFlags.Length).SequenceEqual(OriginalFlags),
                        "Jehuty adapter already active or factory changed. Restart the game.");
                IntPtr allocation = IntPtr.Zero;
                for (long delta = 0x20000000; allocation == IntPtr.Zero && delta < 0x60000000; delta += 0x100000)
                    allocation = VirtualAllocEx(handle, new IntPtr(image + delta), new IntPtr(0x3000), 0x3000, 0x20);
                Require(allocation != IntPtr.Zero, "Could not allocate Jehuty selector");
                long cave = allocation.ToInt64();
                Action<long, byte[]> write = (address, value) =>
                {
                    IntPtr target = new IntPtr(image + address - ImageBase);
                    IntPtr size = new IntPtr(value.Length);
                    uint protection;
                    Require(VirtualProtectEx(handle, target, size, 0x40, out protection), "Could not protect factory edit");
                    try
                    {
                        IntPtr count;
                        Require(WriteProcessMemory(handle, target, value, size, out count) &&
                                count == size && FlushInstructionCache(handle, target, size),
                                "Could not write hidden Jehuty factory");
                    }
                    finally
                    {
                        uint ignored;
                        Require(VirtualProtectEx(handle, target, size, protection, out ignored), "Could not restore protection");
                    }
                };
                byte[] modelCode = Selector(image, image + StageName - ImageBase,
                    image + ModelSite - ImageBase + OriginalModel.Length, true);
                byte[] flagCode = Selector(image, image + StageName - ImageBase,
                    image + FlagsSite - ImageBase + OriginalFlags.Length, false);
                byte[] decision = RangedDecision(image + StageName - ImageBase,
                    image + RangedDecisionSite - ImageBase + OriginalRangedDecision.Length,
                    image + WaitForAttack - ImageBase);
                Require(modelCode.Length <= 0x1000 && flagCode.Length <= 0x1000 && decision.Length <= 0x1000,
                        "Jehuty selector exceeds allocation");
                write(cave - image + ImageBase, modelCode);
                write(cave + 0x1000 - image + ImageBase, flagCode);
                write(cave + 0x2000 - image + ImageBase, decision);
                Apply(new Site[] { Redirect(image, ModelSite, OriginalModel, cave),
                                   Redirect(image, FlagsSite, OriginalFlags, cave + 0x1000),
                                   Redirect(image, RangedDecisionSite, OriginalRangedDecision, cave + 0x2000) },
                      read, write);
            }
            finally { CloseHandle(handle); }
        }
    }

    private static void SelfTest()
    {
        Require(Frames.Length > 0, "No Jehuty frames assigned");
        var sites = new Site[] { Redirect(ImageBase, ModelSite, OriginalModel, ImageBase + 0x20000000),
                                 Redirect(ImageBase, FlagsSite, OriginalFlags, ImageBase + 0x20001000),
                                 Redirect(ImageBase, RangedDecisionSite, OriginalRangedDecision, ImageBase + 0x20002000) };
        var memory = sites.ToDictionary(site => site.Address, site => site.Original);
        Func<long, int, byte[]> read = (address, size) => memory[address];
        Action<long, byte[]> write = (address, bytes) => memory[address] = bytes;
        Site last = sites[sites.Length - 1];
        memory[last.Address] = new byte[last.Original.Length];
        bool rejected = false;
        try { Apply(sites, read, (address, bytes) => { throw new IOException("Unexpected write"); }); }
        catch (InvalidOperationException) { rejected = true; }
        Require(rejected, "Changed factory was accepted");
        memory[last.Address] = last.Original;
        int attempts = 0;
        try
        {
            Apply(sites, read, (address, bytes) =>
            {
                write(address, bytes);
                if (++attempts == 2) throw new IOException("Injected write failure");
            });
            throw new InvalidOperationException("Expected write failure");
        }
        catch (IOException)
        {
            Require(sites.All(site => memory[site.Address].SequenceEqual(site.Original)), "Hidden Jehuty rollback failed");
        }
        Apply(sites, read, write);
        Require(sites.All(site => memory[site.Address].SequenceEqual(site.Replacement)), "Hidden Jehuty edit failed");
        Apply(sites, read, (address, bytes) => { throw new InvalidOperationException("Redundant edit"); });
        TestSelector(true);
        TestSelector(false);
        TestRangedDecision();
    }

    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    private delegate int AttackChoice(int roll);

    private static void TestRangedDecision()
    {
        IntPtr process = GetCurrentProcess();
        IntPtr memory = VirtualAllocEx(process, IntPtr.Zero, new IntPtr(0x2000), 0x3000, 0x40);
        Require(memory != IntPtr.Zero, "Could not allocate ranged decision test");
        try
        {
            long address = memory.ToInt64();
            var code = new List<byte> { 0x89, 0xc8 }; // mov eax, ecx
            code.AddRange(RangedDecision(address + 0x1000, address + 0x1100, address + 0x1110));
            Marshal.Copy(code.ToArray(), 0, memory, code.Count);
            Marshal.Copy(new byte[] { 0xb8, 1, 0, 0, 0, 0xc3 }, 0, new IntPtr(address + 0x1100), 6);
            Marshal.Copy(new byte[] { 0x31, 0xc0, 0xc3 }, 0, new IntPtr(address + 0x1110), 3);
            Require(FlushInstructionCache(process, memory, new IntPtr(0x2000)), "Could not flush decision test");
            var choose = (AttackChoice)Marshal.GetDelegateForFunctionPointer(memory, typeof(AttackChoice));
            foreach (string stage in Frames.Select(frame => frame.Stage).Concat(new[] { "untested" }))
            {
                byte[] name = Encoding.ASCII.GetBytes(stage + "\0");
                Marshal.Copy(name, 0, new IntPtr(address + 0x1000), name.Length);
                for (int roll = -31; roll <= 31; roll++)
                    Require(choose(roll) == (roll > (stage == "untested" ? 12 : 8) ? 1 : 0),
                            "Incorrect ranged action choice");
            }
        }
        finally { VirtualFreeEx(process, memory, IntPtr.Zero, 0x8000); }
    }

    private static void TestSelector(bool model)
    {
        IntPtr process = GetCurrentProcess();
        IntPtr memory = VirtualAllocEx(process, IntPtr.Zero, new IntPtr(0x2000), 0x3000, 0x40);
        Require(memory != IntPtr.Zero, "Could not allocate selector test");
        try
        {
            long address = memory.ToInt64();
            long image = 0x180000000L;
            var stage = new IntPtr(address + 0x1100);
            var resume = new IntPtr(address + 0x1000);
            byte[] finish = model ? new byte[] { 0x4c, 0x89, 0xc8, 0xc3 } : new byte[] { 0xc3 };
            Marshal.Copy(finish, 0, resume, finish.Length);
            byte[] code = Selector(image, stage.ToInt64(), resume.ToInt64(), model);
            Marshal.Copy(code, 0, memory, code.Length);
            Require(FlushInstructionCache(process, memory, new IntPtr(0x2000)), "Could not flush selector test");
            var select = (Selection)Marshal.GetDelegateForFunctionPointer(memory, typeof(Selection));
            foreach (Frame frame in Frames)
            {
                byte[] name = Encoding.ASCII.GetBytes(frame.Stage + "\0");
                Marshal.Copy(name, 0, stage, name.Length);
                Require(select() == (model ? (ulong)(image + frame.Model - ImageBase) : frame.Flags), "Incorrect arena frame");
            }
            byte[] other = Encoding.ASCII.GetBytes("untested\0");
            Marshal.Copy(other, 0, stage, other.Length);
            Require(select() == (model ? (ulong)(image + 0x140d47be8L - ImageBase) : 0x2400000000000000UL),
                    "Unassigned arena did not use the original frame");
        }
        finally { VirtualFreeEx(process, memory, IntPtr.Zero, 0x8000); }
    }

    public static int Main(string[] args)
    {
        try
        {
            if (args.Length == 1 && args[0] == "--self-test") SelfTest();
            else if (args.Length == 2 && args[0] == "--attach-menu") Attach(int.Parse(args[1]));
            else throw new ArgumentException("Expected the main menu game process");
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine(error);
            return 1;
        }
    }
}
