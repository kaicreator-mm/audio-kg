"""Read-only native Drive source preflight; never authorizes or renders an edit."""
import hashlib, json, pathlib, shutil, subprocess, tempfile, time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def native_preflight(path, receipt, expected_receipt_sha256, *, max_seconds=30):
    start = time.monotonic()
    def hold(reason, **detail):
        return dict(state='HOLD', reason=reason, execution_authority=False, **detail)
    def run(argv):
        remaining = max_seconds - (time.monotonic() - start)
        check(remaining > 0, 'TIME_BUDGET')
        return subprocess.run(argv, capture_output=True, check=True, timeout=remaining).stdout
    try:
        check(type(max_seconds) is int and 1 <= max_seconds <= 30, 'TIME_BUDGET')
        check(type(receipt) is dict and set(receipt) == {'source_sha256','pcm_sha256','clock_id','rate','channels','frames','decoder_sha256','probe_sha256','decoder','role','rights','protected'}, 'RECEIPT_FIELDS')
        check(sha(canonical(receipt)) == expected_receipt_sha256, 'RECEIPT_PIN')
        r = receipt
        n, rate, channels = r['frames'], r['rate'], r['channels']
        check(type(rate) is int and rate in (44100,48000) and type(channels) is int and channels in (1,2) and type(n) is int and rate <= n <= 300*rate, 'GEOMETRY')
        check(r['role']=='target' and r['rights']=='PRIVATE_OBSERVATION_ONLY' and r['protected']==[[0,n]], 'READ_ONLY_SCOPE')
        p = pathlib.Path(path)
        check(p.is_file() and 0 < p.stat().st_size <= 64*1024**2, 'SOURCE_FILE')
        raw = p.read_bytes()
        check(sha(raw)==r['source_sha256'], 'SOURCE_PIN')
        ff = pathlib.Path(shutil.which('ffmpeg') or '/nonexistent')
        fp = pathlib.Path(shutil.which('ffprobe') or '/nonexistent')
        check(ff.is_file() and fp.is_file() and sha(ff.read_bytes())==r['decoder_sha256'] and sha(fp.read_bytes())==r['probe_sha256'], 'DECODER_PIN')
        version = run([str(ff),'-version']).decode().splitlines()[0]
        check(version==r['decoder'], 'DECODER_VERSION')
        with tempfile.TemporaryDirectory(prefix='akg-drive-preflight-') as tmp:
            # Immutable snapshot, seekable for AAC containers. Original is not written.
            source = pathlib.Path(tmp)/'source.audio'
            source.write_bytes(raw)
            probe = json.loads(run([str(fp),'-v','error','-select_streams','a:0','-show_streams','-show_format','-of','json',str(source)]))
            streams = probe['streams']
            check(len(streams)==1 and int(streams[0]['sample_rate'])==rate and streams[0]['channels']==channels, 'NATIVE_STREAM_GEOMETRY')
            pcm = run([str(ff),'-nostdin','-v','error','-xerror','-threads','1','-i',str(source),'-map','0:a:0','-c:a','pcm_f32le','-threads','1','-f','f32le','pipe:1'])
            check(len(pcm)==n*channels*4, 'DECODED_GEOMETRY')
            check(sha(pcm)==r['pcm_sha256'], 'PCM_PIN')
            clock = sha(canonical(dict(source_sha256=r['source_sha256'],pcm_sha256=r['pcm_sha256'],rate=rate,channels=channels,frames=n,decoder=version,format='f32le',no_resampling=True)))
            check(clock==r['clock_id'], 'CLOCK_PIN')
        check(sha(p.read_bytes())==r['source_sha256'], 'SOURCE_DRIFT')
        check(time.monotonic()-start <= max_seconds, 'TIME_BUDGET')
        return hold('REAL_ROUTE_NOT_ADMITTED', source_verified=True, pcm_verified=True, clock_verified=True, frames=n, rate=rate, channels=channels, receipt_sha256=expected_receipt_sha256, source_sha256=r['source_sha256'], pcm_sha256=r['pcm_sha256'], clock_id=clock, blockers=['U00_INDEPENDENT_DISPOSITION','SELECTED_REAL_ROUTE','E10_REAL_CALLER_REVIEW','NO_EDITABLE_SUPPORT'], elapsed_seconds=time.monotonic()-start)
    except subprocess.TimeoutExpired:
        return hold('TIME_BUDGET')
    except subprocess.CalledProcessError:
        return hold('DECODER_FAILURE')
    except (ValueError, TypeError, KeyError, IndexError, OSError) as exc:
        return hold(str(exc))
