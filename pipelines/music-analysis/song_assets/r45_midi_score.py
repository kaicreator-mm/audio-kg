"""R01P bounded Standard MIDI File score parser. No audio alignment/authority.

SMF 0/1, positive PPQ, key-down intervals (not acoustic durations).
Tempo is integrated as exact integer tick-microseconds; round only once
at the requested sample rate. Reject ambiguity rather than guess notes.
"""
from bisect import bisect_right
from dataclasses import dataclass
import hashlib
import struct

MAX_BYTES = 8 * 1024 * 1024
MAX_EVENTS = 200_000
MAX_TRACKS = 128
MAX_TICK = 0x7fffffff


def need(ok, why):
    if not ok:
        raise ValueError(why)


class Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def take(self, n):
        need(type(n) is int and 0 <= n <= len(self.data)-self.pos, "truncated MIDI")
        out = self.data[self.pos:self.pos+n]
        self.pos += n
        return out

    def byte(self):
        return self.take(1)[0]

    def vlq(self):
        v = 0
        for _ in range(4):
            b = self.byte()
            v = (v << 7) | (b & 127)
            if b < 128:
                return v
        raise ValueError("VLQ exceeds four bytes")

    def remaining(self):
        return len(self.data)-self.pos


@dataclass(frozen=True)
class Note:
    track: int
    channel: int
    pitch: int
    velocity: int
    start_tick: int
    end_tick: int


@dataclass(frozen=True)
class TempoMap:
    ppq: int
    ticks: tuple
    tempos: tuple
    prefix: tuple

    @classmethod
    def build(cls, ppq, events):
        need(type(ppq) is int and 1 <= ppq <= 32767, "positive PPQ required")
        merged = {}
        for tick, tempo in events:
            need(type(tick) is int and 0 <= tick <= MAX_TICK and
                 type(tempo) is int and 1 <= tempo <= 0xffffff, "tempo domain")
            need(tick not in merged or merged[tick] == tempo, "conflicting tempo at tick")
            merged[tick] = tempo
        merged.setdefault(0, 500000)
        ticks = tuple(sorted(merged))
        tempos = tuple(merged[t] for t in ticks)
        prefix = [0]
        for i in range(1, len(ticks)):
            prefix.append(prefix[-1]+(ticks[i]-ticks[i-1])*tempos[i-1])
        return cls(ppq, ticks, tempos, tuple(prefix))

    def sample(self, tick, rate):
        need(type(tick) is int and 0 <= tick <= MAX_TICK and
             type(rate) is int and 8000 <= rate <= 192000, "tick/rate domain")
        i = bisect_right(self.ticks, tick)-1
        num = (self.prefix[i]+(tick-self.ticks[i])*self.tempos[i])*rate
        den = self.ppq*1_000_000
        return (2*num+den)//(2*den)  # nearest, half-up, nonnegative


@dataclass(frozen=True)
class Score:
    source_sha256: str
    format: int
    ppq: int
    track_count: int
    notes: tuple
    tempo: TempoMap
    meters: tuple
    keys: tuple
    uninterpreted: tuple
    end_tick: int

    def sample_notes(self, rate):
        """Nominal score sample positions, not target audio clock alignment."""
        out = []
        for n in self.notes:
            start = self.tempo.sample(n.start_tick, rate)
            end = self.tempo.sample(n.end_tick, rate)
            need(end > start, "note collapses at requested sample rate")
            out.append((n, start, end))
        return tuple(out)


def parse_smf(data):
    need(type(data) is bytes and 14 <= len(data) <= MAX_BYTES, "MIDI byte bound")
    r = Reader(data)
    need(r.take(4) == b"MThd", "SMF header")
    length = struct.unpack(">I", r.take(4))[0]
    need(length == 6, "unsupported header size")
    fmt, tracks, ppq = struct.unpack(">HHH", r.take(6))
    need(fmt in (0, 1) and 1 <= tracks <= MAX_TRACKS and
         (fmt != 0 or tracks == 1), "SMF format/track count")
    need(1 <= ppq <= 32767, "SMPTE/zero division unsupported")
    notes, tempos, meters, keys = [], [], [], []
    features = set()
    total = 0
    last_tick = 0
    for track in range(tracks):
        need(r.take(4) == b"MTrk", "track header")
        size = struct.unpack(">I", r.take(4))[0]
        tr = Reader(r.take(size))
        tick, running, ended = 0, None, False
        active = {}
        while tr.remaining():
            total += 1
            need(total <= MAX_EVENTS, "MIDI event bound")
            tick += tr.vlq()
            need(tick <= MAX_TICK, "tick bound")
            first = tr.byte()
            if first < 128:
                need(running is not None, "invalid running status")
                status, initial = running, [first]
            else:
                status, initial = first, []
            if status == 0xff:
                running = None
                typ, size = tr.byte(), tr.vlq()
                payload = tr.take(size)
                if typ == 0x2f:
                    need(size == 0 and not tr.remaining(), "invalid end of track")
                    need(not active, "unclosed notes")
                    ended = True
                    break
                if typ == 0x51:
                    need(size == 3, "tempo length")
                    tempo = int.from_bytes(payload, "big")
                    need(tempo > 0, "zero tempo")
                    tempos.append((tick, tempo))
                elif typ == 0x58:
                    need(size == 4 and payload[0] > 0 and payload[1] <= 7, "meter metadata")
                    meters.append((tick, track, payload[0], 1 << payload[1],
                                   payload[2], payload[3]))
                elif typ == 0x59:
                    need(size == 2 and -7 <= int.from_bytes(payload[:1],"big",signed=True) <= 7
                         and payload[1] in (0,1), "key metadata")
                    keys.append((tick, track, int.from_bytes(payload[:1],"big",signed=True), payload[1]))
                continue
            if status in (0xf0, 0xf7):
                running = None
                tr.take(tr.vlq())
                features.add("sysex_not_interpreted")
                continue
            need(0x80 <= status <= 0xef, "unsupported system status")
            running = status
            kind, channel = status >> 4, status & 15
            count = 1 if kind in (0xc,0xd) else 2
            vals = initial + list(tr.take(count-len(initial)))
            need(all(x < 128 for x in vals), "invalid channel data")
            if kind in (8,9):
                pitch, vel = vals
                k = channel, pitch
                if kind == 9 and vel > 0:
                    need(k not in active, "ambiguous overlapping same-key note")
                    active[k] = tick, vel
                else:
                    need(k in active, "orphan note-off")
                    start, velocity = active.pop(k)
                    need(tick > start, "zero-length note")
                    notes.append(Note(track,channel,pitch,velocity,start,tick))
            elif kind == 0xe:
                features.add("pitch_bend_not_interpreted")
            elif kind == 0xb:
                if vals[0] in (64,66,69,120,123):
                    features.add("pedal_or_channel_mode_not_interpreted")
                else:
                    features.add("controller_not_interpreted")
            elif kind in (0xa,0xd):
                features.add("pressure_not_interpreted")
            elif kind == 0xc:
                features.add("program_not_interpreted")
        need(ended, "missing end of track")
        last_tick = max(last_tick, tick)
    need(not r.remaining(), "trailing SMF data")
    need(notes, "no explicit notes")
    # Across format-1 tracks the same MIDI channel/key may intentionally
    # denote separate tracks/ports. Preserve track identity; caller must
    # select a score voice and reject ambiguity before audio alignment.
    ordered = tuple(sorted(notes, key=lambda n:(n.start_tick,n.track,n.channel,n.pitch,n.end_tick)))
    return Score(hashlib.sha256(data).hexdigest(),fmt,ppq,tracks,ordered,
                 TempoMap.build(ppq,tempos),tuple(sorted(meters)),tuple(sorted(keys)),
                 tuple(sorted(features)),last_tick)
