"""Inviting people, their devices, taking them out, and a group of three that is saved and loaded."""
from common import *
from playwright.sync_api import sync_playwright
names=read(server.Names(P/'data'));srv=serve(names);other=serve(names);U=srv.url
me=lambda g:g.evaluate("import('/store.js').then(s=>{const{names,...m}=s.me();return m})")
votes=lambda g:g.evaluate("import('/store.js').then(s=>{const g=s.group();return Object.fromEntries(g.people.map(m=>[m.nickname,Object.fromEntries([...g.votes.get(m.id)||[]].map(([n,v])=>[n,v.vote]))]))})")
settings=lambda g:(g.click('nav >> text=Indstillinger'),g.wait_for_selector('.people-list'))
row=lambda g,n:g.locator('.people-list').first.locator('li',has_text=n)
fits=lambda g:g.evaluate("(m=>m.scrollWidth<=m.clientWidth)(document.getElementById('main'))&&[...document.querySelectorAll('dialog')].every(d=>d.scrollWidth<=d.clientWidth)")
DB="n=>new Promise(r=>{const q=indexedDB.open('navnefinder');q.onsuccess=()=>{const a=q.result.transaction('answers').objectStore('answers').getAll();a.onsuccess=()=>{q.result.close();r(a.result.filter(x=>x.member===n).length)}}})"
def link_in(g):
    """Invites or so has opened the dialog with the link; takes it from the copy button and closes."""
    g.evaluate("window.copied=null;navigator.clipboard.writeText=async t=>{window.copied=t}");g.click('dialog >> text=Kopiér link');until(lambda:g.evaluate('window.copied'),'a link to copy',g);l=g.evaluate('window.copied');g.click('dialog >> text=Færdig');return l
def choose(g,button,file):
    with g.expect_file_chooser() as c: g.click(button)
    c.value.set_files(str(file))
with sync_playwright() as p:
    b=chrome(p);make=lambda **k:phone(b,320,640,locale='da-DK',**k);a=make();a.goto(U);a.click('text=Start en gruppe');a.click('button:text-is("Drengenavn")');a.fill('input[type=text]','Ann');a.click('text=Start en gruppe');a.click('text=Næste (')
    a.click('text=Invitér en person');a.fill('dialog input[type=text]','Ben');a.screenshot(path='1.png');check(fits(a),'inviting fits a small phone');a.check('dialog input[type=checkbox]');a.click('dialog >> text=Lav link');a.wait_for_selector('text=Link til Ben');a.click('dialog >> text=QR-kode');a.screenshot(path='2.png');check(fits(a),'so does the link');ben=link_in(a)
    until(lambda:'Inviteret, link gælder til' in row(a,'Ben').inner_text(),'Ben is shown as invited',a);check('/#invite=' in ben and ben.startswith(U),'the secret is behind the #')
    a.click('text=Invitér en person');a.fill('dialog input[type=text]','ben');a.click('dialog >> text=Lav link');until(lambda:'allerede en med det navn' in a.inner_text('#toast'),'not two with the same name',a);a.click('dialog >> text=Annullér')
    a.click('text=Begynd at vælge navne');a.wait_for_selector('dialog[open]');check('hvis du mister alle dine enheder' in a.inner_text('dialog'),'offers a recovery code');a.screenshot(path='3.png');a.click('dialog >> text=Lav en gendannelseskode');a.wait_for_selector('dialog .code');code=a.inner_text('dialog .code');check(len(code)==32 and code in __import__('urllib.parse').parse.unquote(a.get_attribute('dialog a[href^=mailto]','href')),'made here, with a mail to send');check(fits(a),'fits');a.screenshot(path='4.png');a.click('dialog >> text=Færdig');a.wait_for_selector('.card')
    z=make();z.goto(ben);z.wait_for_selector('text=Ann inviterer dig til at finde navn sammen. Du er Ben.');z.screenshot(path='5.png');check(fits(z),'the invitation fits');z.reload();z.wait_for_selector('text=Du er Ben');z.click('text=Fortsæt');z.wait_for_selector('.card');check(z.url==U,'Ben is in, and the secret out of the address')
    sync(a);until(lambda:'Ben er nu med i gruppen' in a.inner_text('#toast'),'Ann is told',a)
    x=make();x.goto(ben);until(lambda:'Linket eller koden virker ikke' in x.inner_text('#toast'),'the link works once',x)
    # Ben may invite, but not change anybody
    settings(z);z.click('text=Invitér en person');check(not z.locator('dialog input[type=checkbox]').count(),'Ben cannot pass the right on');z.fill('dialog input[type=text]','Cat');z.click('dialog >> text=Lav link');cat=link_in(z);until(lambda:row(z,'Cat').locator('button').count()==1 and not row(z,'Ann').locator('button').count(),'Ben can only change who he invited',z)
    c=make();use(c,cat);sync(z);until(lambda:not row(z,'Cat').locator('button').count(),'and no longer when she has joined',z);check('Inviteret af Ben' in row(z,'Cat').inner_text(),'everybody sees who invited her')
    for g,n,v in((a,'Aksel','yes'),(a,'Birk','no'),(z,'Aksel','yes'),(z,'Carl','maybe'),(c,'Aksel','no'),(c,'Dan','yes')): api(g,'vote',{'name':n,'vote':v})
    for g in(a,z,c,a,z): sync(g)
    want={'Ann':{'Aksel':'yes','Birk':'no'},'Ben':{'Aksel':'yes','Carl':'maybe'},'Cat':{'Aksel':'no','Dan':'yes'}};check(votes(a)==votes(z)==votes(c)==want,'all three have everything')
    dump='\n'.join(srv.app.db.iterdump());found=[dump[max(0,m.start()-40):m.end()+40] for w in('Ann','Ben','Aksel','"yes"',ben.split('=')[1],code,code.replace('-',''),a.evaluate("localStorage.getItem('navnefinder-key')"),'random','after') for m in re.finditer(re.escape(w),dump)]
    # three letters turn up by chance in the middle of what is encrypted, so those only count as a word
    chance=[f for f in found if re.search(r'[\w+/-](Ann|Ben)|(Ann|Ben)[\w+/=-]',f[30:-30])];found=[f for f in found if f not in chance]
    if chance: print('by chance:',chance)
    check(not found,f'the server has no names, answers, secrets or keys {found}')
    # devices
    settings(a);a.click('text=Tilføj en enhed');a.wait_for_selector('dialog .qr:visible');a.screenshot(path='6.png');extra=link_in(a);a2=make();a2.goto(extra);a2.wait_for_selector('text=Log ind på denne enhed som Ann.');a2.click('text=Fortsæt');a2.wait_for_selector('.card');check(votes(a2)==want,'another device has everything')
    sync(a);until(lambda:'En ny enhed er logget ind som dig' in a.inner_text('#message'),'the first one is told',a);a.click('#message >> text=Vis');until(lambda:a.locator('.people-list').nth(1).locator('li').count()==2,'both are listed',a);a.screenshot(path='7.png')
    # one that could tell less when it was added
    with srv.app.db: srv.app.db.execute('UPDATE sessions SET device=NULL')
    sync(a);sync(a);until(lambda:[x['device'] for x in me(a)['devices'] if x['this']]==['Linux, Chrome'],'a device tells by itself what it is',a)
    v=make(user_agent='Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36');v.add_init_script("Object.defineProperty(navigator,'userAgentData',{value:{getHighEntropyValues:async()=>({model:'Pixel 8',platformVersion:'16.0.0'})}})")
    v.goto(api(a,'invite',{'kind':'device'})['link']);v.locator('main button.btn.main').click();v.wait_for_selector('.card');until(lambda:'Pixel 8, Chrome' in [x['device'] for x in me(v)['devices']],'with the model, where the browser knows it',v);sync(a);settings(a);check('Tilføjet' in a.inner_text('#devices ~ .people-list'),'and when it was added');a.screenshot(path='devices.png',full_page=True);api(a,'logout',{'device':next(x['id'] for x in me(a)['devices'] if x['device']=='Pixel 8, Chrome')});v.context.close();settings(a)
    for agent,more,says in (('Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36 Edg/140.0.0.0',"{platformVersion:'15.0.0'}",'Windows 11, Edge'),('X11; Ubuntu; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0',None,'Ubuntu, Firefox'),('iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605 (KHTML, like Gecko) Version/18.0 Mobile Safari/604',None,'iPhone, Safari')):
        v=make(user_agent=f'Mozilla/5.0 ({agent}');v.add_init_script("Object.defineProperty(navigator,'standalone',{value:true})");v.add_init_script("Object.defineProperty(navigator,'userAgentData',{value:%s})"%(f'{{getHighEntropyValues:async()=>({more})}}' if more else 'undefined'))
        v.goto(api(a,'invite',{'kind':'device'})['link']);v.locator('main button.btn.main').click();v.wait_for_selector('.card');d=next(x for x in me(v)['devices'] if x['this']);check(d['device']==says,f"{says}: {d['device']!r}");api(a,'logout',{'device':d['id']});v.context.close()
    settings(a);a.on('dialog',lambda d:d.accept());z.on('dialog',lambda d:d.accept());a.click('.people-list >> text=Log ud');until(lambda:len(me(a)['devices'])==1,'logged out',a);a2.evaluate("import('/store.js').then(s=>{s.sync(true)})");a2.wait_for_selector('.logo');until(lambda:a2.evaluate("localStorage.getItem('navnefinder-key')") is None and a2.evaluate(DB,me(a)['id'])==0,'and nothing is left on it',a2)
    # the whole group to a file, by somebody who is not the owner
    settings(z)
    with z.expect_download() as d: z.click('text=Gem gruppen i en fil')
    d.value.save_as(OUT+'/group.json');file=json.load(open(OUT+'/group.json'));check({m['nickname']:len(m['answers']) for m in file['members']}=={'Ann':2,'Ben':2,'Cat':2},'the file has all three')
    # taking Cat out
    row(a,'Cat').locator('button').click();a.screenshot(path='8.png');check(fits(a),'changing a person fits');gone=next(m['id'] for m in me(a)['people'] if m['nickname']=='Cat');a.click('dialog >> text=Fjern fra gruppen');until(lambda:not row(a,'Cat').count(),'Cat is taken out',a);check('Cat' not in votes(a) and a.evaluate(DB,gone)==0,'with her answers on this phone')
    sync(z);check('Cat' not in votes(z) and z.evaluate(DB,gone)==0,'and on the others');check(srv.app.one('SELECT count(*) FROM log WHERE member_id=?',gone)[0]==0,'and on the server')
    sync(c);check(c.evaluate("import('/store.js').then(s=>s.getStatus().lost)")=='removed' and votes(c)=={'Cat':want['Cat']} and c.evaluate("localStorage.getItem('navnefinder-key')") is None,'she keeps her own answers only');settings(c);check('Du er ikke længere med i gruppen' in c.inner_text('main'),'and is told');c.screenshot(path='9.png')
    # rename, rights, new link for a lost phone, hand over
    row(a,'Ben').locator('button').click();a.fill('dialog input[type=text]','Bent');a.click('dialog >> text=Gem navnet');until(lambda:row(a,'Bent').count()==1,'renamed',a);sync(z);check(me(z)['nickname']=='Bent','for himself too')
    row(a,'Bent').locator('button').click();a.click('dialog >> text=Nyt link');a.wait_for_selector('text=Link til Bent');again=link_in(a);z2=make();use(z2,again);check(votes(z2)['Bent']==want['Ben'],'a new link brings his answers to a new phone');sync(z);until(lambda:'En ny enhed' in z.inner_text('#message'),'and his old one says so',z)
    row(a,'Bent').locator('button').click();a.click('dialog >> text=Lad Bent bestemme');until(lambda:'Bestemmer' in row(a,'Bent').inner_text() and not a.locator('.people-list').first.locator('button').count(),'Bent is in charge',a);a.click('nav >> text=Regler');a.wait_for_selector('.pick');check(not a.locator('.pick .switch:not([disabled])').count(),'so Ann can only look at the rules')
    # the owner's only phone is gone: back with the code
    r=make();r.goto(U);r.click('text=Jeg har en invitation');r.fill('input','hej');r.click('.btn.main');until(lambda:'virker ikke' in r.inner_text('#toast'),'nonsense is refused',r);r.fill('input',code);r.click('.btn.main');r.wait_for_selector('text=Velkommen tilbage, Ann.');r.click('.btn.main');r.wait_for_selector('.people-list');check(votes(r)['Ann']==want['Ann'] and me(r)['recovery'] is True,'the recovery code works, and keeps working')
    # the saved group of three becomes a new group, on another server
    n=make();n.goto(other.url);choose(n,'text=Indlæs en gemt gruppe',OUT+'/group.json');n.wait_for_selector('.person');check(n.locator('.person').count()==3 and n.locator('.person input[type=radio]').nth(1).is_checked(),'a file with three: whoever saved it is suggested');check(fits(n),'fits');n.screenshot(path='10.png',full_page=True)
    n.locator('.person input[type=radio]').nth(2).check();n.locator('.person input[type=text]').nth(0).fill('Cat');n.click('text=Start gruppen') if n.locator('text=Start gruppen').count() else n.click('form .btn.main');until(lambda:'samme navn' in n.inner_text('#toast'),'not two with the same name',n);n.locator('.person input[type=text]').nth(0).fill('Anna');n.click('form .btn.main');n.wait_for_selector('.people-list');n.screenshot(path='11.png')
    m=me(n);check([x['nickname'] for x in m['people']]==['Cat','Anna','Ben'] and m['owner']==m['id'] and m['nickname']=='Cat','Cat is in charge, Ann renamed');check(votes(n)=={'Cat':want['Cat'],'Anna':want['Ann'],'Ben':want['Ben']},"everybody's answers came along");check([x['joined'] is None for x in m['people']]==[False,True,True],'the others have not joined yet');check('Svar: 2' not in row(n,'Anna').inner_text() and 'Ikke med endnu' in row(n,'Anna').inner_text(),'and it says so')
    row(n,'Anna').locator('button').click();n.click('dialog >> text=Nyt link');n.wait_for_selector('text=Link til Anna');l=link_in(n);h=make();use(h,l);check(votes(h)==votes(n) and me(h)['nickname']=='Anna','Ann is back as Anna with all answers');api(h,'vote',{'name':'Emil','vote':'yes'});sync(h);sync(n);check(votes(n)['Anna'].get('Emil')=='yes','and the group goes on');n.reload();n.wait_for_selector('.card');sync(n);check(votes(n)['Ben']==want['Ben'],'also after opening again')
    check(n.evaluate("t=>import('/store.js').then(s=>s.readBackup(t).members.map(m=>[m.nickname,m.answers.length]))",(P/'tests/old/backup-2.json').read_text())==[['Ann',2],['Ben',2],['Cat',2]],'the first file of this kind can still be read')
    # on this phone, without somebody: save, leave, load
    settings(r);r.click('text=Forlad gruppen');r.wait_for_selector('dialog[open]');r.screenshot(path='13.png')
    with r.expect_download() as d: r.click('dialog >> button:text-is("Gem gruppen i en fil")')
    d.value.save_as(OUT+'/left.json');r.click('dialog >> text=Annullér');check(r.locator('.people-list').count()>0,'leaving can be cancelled');r.click('text=Forlad gruppen');r.click('dialog >> button:text-is("Forlad gruppen")');r.wait_for_selector('.logo')
    old=srv.app.one('SELECT count(*) FROM groups')[0];choose(r,'text=Indlæs en gemt gruppe',OUT+'/left.json');r.wait_for_selector('.person');r.locator('.person input[type=checkbox]').nth(1).uncheck();r.click('form .btn.main');r.wait_for_selector('.people-list');check([x['nickname'] for x in me(r)['people']]==['Ann'] and votes(r)=={'Ann':want['Ann']} and srv.app.one('SELECT count(*) FROM groups')[0]==old+1,'a new group without Bent; the old one is still there')
    # somebody the server no longer lets in can leave too
    settings(c);c.click('text=Forlad gruppen');c.click('dialog >> button:text-is("Forlad gruppen")');c.wait_for_selector('.logo');check(c.locator('text=Indlæs en gemt gruppe').count()==1,'who was taken out can leave, and load a file')
    # iPhone
    i=phone(b,locale='da-DK',user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605 Version/18.0 Safari/604');i.goto(invite(r,'Ib'));i.wait_for_selector('text=På iPhone skal appen først');i.screenshot(path='12.png');i.click('text=Fortsæt her i Safari');i.wait_for_selector('.card');check(True,'on an iPhone it says to install first')
    # the last phone of the owner leaves
    settings(r);r.click('text=Forlad gruppen');r.click('dialog >> button:text-is("Forlad gruppen")');r.wait_for_selector('.logo');sync(i);check(me(i)['owner']==me(i)['id'],'leaving hands the group over')
    b.close()
print('ERRORS',[e for e in errs if '404' not in e and '400' not in e and '403' not in e])
