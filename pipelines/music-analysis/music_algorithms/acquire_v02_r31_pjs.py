"""Bounded, private acquisition of owner-authorized PJS pilot; no retry."""
import hashlib,json,pathlib,tempfile,urllib.request,zipfile,os,shutil
from pathlib import PurePosixPath
CAP=350000000
AUDIO="https://drive.usercontent.google.com/download?id=1hPHwOkSe2Vnq6hXrhVtzNskJjVMQmvN_&export=download&confirm=t"
LABEL="https://raw.githubusercontent.com/UtaUtaUtau/pjs-manual-labels/022d09bffeda9ca122d59a9e5ebfcedd98f5709a/"
MEMBERS=json.loads("[{\"ordinal\":1,\"label_path\":\"v2/pjs001.lab\",\"blob\":\"88a7e0a5fbd1ac4d14d0ee093ad0c143fd0bae7d\",\"split\":\"dev\"},{\"ordinal\":11,\"label_path\":\"v2/pjs011.lab\",\"blob\":\"a0563a80aead27afa77dae7e2fc980a1d3ce24f9\",\"split\":\"dev\"},{\"ordinal\":21,\"label_path\":\"v2/pjs021.lab\",\"blob\":\"224557713c2d90a16efabd6bf50af2b000d423bf\",\"split\":\"dev\"},{\"ordinal\":31,\"label_path\":\"v2/pjs031.lab\",\"blob\":\"b16a719823dfe4aed7d2b0d42fe765016fab1a51\",\"split\":\"dev\"},{\"ordinal\":41,\"label_path\":\"v2/pjs041.lab\",\"blob\":\"5c02fbc12b4d4250afdf0bf0cf8dca7215200b43\",\"split\":\"dev\"},{\"ordinal\":51,\"label_path\":\"v2/pjs051.lab\",\"blob\":\"af0239ec7c115295f3a9358f9b31191b2034ed94\",\"split\":\"dev\"},{\"ordinal\":61,\"label_path\":\"v2/pjs061.lab\",\"blob\":\"acfcbbff4b0baa013f2e62b40467af1d1d690621\",\"split\":\"dev\"},{\"ordinal\":71,\"label_path\":\"v2/pjs071.lab\",\"blob\":\"e0dc264688174ad071d4630ef965e6766ec6c052\",\"split\":\"dev\"},{\"ordinal\":50,\"label_path\":\"v2/pjs050.lab\",\"blob\":\"609fb03893defdd7e3e8b0ec948577be062ac80e\",\"split\":\"heldout_same_corpus\"},{\"ordinal\":81,\"label_path\":\"v2/pjs081.lab\",\"blob\":\"671a88d77d7521189f63e59a38a3da6805c4a510\",\"split\":\"heldout_same_corpus\"},{\"ordinal\":91,\"label_path\":\"v2/pjs091.lab\",\"blob\":\"542a65e7d72ddb75df155f5e6cddc4db490d6675\",\"split\":\"heldout_same_corpus\"},{\"ordinal\":100,\"label_path\":\"v2/pjs100.lab\",\"blob\":\"f0afd04e992afcda9b97415507b2a5cb6d5874ec\",\"split\":\"heldout_same_corpus\"}]")
EXTRA={"LICENSE":"b426cd087ffc60839c1830eae9ca4169cc0fd80d","README.md":"d6b223e763d7ded9d2f0c40b03b42f684da2316d"}
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def acquire(out):
    if out.exists():raise FileExistsError(out)
    out.mkdir(mode=0o700)
    used=0
    def fetch(url,path,limit):
        nonlocal used
        n=0;h=hashlib.sha256()
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"audio-kg-reference-research/1"}),timeout=30) as r:
                if r.status!=200:raise ValueError("HTTP status")
                size=r.headers.get("Content-Length")
                if size is not None and int(size)>min(limit,CAP-used):raise ValueError("declared download bound")
                with path.open("xb") as w:
                    while True:
                        room=min(limit-n,CAP-used)
                        if room<=0:raise ValueError("download cap reached")
                        b=r.read(min(65536,room))
                        if not b:break
                        n+=len(b);used+=len(b);h.update(b);w.write(b)
                if size is not None and n!=int(size):raise ValueError("truncated body")
            return {"bytes":n,"sha256":h.hexdigest()}
        except BaseException:
            path.unlink(missing_ok=True);raise
    try:
        with tempfile.TemporaryDirectory(prefix="pjs-download-",dir=out.parent) as td:
            archive=pathlib.Path(td)/"official.zip"
            af=fetch(AUDIO,archive,CAP-262144)
            if not zipfile.is_zipfile(archive):raise ValueError("official response is not ZIP")
            rows=[]
            with zipfile.ZipFile(archive) as z:
                names=z.infolist()
                if len(names)>3000:raise ValueError("archive inventory")
                for m in MEMBERS:
                    i=m["ordinal"];stem=f"pjs{i:03d}";wanted=stem+"_song.wav"
                    hits=[v for v in names if PurePosixPath(v.filename).name.lower()==wanted and not v.is_dir()]
                    if len(hits)!=1:raise ValueError(f"unique singing member {stem}: {len(hits)}")
                    v=hits[0]
                    if not 44<v.file_size<=16000000:raise ValueError("member size")
                    b=z.read(v)
                    if len(b)!=v.file_size:raise ValueError("member length")
                    (out/(stem+".wav")).write_bytes(b)
                    lab=out/(stem+".lab");lf=fetch(LABEL+m["label_path"],lab,262144)
                    if blob(lab.read_bytes())!=m["blob"]:raise ValueError("label blob mismatch")
                    rows.append(dict(ordinal=i,split=m["split"],member=v.filename,bytes=len(b),crc32=f"{v.CRC:08x}",audio_sha256=sha(b),label_sha256=lf["sha256"],label_bytes=lf["bytes"],label_blob=m["blob"]))
            extras={}
            for name,pin in EXTRA.items():
                dest=out/("manual-"+name);q=fetch(LABEL+name,dest,262144)
                if blob(dest.read_bytes())!=pin:raise ValueError("license/readme pin")
                extras[name]=q|{"blob":pin}
        receipt=dict(format="audio-kg-pjs-pilot-acquisition/1",archive=af,downloaded_body_bytes=used,cap=CAP,rows=rows,extras=extras,archive_removed=True,license="CC BY-SA 4.0",audio_source="PJS v1.1 Junya Koguchi and Shinnosuke Takamichi",label_source="UtaUtaUtau manual relabel v2 pinned commit",usage="PRIVATE_RD_ONLY_NO_TRAINING_NO_DISTRIBUTION_NO_GEMINI",owner_authority="376/7575165087")
        b=json.dumps(receipt,sort_keys=True,separators=(",",":")).encode();(out/"manifest.json").write_bytes(b)
        print("ACQUIRED",sha(b),len(b),json.dumps({"archive":af,"downloaded_body_bytes":used,"songs":len(rows),"retained_audio_bytes":sum(x["bytes"] for x in rows)}),flush=True)
    except BaseException as e:
        print("ACQUISITION_FAILED",type(e).__name__,str(e),"received_body_bytes",used,flush=True)
        # This directory was exclusively created by this execution.
        shutil.rmtree(out)
        raise
if __name__=="__main__":
    import sys
    acquire(pathlib.Path(sys.argv[1]))
