"""Generated actual SMF byte streams, independent known anchor checks."""
import hashlib, json, resource, struct, time
from r45_midi_score import parse_smf, TempoMap, MAX_BYTES


def vlq(v):
    b=[v&127];v>>=7
    while v:b.append(128|(v&127));v>>=7
    return bytes(reversed(b))


def ev(delta, data):
    return vlq(delta)+bytes(data)


def meta(delta, typ, data):
    return ev(delta,[255,typ])+vlq(len(data))+bytes(data)


def tempo(delta, us):
    return meta(delta,81,us.to_bytes(3,"big"))


def end():
    return meta(0,47,b"")


def smf(*tracks, fmt=0, ppq=480):
    return b"MThd"+struct.pack(">IHHH",6,fmt,len(tracks),ppq)+b"".join(
        b"MTrk"+struct.pack(">I",len(t))+t for t in tracks)


def line(pitch=60, duration=480, channel=0):
    return ev(0,[0x90+channel,pitch,80])+ev(duration,[0x80+channel,pitch,0])+end()


def run():
    start=time.monotonic();cases=[]
    def check(name,f):
        assert f(),name
        cases.append(name)
    def bad(data):
        try:parse_smf(data)
        except ValueError:return True
        return False
    base=smf(line())
    q=parse_smf(base)
    check("actual_binary_format0_default_tempo",lambda:q.format==0 and q.ppq==480 and q.tempo.tempos==(500000,) and q.sample_notes(48000)[0][1:]==(0,24000))
    check("source_sha_binding",lambda:q.source_sha256==hashlib.sha256(base).hexdigest())
    change=smf(tempo(0,500000)+ev(0,[0x90,60,90])+tempo(480,600000)+ev(432,[0x80,60,0])+end())
    q=parse_smf(change)
    check("tempo_boundary_912_tick_49920",lambda:q.tempo.sample(480,48000)==24000 and q.sample_notes(48000)[0][1:]==(0,49920))
    check("same_clock_44100",lambda:q.tempo.sample(912,44100)==45864)
    chord=smf(ev(0,[0x90,60,80])+ev(0,[64,70])+ev(480,[60,0])+ev(0,[64,0])+end())
    q=parse_smf(chord)
    check("running_status_polyphony_velocity_zero",lambda:len(q.notes)==2 and [n.pitch for n in q.notes]==[60,64] and all(n.end_tick==480 for n in q.notes))
    q=parse_smf(smf(tempo(0,500000)+meta(0,88,[3,2,24,8])+meta(0,89,[255,1])+tempo(480,1000000)+end(),line(67,960,2),fmt=1))
    check("format1_global_tempo_map",lambda:q.format==1 and q.track_count==2 and q.notes[0].track==1 and q.notes[0].channel==2 and q.sample_notes(48000)[0][1:]==(0,72000))
    check("explicit_meter_key_metadata",lambda:q.meters==((0,0,3,4,24,8),) and q.keys==((0,0,-1,1),))
    check("no_inferred_meter_key",lambda:parse_smf(base).meters==() and parse_smf(base).keys==())
    q=parse_smf(smf(tempo(0,500000)+end(),tempo(0,500000)+line(),fmt=1))
    check("duplicate_identical_tempo",lambda:q.tempo.tempos==(500000,))
    q=parse_smf(smf(ev(0,[0xb0,64,127])+ev(0,[0xe0,0,64])+ev(0,[0x90,60,80])+ev(480,[0x80,60,0])+end()))
    check("uninterpreted_expression_metadata",lambda:set(q.uninterpreted)=={"pedal_or_channel_mode_not_interpreted","pitch_bend_not_interpreted"} and q.notes[0].end_tick==480)
    q=parse_smf(smf(ev(0,[0xf0,2,1,0xf7])+line()))
    check("bounded_sysex_skip",lambda:"sysex_not_interpreted" in q.uninterpreted)
    q=TempoMap.build(3,[(0,500000),(1,500001),(2,500002)])
    # (500000+500001+500002) / (3*1e6) * 48000 = 24000.048
    check("rational_round_once",lambda:q.sample(3,48000)==24000)
    q=TempoMap.build(480,[(0,500000)])
    check("half_sample_round_up",lambda:q.sample(1,24000)==25 and TempoMap.build(320,[]).sample(1,8000)==13)
    check("conflicting_tempos_rejected",lambda:bad(smf(tempo(0,500000)+end(),tempo(0,600000)+line(),fmt=1)))
    check("format2_rejected",lambda:bad(smf(line(),fmt=2)))
    check("smpte_rejected",lambda:bad(smf(line(),ppq=0xe728)))
    check("zero_division_rejected",lambda:bad(smf(line(),ppq=0)))
    check("format0_multiple_tracks_rejected",lambda:bad(smf(line(),line())))
    check("truncated_rejected",lambda:bad(base[:-1]))
    check("trailing_bytes_rejected",lambda:bad(base+b"x"))
    check("oversize_rejected",lambda:bad(b"x"*(MAX_BYTES+1)))
    check("missing_eot_rejected",lambda:bad(smf(ev(0,[0x90,60,80])+ev(480,[0x80,60,0]))))
    check("after_eot_rejected",lambda:bad(smf(line()+b"\0")))
    check("overlapping_same_key_rejected",lambda:bad(smf(ev(0,[0x90,60,80])+ev(1,[0x90,60,90])+ev(480,[0x80,60,0])+end())))
    check("orphan_note_off_rejected",lambda:bad(smf(ev(0,[0x80,60,0])+end())))
    check("unclosed_note_rejected",lambda:bad(smf(ev(0,[0x90,60,80])+end())))
    check("zero_length_note_rejected",lambda:bad(smf(line(duration=0))))
    check("bad_running_status_rejected",lambda:bad(smf(ev(0,[60,80])+end())))
    check("running_status_reset_after_meta",lambda:bad(smf(ev(0,[0x90,60,80])+meta(0,1,b"x")+ev(480,[60,0])+end())))
    check("overlong_vlq_rejected",lambda:bad(smf(b"\x81\x80\x80\x80\x00"+end())))
    check("channel_data_high_bit_rejected",lambda:bad(smf(ev(0,[0x90,128,80])+end())))
    check("zero_tempo_rejected",lambda:bad(smf(tempo(0,0)+line())))
    check("malformed_meter_rejected",lambda:bad(smf(meta(0,88,[4,8,24,8])+line())))
    check("malformed_key_rejected",lambda:bad(smf(meta(0,89,[8,0])+line())))
    check("empty_score_rejected",lambda:bad(smf(end())))
    print(json.dumps(dict(result="PASS",case_count=len(cases),cases=cases,scope="generated actual binary MIDI only",actual_song_alignments=0,quality="NOT_ASSESSED",wall_seconds=time.monotonic()-start,rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),sort_keys=True))


if __name__=="__main__":run()
