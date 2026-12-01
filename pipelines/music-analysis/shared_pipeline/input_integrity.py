"""Bounded RIFF WAVE structural validation, not codec repair."""
import pathlib,struct
from .contracts import check
def validate_wav(path):
    p=pathlib.Path(path)
    with p.open('rb') as f:
        header=f.read(12)
        if header[:4] not in (b'RIFF',b'RIFX',b'RF64') and p.suffix.lower()!='.wav':return
        check(len(header)==12 and header[:4]==b'RIFF' and header[8:]==b'WAVE','UNSUPPORTED_OR_TRUNCATED_WAV')
        size=p.stat().st_size;end=8+struct.unpack('<I',header[4:8])[0]
        check(12<=end<=size,'TRUNCATED_WAV')
        pos=12;fmt=0;data=0
        while pos<end:
            check(pos+8<=end,'TRUNCATED_WAV_CHUNK');f.seek(pos);h=f.read(8)
            check(len(h)==8,'TRUNCATED_WAV_CHUNK')
            n=struct.unpack('<I',h[4:])[0];pos+=8+n+(n%2)
            check(pos<=end,'TRUNCATED_WAV_CHUNK')
            if h[:4]==b'fmt ':fmt+=1;check(n>=16,'INVALID_WAV_FORMAT')
            if h[:4]==b'data':data+=1;check(n>0,'EMPTY_WAV_DATA')
        check(pos==end and fmt==1 and data==1,'WAV_CHUNK_STRUCTURE')
