"""Synthetic browser smoke: actual HTML, no private audio/data, no network.
Usage: python smoke_workbench.py --browser-executable PATH_TO_CHROME_OR_EDGE
Requires locally installed Playwright and browser; no browser download.
"""
import argparse,hashlib,json,math,pathlib,struct,tempfile,wave
from assisted_reference import validate
P=pathlib.Path
PIN='7b6e7a77ef974d81217886166214de2727ddadaeff39a566dd20a7d14c4ce609'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False),encoding='utf8');return p
def read(p):return json.loads(p.read_bytes())
def main():
    p=argparse.ArgumentParser();p.add_argument('--browser-executable',type=P,required=True);p.add_argument('--html',type=P,default=P(__file__).with_name('assisted-workbench.html'));a=p.parse_args()
    assert sha(a.html)==PIN,'exact workbench required'
    from playwright.sync_api import sync_playwright,expect
    with tempfile.TemporaryDirectory(prefix='akg229-synthetic-') as td,sync_playwright() as pw:
        d=P(td);steps=[];ids=[f'{i+1:064x}' for i in range(32)]
        clips=[d/(u+'.wav') for u in ids[:2]]
        with wave.open(str(clips[0]),'wb') as w:
            w.setparams((1,2,16000,320000,'NONE','not compressed'))
            w.writeframes(b''.join(struct.pack('<h',round(3000*math.sin(2*math.pi*440*i/16000))) for i in range(320000)))
        clips[1].write_bytes(clips[0].read_bytes());pin=sha(clips[0])
        bad=d/'bad'/clips[0].name;bad.parent.mkdir();bad.write_bytes(clips[0].read_bytes()+b'x')
        browser=pw.chromium.launch(executable_path=str(a.browser_executable.resolve()),headless=True)
        context=browser.new_context(accept_downloads=True);network=[];errors=[]
        context.on('request',lambda req:network.append(req.url) if req.url.startswith(('http://','https://','ws://','wss://')) else None)
        page=context.new_page();page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.goto(a.html.resolve().as_uri(),wait_until='load')
        def load(bundle,mode='author',author=None,resume=None,wavs=clips,pin_override=None):
            page.locator('#bundle').set_input_files(str(bundle));page.locator('#pin').fill(pin_override or sha(bundle))
            page.locator('#clips').set_input_files([str(x) for x in wavs]);page.locator('#mode').select_option(mode)
            page.locator('#authorFile').set_input_files(str(author) if author else [])
            page.locator('#resume').set_input_files(str(resume) if resume else [])
            page.locator('#load').click()
        def ready():expect(page.locator('#save')).to_be_enabled(timeout=10000)
        def identity(who):page.locator('#who').fill(who);page.locator('#qual').fill('synthetic only')
        def listen():
            page.locator('#audio').evaluate('(a)=>a.play()')
            page.wait_for_function("document.querySelector('#audio').currentTime > 0.15",timeout=10000)
            page.locator('#audio').evaluate('(a)=>a.pause()')
        def export(name):
            with page.expect_download() as ev:page.locator('#export').click()
            out=d/name;ev.value.save_as(out);return out
        def save():page.locator('#listened').check();page.locator('#save').click();expect(page.locator('#status')).to_contain_text('已保存本段')
        for role in ('lyrics','music'):
            v={'state':'TEXT','text':'synthetic fixture'} if role=='lyrics' else {'intervals':[{'start_ms':0,'end_ms':20000,'state':'TRIAD','label':'C:maj'}]}
            candidates=[dict(provider='synthetic-A',model='fixture',value=v),dict(provider='synthetic-B',model='fixture',value=v)]
            b=dict(format='assisted-bundle/1',role=role,manifest_sha256='a'*64,scope_sha256='b'*64,acceptedClaims=0,units=[dict(unit=u,clip_sha256=pin,filename=u+'.wav',candidates=candidates,agreement='AGREE') for u in ids])
            bundle=dump(d/(role+'.json'),b)
            load(bundle,pin_override='c'*64);expect(page.locator('#status')).to_contain_text('Bundle hash mismatch');steps.append(role+':wrong_bundle_rejected')
            load(bundle,wavs=[bad]);expect(page.locator('#status')).to_contain_text('Clip hash mismatch');expect(page.locator('#save')).to_be_disabled();steps.append(role+':wrong_wav_rejected')
            load(bundle);ready();identity('synthetic-author')
            page.locator('#candidates button').first.click();page.locator('#save').click();expect(page.locator('#status')).to_contain_text('实际复听');steps.append(role+':listening_attestation_required')
            listen();save();author=export(role+'-partial.json');validate(b,sha(bundle),read(author));steps.append(role+':play_save_export')
            load(bundle,resume=author);ready();expect(page.locator('#count')).to_contain_text('1 / 32');page.locator('#next').click();ready();page.locator('#candidates button').first.click();listen();save()
            author=export(role+'-author.json');assert validate(b,sha(bundle),read(author))['rows']==2;steps.append(role+':resume_second_unit')
            load(bundle,mode='review',author=author);ready();identity('synthetic-author');page.locator('#listened').check();page.locator('#save').click();expect(page.locator('#status')).to_contain_text('Reviewer must differ');steps.append(role+':same_reviewer_rejected')
            identity('synthetic-reviewer');listen();save();page.locator('#next').click();ready()
            if role=='lyrics':page.locator('#text').fill('synthetic correction')
            else:page.locator('#intervals').fill('0 20000 TRIAD D:min')
            page.locator('#decision').select_option('CORRECT');listen();save()
            review=export(role+'-review.json');assert validate(b,sha(bundle),read(review),read(author),sha(author))['rows']==2
            steps.append(role+':confirm_correct_export_validated')
        assert not network and not errors,(network,errors)
        print(json.dumps(dict(status='SYNTHETIC_BROWSER_SMOKE_PASS',browser_version=browser.version,html_sha256=PIN,steps=steps,network_requests=0,page_errors=0,actual_audio_used=False,acceptedClaims=0),ensure_ascii=False))
        browser.close()
if __name__=='__main__':main()
