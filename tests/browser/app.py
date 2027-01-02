"""The pages as the Android app shows them: packed by tools/pack.py, at the app's own address, with the server elsewhere.
What the app itself does (android/) is replaced by a stand-in that notes what it was asked."""
import mimetypes,subprocess
from common import *
from playwright.sync_api import sync_playwright
subprocess.run([sys.executable,'-B',str(P/'tools/pack.py'),OUT+'/web'],check=True);HOME='https://appassets.androidplatform.net/'
names=read(server.Names(P/'data'));srv=serve(names);other=serve(names);U=srv.url;S=U.rstrip('/')
CSP="default-src 'self'; connect-src 'self' https: http://127.0.0.1:*; frame-ancestors 'none'; base-uri 'none'" # as in MainActivity.kt, and the test server
served=[]
def pages(r):
    path=r.request.url.removeprefix(HOME).split('?')[0].split('#')[0] or 'index.html';f=pathlib.Path(OUT,'web',path);served.append(path)
    if not f.is_file(): return r.fulfill(status=404,body='')
    r.fulfill(status=200,body=f.read_bytes(),headers={'Content-Type':{'.js':'text/javascript','.svg':'image/svg+xml'}.get(f.suffix) or mimetypes.guess_type(f.name)[0] or 'text/plain; charset=utf-8','Content-Security-Policy':CSP})
def app(b,start=S,**k):
    c=b.new_context(viewport={'width':375,'height':667},device_scale_factor=2,locale='da-DK',**k);c.set_default_timeout(6000);c.route(HOME+'**',pages)
    c.add_init_script("globalThis.asked=[];globalThis.NavnefinderAndroid={device:()=>'Anns phone (Google Pixel 8)',link:()=>{const l=sessionStorage.getItem('link')??'';sessionStorage.removeItem('link');return l},server:()=>%s,share:(a,b)=>asked.push(['share',a,b]),copy:(a)=>asked.push(['copy',a]),save:(a,b)=>asked.push(['save',a,b]),bars:(a,b)=>{globalThis.bars=[a,b]},buzz:(a)=>{globalThis.felt=(globalThis.felt??[]).concat(a)}}"%json.dumps(start));return page(c)
toast=lambda g:g.inner_text('#toast');me=lambda g:api(g,'me');back=lambda g:g.evaluate('navnefinderBack()');cookies=[]
with sync_playwright() as p:
    b=p.chromium.launch(channel=os.environ.get('CHANNEL','chrome'),args=['--disable-features=LocalNetworkAccessChecks,BlockInsecurePrivateNetworkRequests'])
    a=app(b);a.on('request',lambda r:cookies.append((r.url,r.headers.get('cookie'),'authorization' in r.headers)) if r.url.startswith(S) else None)
    a.goto(HOME);a.wait_for_selector('.logo');check(S[7:] not in a.inner_text('#main') and 'https://' not in a.inner_text('#main') and not a.locator('input').is_visible(),'nothing about servers to understand');check('rigtige server' not in a.inner_text('#main'),'nor here');a.screenshot(path='1.png')
    check(not back(a),'nothing to go back from: Android closes it');a.click('text=Jeg har en invitation');check(back(a) and a.locator('text=Start en gruppe').count()==1,'back to the start')
    start(a,HOME);check(a.locator('.card').count()==1,'a group from the app');check(not [u for u,*_ in cookies if '/data/' in u] and 'data/names' in served,'the names come with the app')
    check(all(not c for _,c,_ in cookies) and [x for u,_,x in cookies if u.endswith('/api/sync')][-1] and not a.context.cookies(),'logged in by token, no cookie')
    check(not a.evaluate("navigator.serviceWorker.getRegistrations().then(r=>r.length)"),'no service worker')
    a.click('.card button[aria-label^="Om"]');a.wait_for_selector('.about');back(a);until(lambda:not a.locator('dialog').count(),'back closes what is open',a)
    a.keyboard.press('ArrowRight');a.wait_for_timeout(200);check(a.evaluate('globalThis.felt')==[False] and a.evaluate('globalThis.bars').__len__()==2 and a.evaluate('globalThis.bars')[0]!=a.evaluate('globalThis.bars')[1],'the phone is asked for a small tap, and to colour its bars');sync(a);a.reload();a.wait_for_selector('.card');check(len(a.evaluate("import('/store.js').then(s=>JSON.parse(s.backup()).members[0].answers)"))==1,'kept after starting again')
    a.click('nav >> text=Indstillinger');a.wait_for_selector('.people-list');check(S[7:] not in a.inner_text('#main'),'nor in the settings');a.click('.server summary');check(S[7:] in a.inner_text('#main') and 'forlad gruppen først' in a.inner_text('#main') and not a.locator('text=Brug en anden server').count(),'the server stays while there is a group')
    hrefs=a.evaluate("[...document.querySelectorAll('a')].map(x=>x.href)");check(S+'/source' in hrefs and not [x for x in hrefs if x.startswith(HOME)],'links go to the server, not into the app');check(not a.locator('text=Læg appen').count(),'nothing about installing')
    a.click('text=Gem gruppen i en fil');kind,name,text=a.evaluate('asked.pop()');check(kind=='save' and name.startswith('navnefinder-') and json.loads(text)['app']=='navnefinder','Android saves the file')
    # somebody on the web joins, by a link from the app, and a second phone with the app
    a.click('text=Invitér');a.wait_for_selector('dialog[open]');a.screenshot(path='2.png');check(back(a),'back from inviting')
    link=invite(a,'Ben');check(link.startswith(S+'/#invite='),'links lead to the server');w=phone(b,locale='da-DK');use(w,link);check([x['nickname'] for x in me(w)['people']]==['Ann','Ben'],'the web joins from the app');check(len(w.context.cookies())==1,'which still has its cookie')
    api(w,'vote',{'name':'Aksel','vote':'yes'});sync(w);sync(a);check(sorted(a.evaluate("import('/store.js').then(s=>JSON.parse(s.backup()).members.map(m=>m.answers.length))"))==[1,1],'answers go both ways')
    # a link that is tapped, or scanned with the camera: with the app closed, and with it open
    scan=lambda g,l:g.evaluate("l=>sessionStorage.setItem('link',l)",l);n=app(b);n.goto(HOME);n.wait_for_selector('.logo');scan(n,invite(a,'Cat'));n.reload();n.wait_for_selector('text=Cat');check(True,'a scanned invitation opens in the app')
    n.click('text=Tilbage');n.click('text=Jeg har en invitation');check('telefonens kamera' in n.inner_text('#main'),'and the app says that it can');scan(n,invite(a,'Dan'));n.evaluate('navnefinderOpen()');n.wait_for_selector('text=Dan');n.locator('main button.btn.main').click();n.wait_for_selector('.card');check(me(n)['nickname']=='Dan','also while it is open')
    n.click('.card .info');scan(n,invite(a,'Eva'));n.evaluate('navnefinderOpen()');n.wait_for_selector('text=Eva');check(not n.locator('dialog').count() and me(n)['nickname']=='Dan','nobody leaves a group without being asked')
    n.reload();n.wait_for_selector('.card');check(True,'and the link is only used once');n.context.close();[api(a,'remove',{'member':x['id']}) for x in me(a)['people'] if x['nickname'] in('Cat','Dan','Eva')];sync(a)
    # the web's own group on the phone as one more device, with another server set at first
    d=api(w,'invite',{'kind':'device'})['link'];c=app(b,other.url.rstrip('/'));c.goto(HOME);c.click('text=Jeg har en invitation');c.fill('input[type=text]',d);c.click('button:text-is("Fortsæt")');c.wait_for_selector('text=Ben');c.locator('main button.btn.main').click();c.wait_for_selector('.card')
    check(me(c)['id']==me(w)['id'] and c.evaluate("import('/place.js').then(p=>p.server())")==S,'a link for another device also sets the server');sync(w);check("Anns phone (Google Pixel 8), app" in [x['device'] for x in me(w)['devices']],'and is on the list of devices')
    o=phone(b,locale='da-DK');start(o,other.url,'Ola');far=invite(o,'Eva');c.click('nav >> text=Indstillinger');c.goto(HOME);c.wait_for_selector('.card')
    check(c.evaluate("import('/place.js').then(p=>p.server())")==S,'and it is kept')
    # choosing a server
    n=app(b,'');n.goto(HOME);n.wait_for_selector('.logo');n.screenshot(path='3.png');check(n.locator('input[placeholder="https://"]').is_visible(),'without a server one is asked for')
    def choose(x): n.fill('input[placeholder="https://"]',x);n.click('text=Brug serveren')
    choose('ikke en adresse');until(lambda:'gyldig adresse' in toast(n),'not an address',n);choose('http://127.0.0.1:9');until(lambda:'ingen Navnefinder' in toast(n),'nobody there',n);choose(S);until(lambda:not n.locator('input[placeholder="https://"]').is_visible(),'a server is chosen',n);n.click('text=Brug en anden server');check(S[7:] in n.inner_text('#main') and n.locator('input[placeholder="https://"]').is_visible(),'and can be changed')
    n.click('text=Jeg har en invitation');n.fill('input[type=text]',far.replace(far.split('=')[1],'A'*26));n.click('button:text-is("Fortsæt")');n.wait_for_timeout(500);check(n.evaluate("import('/place.js').then(p=>p.server())")==S,'a bad link for another server changes nothing')
    n.fill('input[type=text]',far);n.click('button:text-is("Fortsæt")');n.wait_for_selector('text=Eva');n.locator('main button.btn.main').click();n.wait_for_selector('.card');check(len(me(n)['people'])==2,'a good one does');sync(o)
    a.goto('about:blank');a.goto(HOME);a.wait_for_selector('.card');a.click('nav >> text=Indstillinger');a.wait_for_selector('.people-list')
    # out and back in, and logged out from elsewhere
    a.click('button:text-is("Forlad gruppen")');a.click('dialog >> button:text-is("Ben")') if a.locator('dialog >> button:text-is("Ben")').count() else None;a.click('dialog >> button:text-is("Forlad gruppen")');a.wait_for_selector('text=Start en gruppe');check(a.evaluate("localStorage.getItem('navnefinder-token')") is None,'leaving drops the login');sync(w)
    did=next(x for x in me(w)['devices'] if x['device']=="Anns phone (Google Pixel 8), app");api(w,'logout',{'device':did['id']});c.evaluate("import('/store.js').then(s=>s.sync(true)).catch(()=>{})");c.wait_for_selector('text=Start en gruppe');check(c.evaluate("localStorage.getItem('navnefinder-token')") is None,'logged out from another device')
    # a start link for another server, pasted where invitations are
    paid=serve(names,start_codes=True,places=1,admin_password='x');code=paid.app.admin({'password':'x','start':''},'t')['new_start']['code'];q=app(b);q.goto(HOME);q.click('text=Jeg har en invitation');q.fill('input[type=text]',paid.url+'#start='+code);q.click('button:text-is("Fortsæt")')
    q.click('button:text-is("Drengenavn")');check(q.get_by_label('Startkode').input_value()==code,'a start link brings its code');q.fill('input[type=text]','Quinn');q.click('button:text-is("Start en gruppe")');through(q);check(q.evaluate("import('/place.js').then(p=>p.server())")==paid.url.rstrip('/') and paid.app.one('SELECT count(*) FROM groups')[0]==1,'and its server')
    # a later version of the app suggests another server: whoever has a group stays, whoever has none goes along
    O=other.url.rstrip('/')
    for stays in (True,False):
        g=app(b);g.goto(HOME);g.wait_for_selector('.logo')
        if stays: start(g,HOME,'Gry')
        g.add_init_script("NavnefinderAndroid.server=()=>%s"%json.dumps(O));g.goto('about:blank');g.goto(HOME);g.wait_for_selector('.card' if stays else '.logo')
        check(g.evaluate("import('/place.js').then(p=>p.server())")==(S if stays else O),'stays at its server' if stays else 'goes along to the new one')
        if stays:
            check(me(g)['people'][0]['nickname']=='Gry','and in its group');g.click('nav >> text=Indstillinger');g.click('button:text-is("Forlad gruppen")');g.click('dialog >> button:text-is("Forlad gruppen")');g.wait_for_selector('text=Start en gruppe')
            check(g.evaluate("import('/place.js').then(p=>p.server())")==S,'also when it has left');g.screenshot(path='4.png')
    # the connection is lost after the group was made, before the phone heard of it
    l=phone(b,locale='da-DK');l.goto(paid.url);l.click('text=Start en gruppe');l.click('button:text-is("Drengenavn")');l.fill('input[type=text]','Lis');l.click('text=Få en gratis startkode');l.wait_for_selector('text=Koden er din')
    def lose(r): r.fetch();r.abort()
    l.route('**/api/create',lose,times=1);before=len(errs);l.click('button:text-is("Start en gruppe")');until(lambda:paid.app.one('SELECT count(*) FROM groups')[0]==2,'made, but the reply is lost',l);l.wait_for_timeout(300);del errs[before:];l.click('button:text-is("Start en gruppe")');through(l)
    check(paid.app.one('SELECT count(*) FROM groups')[0]==2 and paid.app.places()['used']==1,'trying again works with the same code, and leaves one group')
    b.close()
print('ERRORS',[e for e in errs if '404' not in e and '400' not in e and '403' not in e and 'ERR_UNSAFE_PORT' not in e])
