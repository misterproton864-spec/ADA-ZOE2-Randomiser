"""Use a local .NET worker for large ZOE2 archive streams."""
from contextlib import contextmanager
import secrets
import struct
import subprocess

import portable_paths
from zoe2_archive import bulk_xor

WORKER = r"""
using System;
using System.IO;

internal static class ArchiveXor {
    private static unsafe int Main() {
        using (var input = Console.OpenStandardInput())
        using (var output = Console.OpenStandardOutput())
        using (var header = new BinaryReader(input)) {
            byte[] buffer = new byte[1024 * 1024];
            while (true) {
                int length;
                try { length = header.ReadInt32(); }
                catch (EndOfStreamException) { return 0; }

                uint key = header.ReadUInt32();
                uint increment = header.ReadUInt32();
                if (length <= 0 || (length & 3) != 0) return 2;

                while (length > 0) {
                    int count = Math.Min(buffer.Length, length);
                    int received = 0;
                    while (received < count) {
                        int bytes = input.Read(buffer, received, count - received);
                        if (bytes == 0) return 3;
                        received += bytes;
                    }
                    fixed (byte* data = buffer) {
                        uint* words = (uint*)data;
                        for (int index = 0; index < count / 4; index++) {
                            words[index] ^= key;
                            key = unchecked(key * 0x02e90eddU + increment);
                        }
                    }
                    output.Write(buffer, 0, count);
                    output.Flush();
                    length -= count;
                }
            }
        }
    }
}
"""


@contextmanager
def accelerate_archive():
    nonce = secrets.token_hex(12)
    source = portable_paths.STATE / f'archive-codec-{nonce}.cs'
    executable = source.with_suffix('.exe')
    try:
        with source.open('x', encoding='utf-8') as handle:
            handle.write(WORKER)
        try:
            flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
            subprocess.run(
                [portable_paths.compiler(), '/nologo', '/platform:x64', '/optimize+',
                 '/unsafe', '/out:' + str(executable), str(source)],
                check=True, capture_output=True, creationflags=flags,
            )
            worker = subprocess.Popen(
                [str(executable)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                creationflags=flags,
            )
        except (OSError, subprocess.CalledProcessError):
            print('Archive accelerator unavailable. Using the Python codec.', flush=True)
            yield
            return

        def transform(data, key, increment):
            worker.stdin.write(struct.pack('<III', len(data), key & 0xffffffff,
                                           increment & 0xffffffff))
            # Worker writes each block before reading the next. Alternate pipe
            # reads and writes to avoid blocking even for the largest entries.
            result = bytearray(len(data))
            with memoryview(data) as original, memoryview(result) as decoded:
                for start in range(0, len(data), 1024 * 1024):
                    end = min(start + 1024 * 1024, len(data))
                    worker.stdin.write(original[start:end])
                    worker.stdin.flush()
                    if worker.stdout.readinto(decoded[start:end]) != end - start:
                        raise OSError('Archive codec ended before returning the complete block')
            return bytes(result)

        token = bulk_xor.set(transform)
        try:
            yield
        finally:
            bulk_xor.reset(token)
            with worker:
                worker.stdin.close()

    finally:
        source.unlink(missing_ok=True)
        executable.unlink(missing_ok=True)
