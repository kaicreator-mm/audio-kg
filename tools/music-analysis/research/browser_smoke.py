"""Real-browser integration test of blind-workbench.html (synthetic audio only).

Requires Python Playwright and a locally installed, permitted Chromium-based
browser (Chrome/Edge/Chromium path). Uses the real DOM, real File reads, real
WebCrypto SHA-256, a real <audio> element and real downloads in a real browser;
it is not a simulated DOM. The only harness-side injection is an optional
per-file read delay (Blob.arrayBuffer/text wrapper) so that overlapping Load
actions can be ordered deterministically; the page logic itself is untouched.

Do not change administrator restrictions to run this test. No network request
is permitted (asserted). No real clip, manifest or draft is used.
"""
import argparse,hashlib,json,pathlib,struct,tempfile,wave
P=pathlib.Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('--browser',required=True,help='path to Chrome/Edge/Chromium');p.add_argument('--html',type=P,default=P(__file__).with_name('blind-workbench.html'));p.add_argument('--expect-sha',help='required SHA256 of the HTML under test');p.add_argument('--headed',action='store_true');a=p.parse_args()
    html=a.html.resolve();h=sha(html)
    if a.expect_sha:assert h==a.expect_sha,('HTML pin mismatch',h)
    with tempfile.TemporaryDirectory() as td:
        from playwright.sync_api import sync_playwright
        d=P(td);steps=[]
        def make_set(tag,pin_char,amp):
            sd=d/tag;sd.mkdir();units=[];paths=[]
            for i in (1,2):
                u=pin_char*64 if i==1 else chr(ord(pin_char)+1)*64;f=sd/(u+'.wav')   # manifest requires filename == unit + '.wav'
                with wave.open(str(f),'wb') as x:x.setparams((1,2,48000,960000,'NONE',''));x.writeframes(struct.pack('<h',amp*i)*960000)
                paths.append(str(f));units.append(dict(unit=u,filename=f.name,clip_sha256=sha(f),duration_ms=20000,sample_rate=48000,channels=1,reference_status='UNANNOTATED'))
            m=sd/'manifest.json';m.write_text(json.dumps(dict(status='READY_FOR_QUALIFIED_BLIND_LISTENING_NOT_ANNOTATED',units=units)))
            def draft(role):
                rows=[]
                for u in units:
                    r=dict(unit=u['unit'],clip_sha256=u['clip_sha256'],listened=False,uncertain=False,notes='')
                    r.update(dict(state='UNANNOTATED',text=None) if role=='lyrics' else dict(intervals=[dict(start_ms=0,end_ms=20000,state='UNANNOTATED',label=None)]))
                    rows.append(r)
                f=sd/f'{role}.json';f.write_text(json.dumps(dict(format='blind-reference-draft/1',role=role,manifest_sha256=sha(m),author=dict(identifier=None,qualification=None,independent_of_predictions=None),units=rows)));return f
            return {'manifest':m,'pin':sha(m),'paths':paths,'units':units,'lyrics':draft('lyrics'),'music':draft('music')}
        A=make_set('a','1',500);B=make_set('b','7',900)
        with sync_playwright() as w:
            browser=w.chromium.launch(executable_path=a.browser,headless=not a.headed,args=['--mute-audio','--autoplay-policy=no-user-gesture-required'])
            page=browser.new_page(accept_downloads=True);page.set_default_timeout(15000)
            errors=[];requests=[];downloads=0
            page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append(r.url))
            # Harness-only read-delay hook so overlapping loads resolve in a chosen order.
            page.add_init_script("""(()=>{const ab=Blob.prototype.arrayBuffer,tx=Blob.prototype.text;window.__delay={};
const wrap=(orig)=>function(){const ms=window.__delay[this.name];if(!ms)return orig.call(this);return new Promise((res,rej)=>setTimeout(()=>orig.call(this).then(res,rej),ms));};
Blob.prototype.arrayBuffer=wrap(ab);Blob.prototype.text=wrap(tx);})();""")
            def set_inputs(s,role,pin=None,clips=True,delay=None):
                page.evaluate('(dl)=>{window.__delay=dl||{}}',delay)
                page.goto(html.as_uri());page.locator('#pin').fill(pin or s['pin'])
                page.locator('#manifest').set_input_files(str(s['manifest']));page.locator('#draft').set_input_files(str(s[role]))
                if clips:page.locator('#clips').set_input_files(s['paths'])
            def click():page.locator('#load').click()
            def status():return page.locator('#status').inner_text()
            def verified():
                from playwright.sync_api import expect
                expect(page.locator('#status')).to_contain_text('WAV SHA-256 verified');expect(page.locator('#save')).to_be_enabled()
            def author():
                page.locator('#author').fill('synthetic browser fixture');page.locator('#qualification').fill('test only');page.locator('#independent').check();page.locator('#listened').check()
            def save():
                page.locator('#save').click()
                from playwright.sync_api import expect
                expect(page.locator('#status')).to_contain_text('Saved in memory')
            def download():
                nonlocal downloads
                with page.expect_download() as info:page.locator('#download').click()
                downloads+=1;return json.loads(info.value.path().read_text())
            def python_validate(x,s,role):
                # The exported JSON must also pass the authoritative Python structural validator.
                from blind_authoring import validate
                units={u['unit']:u['clip_sha256'] for u in s['units']}
                return validate(x,units,s['pin'],role)
            def step(name,ok,detail=None):steps.append({'step':name,'pass':bool(ok),'detail':detail});print(json.dumps({'step':name,'pass':bool(ok)}),flush=True)
            # 1. Load + verify + real playback of the verified clip
            set_inputs(A,'lyrics');click();verified()
            page.locator('#audio').evaluate('(a)=>a.play()');t=0
            for _ in range(60):   # poll via CDP evaluate: the page CSP forbids string eval, so wait_for_function cannot be used
                page.wait_for_timeout(100);t=page.locator('#audio').evaluate('(a)=>a.currentTime')
                if t>0.2:break
            audio=page.locator('#audio').evaluate('(a)=>({readyState:a.readyState,duration:a.duration,src:a.src.slice(0,5)})')
            page.locator('#audio').evaluate('(a)=>a.pause()')
            step('load_verify_playback',audio['readyState']>=2 and abs(audio['duration']-20)<0.01 and audio['src']=='blob:' and t>0.2,{'after_play':audio,'currentTime_reached':round(t,3)})

            # 2. Lyrics annotation requires declared listening; then saves; export JSON
            page.locator('#state').select_option('TEXT');page.locator('#text').fill('စာ');page.locator('#save').click()
            from playwright.sync_api import expect
            expect(page.locator('#status')).to_contain_text('actual listening declaration')
            author();save();x=download()
            v=python_validate(x,A,'lyrics')
            step('lyrics_save_export',x['units'][0]['text']=='စာ' and x['units'][0]['listened'] is True and x['units'][1]['listened'] is False and x['units'][0]['state']=='TEXT' and x['manifest_sha256']==A['pin'] and v['claimed_listened_units']==1,{'unit0':x['units'][0],'python_validator':v,'downloads':downloads})
            # 3. Attribution lock after declared listening
            page.locator('#author').fill('changed');page.locator('#save').click();expect(page.locator('#status')).to_contain_text('do not change attribution')
            step('attribution_lock','do not change attribution' in status())
            # 4. Unit switch re-verifies its WAV and resets per-unit fields
            page.locator('#unit').select_option(A['units'][1]['unit']);verified()
            step('unit_switch',not page.locator('#listened').is_checked() and page.locator('#unitInfo').inner_text()==A['units'][1]['unit'])
            # 5. Chord interval partition: bounds rejected, valid partition saved and exported
            set_inputs(A,'music');click();verified();author();page.locator('#intervals').fill('0 19999 TRIAD C:maj');page.locator('#save').click();expect(page.locator('#status')).to_contain_text('partition must end')
            page.locator('#intervals').fill('0 10000 TRIAD C:maj\n10000 20000 AMBIGUOUS -');save();x=download()
            page.locator('#insertTime').click()
            v=python_validate(x,A,'music')
            step('chord_intervals_export',x['units'][0]['intervals'][1]['state']=='AMBIGUOUS' and x['units'][0]['intervals'][0]['label']=='C:maj' and v['needs_second_listener']==1,{'intervals':x['units'][0]['intervals'],'playbackTimeShown':page.locator('#playbackTime').inner_text()!='','python_validator':v})
            # 6. Tampered WAV rejected; save stays disabled
            f=P(A['paths'][0]);orig=f.read_bytes();f.write_bytes(orig[:-2]+b'xx');set_inputs(A,'lyrics');click();expect(page.locator('#status')).to_contain_text('WAV SHA-256 mismatch')
            step('tampered_wav_rejected',page.locator('#save').is_disabled());f.write_bytes(orig)
            # 7. Wrong manifest pin rejected
            set_inputs(A,'lyrics',pin='0'*64);click();expect(page.locator('#status')).to_contain_text('manifest SHA-256 mismatch');step('manifest_pin_rejected','manifest SHA-256 mismatch' in status())
            # 8. Concurrent loads: A delayed, B fast -> B wins; A's late completion changes nothing
            set_inputs(A,'lyrics');page.evaluate('(n)=>{window.__delay[n]=1500}',A['manifest'].name);click()
            page.locator('#pin').fill(B['pin']);page.locator('#manifest').set_input_files(str(B['manifest']));page.locator('#draft').set_input_files(str(B['lyrics']));page.locator('#clips').set_input_files(B['paths']);click()
            verified();st_b=status();page.wait_for_timeout(2500)
            units=page.locator('#unit option').all_inner_texts();x=download()
            step('concurrent_load_latest_wins',x['manifest_sha256']==B['pin'] and units[0].endswith(B['units'][0]['unit'][:12]) and st_b==status() and 'HOLD' not in status(),{'status':status(),'unit0':units[0],'export_manifest':x['manifest_sha256'][:12]})
            # 9. Stale error: delayed load with a wrong pin, then a correct fast load -> no HOLD overwrite
            set_inputs(A,'lyrics',pin='0'*64);page.evaluate('(n)=>{window.__delay[n]=1500}',A['manifest'].name);click()
            page.locator('#pin').fill(B['pin']);page.locator('#manifest').set_input_files(str(B['manifest']));page.locator('#draft').set_input_files(str(B['lyrics']));page.locator('#clips').set_input_files(B['paths']);click();verified();page.wait_for_timeout(2500)
            step('stale_error_does_not_override','HOLD' not in status() and 'verified' in status(),{'status':status()})
            # 10. Clip selection changed after the click is not mixed into the running load
            set_inputs(A,'lyrics',clips=False);page.evaluate('(n)=>{window.__delay[n]=1200}',A['manifest'].name);click();page.locator('#clips').set_input_files(B['paths']);page.wait_for_timeout(2500)
            expect(page.locator('#status')).to_contain_text('Missing WAV')
            step('batch_snapshot_no_clip_mixing','Missing WAV' in status(),{'status':status()})
            # 11. Mismatched draft (bound to another manifest) rejected
            set_inputs(A,'lyrics');page.locator('#draft').set_input_files(str(B['lyrics']));click();expect(page.locator('#status')).to_contain_text('draft mismatch');step('mismatched_draft_rejected','draft mismatch' in status())
            # 12. No network and no page errors across the whole session
            net=[u for u in requests if not u.startswith('file:') and not u.startswith('blob:') and not u.startswith('data:')]
            step('no_network_no_page_errors',not errors and not net,{'page_errors':errors,'nonlocal_requests':net,'request_schemes':sorted({u.split(':')[0] for u in requests})})
            result={'status':'SYNTHETIC_BROWSER_SMOKE_PASS' if all(s['pass'] for s in steps) else 'SYNTHETIC_BROWSER_SMOKE_FAIL','html_sha256':h,'browser_version':browser.version,'browser_path':a.browser,'headless':not a.headed,'steps':steps,'real_audio':False,'reference_truth':False,'downloads':downloads}
            browser.close()
    print(json.dumps(result,ensure_ascii=False));raise SystemExit(0 if result['status'].endswith('PASS') else 1)
if __name__=='__main__':main()
