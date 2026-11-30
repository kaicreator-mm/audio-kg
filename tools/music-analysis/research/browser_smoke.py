"""Optional local Chromium integration test, synthetic audio only.
Requires Python Playwright and a locally installed, permitted Chromium.
Do not change administrator restrictions to run this test.
"""
import argparse,hashlib,json,pathlib,struct,tempfile,wave
from playwright.sync_api import sync_playwright,expect
P=pathlib.Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('--chromium',required=True);a=p.parse_args()
    html=P(__file__).with_name('blind-workbench.html').resolve()
    assert sha(html)=='e4a09373f4f22fbb86dee1e0cca897abdc8528f239493b7cbb9741a8047b5f22'
    with tempfile.TemporaryDirectory() as td,sync_playwright() as w:
        d=P(td);units=[];paths=[]
        for i in (1,2):
            u=str(i)*64;f=d/(u+'.wav')
            with wave.open(str(f),'wb') as x:
                x.setparams((1,2,48000,960000,'NONE',''));x.writeframes(struct.pack('<h',500*i)*960000)
            paths.append(str(f));units.append(dict(unit=u,filename=f.name,clip_sha256=sha(f),duration_ms=20000,sample_rate=48000,channels=1,reference_status='UNANNOTATED'))
        m=d/'manifest.json';m.write_text(json.dumps(dict(status='READY_FOR_QUALIFIED_BLIND_LISTENING_NOT_ANNOTATED',units=units)))
        pin=sha(m)
        browser=w.chromium.launch(executable_path=a.chromium,headless=True,args=['--mute-audio'])
        page=browser.new_page(accept_downloads=True);page.set_default_timeout(8000)
        errors=[];requests=[]
        page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:requests.append(r.url))
        def draft(role):
            rows=[]
            for u in units:
                r=dict(unit=u['unit'],clip_sha256=u['clip_sha256'],listened=False,uncertain=False,notes='')
                r.update(dict(state='UNANNOTATED',text=None) if role=='lyrics' else dict(intervals=[dict(start_ms=0,end_ms=20000,state='UNANNOTATED',label=None)]))
                rows.append(r)
            f=d/(role+'.json');f.write_text(json.dumps(dict(format='blind-reference-draft/1',role=role,manifest_sha256=pin,author=dict(identifier=None,qualification=None,independent_of_predictions=None),units=rows)));return f
        def load(role,pinh=pin):
            page.goto(html.as_uri());page.locator('#pin').fill(pinh)
            page.locator('#manifest').set_input_files(str(m));page.locator('#draft').set_input_files(str(draft(role)));page.locator('#clips').set_input_files(paths);page.locator('#load').click()
        def verified():
            expect(page.locator('#status')).to_contain_text('WAV SHA-256 verified');expect(page.locator('#save')).to_be_enabled()
        def author():
            page.locator('#author').fill('synthetic browser fixture');page.locator('#qualification').fill('test only');page.locator('#independent').check();page.locator('#listened').check()
        def save():
            page.locator('#save').click();expect(page.locator('#status')).to_contain_text('Saved in memory')
        def download():
            with page.expect_download() as info:page.locator('#download').click()
            return json.loads(info.value.path().read_text())
        load('lyrics','0'*64);expect(page.locator('#status')).to_contain_text('manifest SHA-256 mismatch')
        load('lyrics');verified();page.locator('#audio').evaluate('(a)=>a.play()');page.wait_for_function('document.querySelector("audio").currentTime > 0');page.locator('#audio').evaluate('(a)=>a.pause()')
        page.locator('#state').select_option('TEXT');page.locator('#text').fill('စာ');page.locator('#save').click();expect(page.locator('#status')).to_contain_text('actual listening declaration')
        author();save();x=download();assert x['units'][0]['text']=='စာ' and x['units'][0]['listened'] and not x['units'][1]['listened']
        page.locator('#author').fill('changed');page.locator('#save').click();expect(page.locator('#status')).to_contain_text('do not change attribution')
        page.locator('#unit').select_option(units[1]['unit']);verified();expect(page.locator('#listened')).not_to_be_checked()
        load('music');verified();author();page.locator('#intervals').fill('0 19999 TRIAD C:maj');page.locator('#save').click();expect(page.locator('#status')).to_contain_text('partition must end')
        page.locator('#intervals').fill('0 10000 TRIAD C:maj\n10000 20000 AMBIGUOUS -');save();x=download();assert x['units'][0]['intervals'][1]['state']=='AMBIGUOUS'
        f=P(paths[0]);f.write_bytes(f.read_bytes()[:-2]+b'xx');load('lyrics');expect(page.locator('#status')).to_contain_text('WAV SHA-256 mismatch');expect(page.locator('#save')).to_be_disabled()
        assert not errors and not any(u.startswith(('http:','https:','ws:','wss:')) for u in requests)
        print(json.dumps({'status':'SYNTHETIC_BROWSER_SMOKE_PASS','html_sha256':sha(html),'chromium':browser.version,'real_audio':False,'reference_truth':False}))
        browser.close()
if __name__=='__main__':main()
