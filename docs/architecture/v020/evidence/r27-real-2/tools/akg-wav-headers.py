"""WAV header record for a completed run (the evidence amendment of
kaicreator-mm/audio-kg#228, answer C.3 / S1 condition 6 / S2 condition 6): for
every WAV under the given run roots, its byte size and its header-declared
frame count, read from the RIFF header without decoding audio. Chunks are
walked by their headers only; the audio data is never read. Read-only.
  usage: python akg-wav-headers.py <run root> [...]      (one JSON line per file)
"""
import json,os,struct,sys
def record(path,root):
    size=os.path.getsize(path)
    with open(path,'rb') as f:
        head=f.read(12)
        if len(head)<12 or head[:4]!=b'RIFF' or head[8:12]!=b'WAVE':return {'file':os.path.relpath(path,root),'bytes':size,'error':'not a RIFF/WAVE file'}
        riff_size=struct.unpack('<I',head[4:8])[0];pos=12;fmt=None;data=None;chunks=[]
        while pos+8<=size and len(chunks)<64:
            f.seek(pos);h=f.read(8)
            if len(h)<8:break
            cid,csz=h[:4],struct.unpack('<I',h[4:8])[0];chunks.append(cid.decode('latin1'))
            if cid==b'fmt ':
                b=f.read(min(csz,40));tag,ch,rate,brate,align,bits=struct.unpack('<HHIIHH',b[:16]);fmt={'format_tag':tag,'channels':ch,'sample_rate':rate,'byte_rate':brate,'block_align':align,'bits_per_sample':bits}
            elif cid==b'data':
                data={'offset':pos+8,'bytes':csz};break   # the audio data is not read
            pos+=8+csz+(csz&1)
    out={'file':os.path.relpath(path,root),'bytes':size,'riff_size':riff_size,'chunks':chunks,'fmt':fmt,'data':data}
    if fmt and data:
        align=fmt['block_align'] or 1;frames=data['bytes']//align
        out.update({'header_bytes_before_audio':data['offset'],'frames':frames,'seconds':round(frames/fmt['sample_rate'],6) if fmt['sample_rate'] else None,'bytes_after_data_chunk':size-(data['offset']+data['bytes']),'data_chunk_complete_in_file':data['offset']+data['bytes']<=size,'frame_bytes_left_over':data['bytes']%align})
    return out
for root in sys.argv[1:]:
    root=os.path.abspath(root);files=[]
    for d,_,fs in os.walk(root):
        for n in fs:
            if n.lower().endswith('.wav'):files.append(os.path.join(d,n))
    for p in sorted(files):print(json.dumps(record(p,root),sort_keys=True))
    print(json.dumps({'root_files':len(files),'root':None},sort_keys=True))
