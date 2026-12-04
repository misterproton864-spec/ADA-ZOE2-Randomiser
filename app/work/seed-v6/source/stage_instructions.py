"""Read a generated stage archive as ranges from Steam and the seed payload."""
from bisect import bisect_right
import io
import json
from pathlib import Path
from types import SimpleNamespace

INDEX = 'compact/stage-ranges.json'
PAYLOAD = 'compact/stage-changes.bin'


def write(original, blocks, package):
    from archive_tools import archive_layout

    package = Path(package)
    (package/'compact').mkdir(exist_ok=True)
    header, stages = archive_layout(original, blocks)
    ranges = [[1, 0, len(header)]]
    with (package/PAYLOAD).open('xb') as payload:
        payload.write(header)
        for stage, original_offset, original_size in stages:
            if stage in blocks:
                body = blocks[stage]
                ranges.append([1, payload.tell(), len(body)])
                payload.write(body)
            else:
                ranges.append([0, original_offset, original_size])
    (package/INDEX).write_text(json.dumps(ranges, separators=(',', ':')), encoding='ascii')


class StageInstructions:
    name = 'STAGE.DAT'

    def __init__(self, package, original):
        self.paths = (Path(original), package/PAYLOAD)
        limits = tuple(path.stat().st_size for path in self.paths)
        self.ranges = json.loads((package/INDEX).read_text(encoding='ascii'))
        self.starts = [0]
        for origin, offset, length in self.ranges:
            if origin not in (0, 1) or offset < 0 or length <= 0 or offset+length > limits[origin]:
                raise ValueError('Invalid stage instruction range')
            self.starts.append(self.starts[-1]+length)

    def stat(self):
        return SimpleNamespace(st_size=self.starts[-1])

    def open(self, mode):
        if mode != 'rb':
            raise ValueError('Stage instructions are read-only')
        return io.BufferedReader(_Reader(self))


class _Reader(io.RawIOBase):
    def __init__(self, stage):
        self.stage = stage
        self.streams = []
        self.position = 0
        try:
            for path in stage.paths:
                self.streams.append(path.open('rb'))
        except OSError:
            self.close()
            raise

    def close(self):
        for stream in self.streams:
            stream.close()
        super().close()

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.stage.starts[-1]}[whence]
        if base+offset < 0:
            raise ValueError('Negative stage offset')
        self.position = base+offset
        return self.position

    def readinto(self, data):
        data = memoryview(data)
        written = 0
        starts = self.stage.starts
        while written < len(data) and self.position < starts[-1]:
            index = bisect_right(starts, self.position)-1
            origin, offset, _ = self.stage.ranges[index]
            count = min(len(data)-written, starts[index+1]-self.position)
            stream = self.streams[origin]
            stream.seek(offset+self.position-starts[index])
            if stream.readinto(data[written:written+count]) != count:
                raise ValueError('Stage instruction source is truncated')
            self.position += count
            written += count
        return written
