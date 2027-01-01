"""Exécute le favori réellement généré dans Chromium, exclusivement sur des fixtures locales."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlparse
import os,re,sys,subprocess,html,json
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
BASE='--baseline' in sys.argv
SOURCE=subprocess.check_output(['git','-C',str(ROOT),'show','4337771fcfeba5c703849ecb14446597e23da55c:index.html']) if BASE else (ROOT/'index.html').read_bytes()
SEATS='NESW';SUITS=['spade','heart','diamond','club'];RANKS='AKQJT98765432'
# Donne artificielle : chaque couleur a 13 rangs et chaque main 13 cartes.
H={s:[] for s in SEATS}
for i in range(4):
 c=0
 for j,s in enumerate(SEATS):
  n=4 if i==j else 3
  H[s].append(RANKS[c:c+n]);c+=n
assert all(sum(map(len,h))==13 for h in H.values())
EXPECTED='N:'+' '.join('.'.join(H[s]) for s in SEATS)
PBN_EXPECTED='% PBN 2.1\n[Dealer "N"]\n[Vulnerable "-"]\n[Deal "'+EXPECTED+'"]\n[Contract "3NT"]\n[Declarer "N"]'

def fixture(variant):
    out=['<!doctype html><meta charset="utf-8"><title>Fixture locale</title><body>'+('' if variant.startswith('noboard') else 'Donne n° 1'), '<div data-ui-id="dealer">'+('Est' if variant=='discordant' else 'Nord')+'</div>']
    if variant!='noboardmissing':out.append('<div data-ui-id="vulnerability">'+('Tous' if variant=='vuldiscordant' else 'Personne')+'</div>')
    result={'double':'<span>4</span><ffb-suit-icon suit="S"></ffb-suit-icon> X <span>-1</span>','redouble':'<span>4</span><ffb-suit-icon suit="H"></ffb-suit-icon> XX <span>+1</span>'}.get(variant,'<span>3</span><span>=</span>')
    if variant!='noresult':out.append('<div data-ui-id="result"><ffb-contract><span class="nowrap">'+result+'</span></ffb-contract><ffb-declarer>par Nord</ffb-declarer></div>')
    for seat in SEATS:
        for suit,raw in zip(SUITS,([RANKS if k==SEATS.index(seat) else '' for k in range(4)] if variant=='void' else H[seat])):
            if variant=='missing' and seat=='N' and suit=='spade':continue
            out.append(f'<div data-ui-id="player-{seat}-{suit}">')
            for k,rank in enumerate(raw):
                v=rank
                if variant=='duplicate' and seat=='E' and suit=='spade' and k==0:v='A'
                # Titres français + internationaux, mélange volontaire des casses et de 10/T.
                if variant in ('lower','duplicate','missing','normal'):
                    v={'K':'r','Q':'d','J':'v','T':'10','A':'a'}.get(v,v.lower())
                out.append('<span class="card">'+html.escape(v)+'</span>')
            out.append('</div>')
    out.append('<a id="run" href="#">Exécuter le favori</a></body>');return ''.join(out).encode()
class Local(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/':payload=SOURCE
        elif path.startswith('/fixture/'):payload=fixture(path.split('/')[-1])
        else:self.send_response(404);self.end_headers();return
        self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)
srv=ThreadingHTTPServer(('127.0.0.1',0),Local);Thread(target=srv.serve_forever,daemon=True).start();URL=f'http://127.0.0.1:{srv.server_port}'
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'),args=['--no-sandbox']);ctx=browser.new_context(accept_downloads=True,service_workers='block');network=[];errors=[];dialogs=[]
        def guard(route):
            if route.request.url.startswith(URL+'/') or route.request.url.startswith('blob:'+URL+'/'):route.continue_()
            else:network.append(route.request.url);route.abort()
        ctx.route('**/*',guard)
        def wire(page):
            page.on('pageerror',lambda e: errors.append(str(e)));page.on('dialog',lambda d:(dialogs.append(d.message),d.accept()))
        ctx.on('page',wire)
        page=ctx.new_page();assert page.goto(URL+'/').ok;direct_href=page.locator('#bmLink').get_attribute('href');assert direct_href.startswith('javascript:') and len(direct_href)>100
        href=page.locator('#bmPreviewLink').get_attribute('href') if page.locator('#bmPreviewLink').count() else direct_href
        assert href.startswith('javascript:') and len(href)>100
        def load(v='lower',direct=False):
            errors.clear();dialogs.clear();page.goto(URL+'/fixture/'+v);page.locator('#run').evaluate('(el,href)=>el.href=href',direct_href if direct else href)
        # Le clic utilise réellement l'URL javascript: issue de l'entrée du produit.
        load()
        initial_downloads=[];page.on('download',lambda d: initial_downloads.append(d))
        with page.expect_popup() as pop:page.locator('#run').click()
        w=pop.value;w.locator('#pbn').wait_for();out=w.locator('#pbn').inner_text();print('DEAL',re.search(r'\[Deal [^\n]+',out).group())
        if BASE:
            assert out==PBN_EXPECTED
            assert not initial_downloads and not errors
            with w.expect_download() as dw:w.locator('#ob').click()
            assert dw.value.suggested_filename=='3SA=.pbn'
            assert Path(dw.value.path()).read_bytes()==PBN_EXPECTED.encode()
            assert not network
            print('BASELINE: 1er clic ouvre popup, 2e clic télécharge les octets exacts')
            browser.close();sys.exit(0)
        assert out==PBN_EXPECTED,(out,PBN_EXPECTED)
        assert not errors,errors
        # Téléchargement du PBN normal : lire les octets réels, pas le texte de la fenêtre.
        with w.expect_download() as dw:w.locator('#ob').click()
        d=dw.value;assert d.suggested_filename=='3SA=.pbn',d.suggested_filename;assert Path(d.path()).read_text()==PBN_EXPECTED
        # Pas de site DDS ouvert : mock de window.open et lecture de l'URL générée.
        w.evaluate('()=>{window.open=(...args)=>{window.mockDDS=args[0];return null}}');w.locator('#dd').click();w.wait_for_timeout(80);assert 'bloqu' in dialogs[-1].lower();from urllib.parse import parse_qs
        q=parse_qs(urlparse(w.evaluate('window.mockDDS')).query);assert [q[k][0] for k in ('north','east','south','west')]==['.'.join(H[s]) for s in SEATS]
        # Clipboard : succès, rejet de permission et API indisponible.
        w.evaluate('()=>{Object.defineProperty(navigator,"clipboard",{configurable:true,value:{writeText:s=>{window.copied=s;return Promise.resolve()}}})}');w.locator('#cb').click();w.get_by_text('✓ Copié !').wait_for();assert w.evaluate('window.copied')==PBN_EXPECTED
        for expr in ['{writeText:()=>Promise.reject(new Error("denied"))}','undefined','{writeText:()=>{throw new Error("denied")}}']:
            w.evaluate('(value)=>Object.defineProperty(navigator,"clipboard",{configurable:true,value})',None) if expr=='undefined' else w.evaluate('()=>Object.defineProperty(navigator,"clipboard",{configurable:true,value:'+expr+'})')
            w.locator('#cb').click();w.get_by_text('PBN sélectionné',exact=False).wait_for();assert w.evaluate('String(window.getSelection())')==PBN_EXPECTED
        assert not errors,errors;w.close()
        # Export majuscules déjà valides et vraies chicanes : préserver les formats existants.
        for variant in ('upper','void'):
            load(variant)
            with page.expect_popup() as pp:page.locator('#run').click()
            p2=pp.value;p2.locator('#pbn').wait_for();txt=p2.locator('#pbn').inner_text();expect=PBN_EXPECTED if variant=='upper' else PBN_EXPECTED.replace(EXPECTED,'N:'+' '.join('.'.join(RANKS if k==j else '' for k in range(4)) for j in range(4)))
            assert txt==expect,(variant,txt,expect);p2.close();assert not errors,errors
        # Popup bloqué : export local direct, aucun accès FFB/DDS et aucun plantage.
        for stub in ['()=>null','()=>{throw new Error("blocked")}','()=>({closed:true})']:
            load();page.evaluate('()=>{window.open='+stub+'}');
            with page.expect_download() as dd:page.locator('#run').click()
            assert Path(dd.value.path()).read_text()==PBN_EXPECTED;assert 'bloqu' in dialogs[-1].lower();assert not errors,errors
        load();page.evaluate('()=>{window.open=()=>null;window.URL.createObjectURL=()=>{throw new Error("blocked")}}');page.locator('#run').click();page.wait_for_timeout(80);assert 'impossible' in dialogs[-1].lower();assert not errors,errors
        for variant in ('duplicate','missing','discordant'):
            load(variant);page.evaluate('()=>{window.open=()=>{throw new Error("must not open invalid deal")}}');page.locator('#run').click();page.wait_for_timeout(80);assert dialogs and 'annul' in dialogs[-1].lower();assert not errors,errors
        # Le nouveau favori principal télécharge exactement le même PBN, sans popup,
        # sans dépendance au réglage des popups et sans deuxième clic.
        if direct_href!=href:
            downloads=[];popups=[];page.on('download',lambda d:downloads.append(d));page.on('popup',lambda w:popups.append(w))
            for width in (1280,375,320):
                page.set_viewport_size({'width':width,'height':800})
                for variant in ('lower','upper','void','double','redouble','noresult','noboard'):
                    load(variant,direct=True);before=len(downloads);url=page.url
                    page.evaluate('()=>{window.open=()=>{throw new Error("must not open a popup")}}')
                    with page.expect_download() as dw:page.locator('#run').click()
                    d=dw.value;expected=PBN_EXPECTED
                    if variant=='void':expected=expected.replace(EXPECTED,'N:'+' '.join('.'.join(RANKS if k==j else '' for k in range(4)) for j in range(4)))
                    if variant=='double':expected=expected.replace('[Contract "3NT"]','[Contract "4SX"]')
                    if variant=='redouble':expected=expected.replace('[Contract "3NT"]','[Contract "4HXX"]')
                    if variant=='noresult':expected=expected.split('\n[Contract')[0]
                    name={'double':'4PX-1.pbn','redouble':'4CXX+1.pbn','noresult':'donne-1.pbn'}.get(variant,'3SA=.pbn')
                    assert d.suggested_filename==name,(variant,d.suggested_filename,name)
                    assert Path(d.path()).read_bytes()==expected.encode(),variant
                    page.wait_for_timeout(120)
                    assert len(downloads)==before+1 and not popups and not dialogs and not errors and page.url==url,(variant,downloads,popups,dialogs,errors)
            for variant in ('duplicate','missing','discordant','vuldiscordant','noboardmissing'):
                load(variant,direct=True);before=len(downloads);page.locator('#run').click();page.wait_for_timeout(120)
                assert dialogs and 'annul' in dialogs[-1].lower() and len(downloads)==before and not popups and not errors,variant
            load(direct=True);before=len(downloads);page.evaluate('()=>{window.URL.createObjectURL=()=>{throw new Error("blocked")}}');page.locator('#run').click();page.wait_for_timeout(120)
            assert 'téléchargement impossible' in dialogs[-1].lower() and len(downloads)==before and not popups and not errors
            print('PASS: direct 21 fichiers exacts, 5 validations, échec explicite, aucun popup ou seconde action')
        assert not network,network;print('PASS: bookmarklet réel, casse/10, téléchargement normal & fallback, URL DDS interceptée, clipboard success/reject/missing/throw, validation 52 cartes et zones, zéro réseau externe.');browser.close()
finally:srv.shutdown()
