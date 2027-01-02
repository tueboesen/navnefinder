"""Phones without a connection, servers without a memory, new names and new versions."""
import shutil
from common import *
from playwright.sync_api import sync_playwright
def pick_file(g,button,f):
    with g.expect_file_chooser() as c: g.click(button)
    c.value.set_files(str(f))
KEYS={'yes':'ArrowRight','no':'ArrowLeft','maybe':'ArrowUp'}
data=pathlib.Path(tempfile.mkdtemp(dir=OUT));[shutil.copy(P/'data'/f,data) for f in ('names.tsv','births.tsv','origins.jsonl','bearers.jsonl')]
names=read(server.Names(data));db=OUT+'/sync.db';srv=serve(names,db);U=srv.url;port=srv.server_address[1]
def swipe(g,votes):
    """Answers the cards on screen; returns their names."""
    seen=[]
    for v in votes:
        n=g.inner_text('.card:not(.fly) .name');seen.append(n);g.keyboard.press(KEYS[v]);end=time.time()+4
        g.wait_for_timeout(60);[g.keyboard.press('Escape') for _ in range(g.locator('.agree').count())]
        while time.time()<end and (g.locator('.fly').count() or g.inner_text('.card .name')==n): g.wait_for_timeout(15)
    return seen
mine=lambda g:g.evaluate("import('/store.js').then(s=>{const g=s.group();return Object.fromEntries([...g.votes.get(g.me)||[]].map(([n,v])=>[n,v.vote]))})")
votes=lambda g:g.evaluate("import('/store.js').then(s=>[...s.group().votes].map(([m,v])=>[m,[...v].map(([n,x])=>[n,x.vote]).sort()]).filter(x=>x[1].length).sort((a,b)=>a[0]-b[0]))")
status=lambda g:g.evaluate("import('/store.js').then(s=>s.getStatus())")
settings=lambda g:(g.click('nav >> text=Indstillinger'),g.wait_for_selector('.state'))
ready=lambda g:g.evaluate("navigator.serviceWorker.ready.then(()=>caches.keys()).then(k=>k.length)")
with sync_playwright() as p:
    b=chrome(p);a=phone(b,locale='da-DK');start(a,U);z=phone(b,locale='da-DK');join(z,a)
    sync(a);until(lambda:len(a.evaluate("import('/store.js').then(s=>s.me().members)"))==2,'A learns that B joined',a);until(lambda:ready(a) and ready(z),'the app is kept on the phone',a)
    # both offline before they start
    for g in (a,z): g.context.set_offline(True)
    va=swipe(a,['yes','no','maybe','no']*5);vz=swipe(z,['no','yes','no','maybe']*5)
    check(len(set(va+vz))==40,'offline, the two are never shown the same name');check(len(mine(a))==20,'all answers are there')
    a.wait_for_timeout(1500);until(lambda:'venter på forbindelse' in a.inner_text('.top'),'the page says answers are waiting',a);a.click('.held');until(lambda:a.evaluate("document.getElementById('sync')?.getBoundingClientRect().top") in range(-40,60) or abs(a.evaluate("document.getElementById('sync')?.getBoundingClientRect().top??999"))<60,'and leads to the sync settings',a);a.click('text=English');a.wait_for_timeout(200);check(a.evaluate("document.getElementById('main').scrollTop")>300,'changing the language stays where you were');a.click('text=Dansk');a.click('nav >> text=Navne');a.wait_for_selector('.card');a.screenshot(path='1.png')
    a.reload();a.wait_for_selector('.card');check(len(mine(a))==20,'opened again without a connection: nothing lost');check(a.inner_text('.card .name') not in va,'and going on where it stopped')
    a.click('.card .info');a.wait_for_selector('dialog[open]');a.click('dialog >> text=Popularitet');a.click('dialog >> text=Luk');check(True,'about a name works offline')
    for g in (a,z): g.context.set_offline(False)
    until(lambda:status(a)['waiting']==0 and status(z)['waiting']==0,'sent by itself when the connection returns',a);sync(a);sync(z);check(votes(a)==votes(z) and sum(len(v) for _,v in votes(a))==40,'both phones have everything')
    # confirming what the other liked
    liked=[n for n,v in mine(a).items() if v!='no'];left=[n for n,v in mine(a).items() if v=='no'];cards=set()
    for _ in range(30): cards|={c['name'] for c in api(z,'next')['cards']}
    check(cards&set(liked) and not cards&set(left),'B gets names A liked, never those A turned down')
    api(z,'vote',{'name':liked[0],'vote':'yes'});api(a,'vote',{'name':liked[0],'vote':'yes'});z.evaluate("0");sync(z);sync(a);sync(z);until(lambda:'enige om' in a.inner_text('#toast') or 'enige om' in z.inner_text('#toast'),'a match shows on the phone',a)
    # changed on two phones of the same person: the newest wins everywhere
    a2=phone(b,locale='da-DK');use(a2,invite(a,kind='device'));check(mine(a2)==mine(a),'a new phone gets all my answers')
    for g in (a,a2): g.context.set_offline(True)
    api(a,'vote',{'name':'Aksel','vote':'yes'});a.wait_for_timeout(50);api(a2,'vote',{'name':'Aksel','vote':'no'})
    for g in (a2,a): g.context.set_offline(False);
    sync(a2);sync(a);sync(a2);check(mine(a)['Aksel']==mine(a2)['Aksel']=='no','the newest answer wins on both')
    # two tabs
    t2=page(a.context);t2.goto(U);t2.wait_for_selector('.card');api(t2,'vote',{'name':'Birk','vote':'yes'});until(lambda:mine(a).get('Birk')=='yes','another tab follows',a);t2.close()
    # filters: the one who made the group decides
    z.click('nav >> text=Regler');z.wait_for_selector('.pick');check(z.locator('.pick .switch:not([disabled])').count()==0 and not z.locator('.btn.add').count(),'B cannot change the filters');z.screenshot(path='2.png')
    a.click('nav >> text=Regler');a.locator('.pick',has_text='korte').locator('.switch').click();until(lambda:status(a)['waiting']==0,'filters are sent',a);sync(z);until(lambda:z.locator('.pick',has_text='korte').locator('.switch').is_checked(),'and show up at B',z)
    z.click('.seg.four >> text=Alfabetisk');z.wait_for_timeout(200);sync(z);sync(a);check(a.evaluate("import('/store.js').then(s=>s.group().members.map(m=>m.order))")==['random','alphabet'],'the order is personal, and known to the other phone')
    a.locator('.pick',has_text='korte').locator('.switch').click();a.wait_for_timeout(200)
    # how it is from the start: after 10 names or a minute
    logged=lambda:len(srv.app.all('SELECT 1 FROM log'));q=phone(b,locale='da-DK');q.clock.install();start(q,U,'Eva');sync(q);check((status(q)['every'],status(q)['names'])==(1,10),'the default');n=logged()
    for x in ('Aage','Abel','Adam','Adrian','Albert','Alex','Alf','Anton','Arne'): api(q,'vote',{'name':x,'vote':'no'})
    q.clock.run_for(5000);q.wait_for_timeout(300);check(logged()==n and status(q)['answered']==9,'nine names wait');api(q,'vote',{'name':'Arthur','vote':'no'});q.clock.run_for(1500);until(lambda:logged()==n+10 and status(q)['waiting']==0,'the tenth sends them all',q)
    api(q,'vote',{'name':'Asger','vote':'no'});q.clock.run_for(50000);q.wait_for_timeout(300);check(logged()==n+10,'one waits for 50 seconds');q.clock.run_for(12000);until(lambda:logged()==n+11 and status(q)['waiting']==0,'but not for more than a minute',q)
    settings(q);check(q.input_value('select')=='names 10' and 'Efter 10 navne eller 1 minut' in q.inner_text('select'),'and that is what the page says');q.click('nav >> text=Navne');q.wait_for_selector('.card')
    # leaving with answers that aren't sent
    def leave(how,what):
        n=logged();q.keyboard.press('ArrowRight');until(lambda:status(q)['waiting']==1,f'{what}: one is waiting',q);how();until(lambda:logged()==n+1,f'{what}: it is sent on the way out')
    leave(lambda:q.goto(U+'privacy'),'another page');q.goto(U);q.wait_for_selector('.card');sync(q);leave(lambda:q.close(),'closing the page')
    q=page(b.contexts[-1]);q.goto(U);q.wait_for_selector('.card');sync(q);settings(q);q.select_option('select','every null');check(q.locator('text=Det sker også, når du åbner').is_hidden(),'by hand only: no promise of more');q.click('nav >> text=Navne');q.wait_for_selector('.card')
    n=logged();q.keyboard.press('ArrowRight');until(lambda:status(q)['waiting']==1,'one is waiting',q);q.goto(U+'privacy');q.wait_for_timeout(700);check(logged()==n,'and then nothing is sent on the way out');q.context.close()
    # by hand only
    settings(a);a.select_option('select','every null');n=len(srv.app.all('SELECT 1 FROM log'));api(a,'vote',{'name':'Dan','vote':'no'});a.wait_for_timeout(1600);check(len(srv.app.all('SELECT 1 FROM log'))==n,'nothing is sent unasked');rows=lambda:a.locator('.state dd').all_inner_texts();check(rows()[1]=='1','the page tells how many names were answered since')
    old=status(a)['synced'];a.screenshot(path='3.png',full_page=True);a.click('text=Synkronisér nu');until(lambda:rows()==['nu','0'] and status(a)['synced']>old,'until asked to',a)
    # an interval: waits, survives a restart of the app, and catches up when the time has come
    AGE="m=>new Promise(r=>{const q=indexedDB.open('navnefinder');q.onsuccess=()=>{const d=q.result,x=d.transaction('kv','readwrite'),k=x.objectStore('kv'),g=k.get('session');g.onsuccess=()=>{g.result.synced-=m*60000;k.put(g.result,'session')};x.oncomplete=()=>{d.close();r()}}})"
    a.select_option('select','every 60');n=len(srv.app.all('SELECT 1 FROM log'));api(a,'vote',{'name':'Erik','vote':'no'});a.wait_for_timeout(1500);check(len(srv.app.all('SELECT 1 FROM log'))==n,'every hour: not at once');a.reload();a.wait_for_selector('.card');until(lambda:len(srv.app.all('SELECT 1 FROM log'))==n+1,'but when leaving',a);sync(a);a.evaluate(AGE,50);a.reload();a.wait_for_selector('.card');a.wait_for_timeout(1500);check(status(a)['every']==60,'the interval is remembered');settings(a);check(rows()==['for 50 minutter siden','0'],f'and says how old it is: {rows()}')
    a.evaluate(AGE,15);a.reload();a.wait_for_selector('.card');settings(a);until(lambda:rows()[0]=='nu','but it looks for news after 65',a);a.select_option('select','every 0')
    # after a number of names
    a.select_option('select','names 5');sync(a);logged=lambda:len(srv.app.all('SELECT 1 FROM log'));n=logged()
    for x in ('Aage','Abel','Adam','Aage','Adrian'): api(a,'vote',{'name':x,'vote':'no'})
    a.wait_for_timeout(1600);check(logged()==n and rows()[1]=='4','after 5 names: not after 4');api(a,'vote',{'name':'Albert','vote':'no'});until(lambda:logged()==n+6 and rows()[1]=='0','but after the fifth, all at once',a);a.wait_for_timeout(300);api(a,'vote',{'name':'Alex','vote':'no'});a.wait_for_timeout(1600);check(logged()==n+6,'then it counts from the start')
    a.reload();a.wait_for_selector('.card');until(lambda:logged()==n+7,'opening the app sends the rest',a);settings(a);check(a.input_value('select')=='names 5' and a.locator('option').count()==10,'the choice is remembered');a.select_option('select','every 1');n=logged();api(a,'vote',{'name':'Alf','vote':'no'});a.wait_for_timeout(1500);check(logged()==n and status(a)['names']==0,'every minute: not at once');a.evaluate(AGE,2);a.reload();until(lambda:logged()==n+1,'but when it has passed',a);a.wait_for_selector('.card');settings(a);a.select_option('select','every 0')
    settings(a);a.select_option('select','every 0')
    # backup
    with a.expect_download() as d: a.click('text=Gem gruppen i en fil')
    d.value.save_as(OUT+'/copy.json');copy=json.load(open(OUT+'/copy.json'));before=mine(a);check(copy['format']==2 and [m['nickname'] for m in copy['members']]==['Ann','Ben'] and {x[1] for x in copy['members'][0]['answers']}>=set(before),'backup has the group with my answers')
    # the server puts an old copy of its database back
    sync(a);sync(z);srv.app.db.execute("DELETE FROM log WHERE rev>20");srv.app.db.commit();n=srv.app.one('SELECT count(*) FROM log')[0];sync(a);sync(z);sync(a);check(srv.app.one('SELECT count(*) FROM log')[0]>n and mine(a)==before and votes(a)==votes(z),'lost answers come back from the phones');until(lambda:srv.app.one('SELECT count(*) FROM log')[0]>=sum(len(v) for _,v in votes(a)),'all of them',a)
    # new names: one is gone, one is new
    gone=next(n for n,v in before.items() if v=='yes');rows=(data/'names.tsv').read_text().splitlines();(data/'names.tsv').write_text('\n'.join([r for r in rows if r.split('\t')[0]!=gone]+['Aaanyt\tM'])+'\n');(data/'removed.tsv').write_text(gone+'\n');stop(srv)
    z.context.set_offline(True);api(z,'vote',{'name':gone,'vote':'yes'})  # B answers the name after it is gone
    srv=serve(server.Names(data),db,port);a.click('nav >> text=Navne');sync(a);until(lambda:a.evaluate("import('/store.js').then(s=>s.group().names.index.has('Aaanyt'))"),'the new list arrives by itself',a);until(lambda:'Nye navne: 1. Udgået: 1.' in a.inner_text('#toast'),'and is told',a);a.screenshot(path='4.png')
    check(mine(a)==before,'answers are untouched');a.click('nav >> text=Status');until(lambda:gone in a.inner_text('main') and 'Ikke længere godkendt' in a.inner_text('main'),'a liked name that is gone is listed',a);z.context.set_offline(False);sync(z);sync(a);check(any(n==gone and v=='yes' for m,l in votes(a)[1:] for n,v in l),'an answer from a phone with the old list is kept too')
    # a new version of the app
    old=server._build;server._build=lambda:'newversion00';a.reload();a.wait_for_selector('.card');until(lambda:a.evaluate("caches.keys()")==['navnefinder-newversion00'],'a new version replaces the old',a);a.reload();a.wait_for_selector('.card');check(mine(a)==before,'and the answers stay');server._build=old
    srv.app.sync,keep=(lambda me,body:(_ for _ in ()).throw(server.ApiError(426,'update'))),srv.app.sync;a.click('nav >> text=Navne');api(a,'vote',{'name':'Villads','vote':'yes'});check(sync(a)['error']=='update' and status(a)['waiting']==1,'a server too new for the app: answers wait');srv.app.sync=keep;sync(a);check(status(a)['waiting']==0,'and are sent after the update')
    # the browser threw our data away, but is still logged in (from a page without the app, which would reload itself)
    before=mine(a);a.goto(U+'privacy');a.evaluate("new Promise(r=>{const q=indexedDB.deleteDatabase('navnefinder');q.onsuccess=()=>r('gone');q.onerror=q.onblocked=()=>r('kept')})")=='gone' or check(False,'the data is deleted');a.goto(U);a.wait_for_selector('.card');check(mine(a)==before,'everything comes back from the server')
    # the server lost the group altogether
    srv.app.db.execute('DELETE FROM groups');srv.app.db.commit();sync(a);check(status(a)['lost'] and mine(a)==before,'the group is gone from the server: my answers stay');a.click('nav >> text=Navne');a.wait_for_selector('.card');swipe(a,['yes']);before=mine(a);check(True,'and I can go on');a.click('nav >> text=Indstillinger');a.locator('button:text("Start en ny gruppe")').scroll_into_view_if_needed();a.screenshot(path='5.png')
    a.click('button:text("Start en ny gruppe med mine svar")');a.click('button:text-is("Drengenavn")');a.fill('input[type=text]','Ann');a.click('text=Start en gruppe');through(a);sync(a);check(mine(a)==before and srv.app.one('SELECT count(*) FROM log')[0]>=len(before),'they move to a new group')
    # a backup file from the first version, into another group
    c=phone(b,locale='da-DK');c.goto(U);load=lambda f:pick_file(c,'text=Indlæs en gemt gruppe',f);load(P/'README.md');until(lambda:'ikke en kopi' in c.inner_text('#toast'),'other files are refused',c);one=json.loads((P/'tests/old/backup-2.json').read_text());one.update(me=1,owner=1,filters={'standard':['rare'],'own':[]},members=one['members'][:1]);old=pathlib.Path(OUT,'one.json');old.write_text(json.dumps({**one,'format':1}));load(old);until(lambda:'ikke en kopi' in c.inner_text('#toast'),'and files in another format',c);old.write_text(json.dumps(one));load(old);c.wait_for_selector('.person');c.click('form .btn.main');c.wait_for_selector('.people-list');check(mine(c)=={'Aksel':'yes','Birk':'no'} and c.evaluate("import('/store.js').then(s=>s.me().filters.standard)")==['rare'],'a saved group of one comes back, with its filters');check(not c.locator('text=Indlæs en gemt gruppe').count(),'loading is only on the start page');c.set_viewport_size({'width':320,'height':568});check(c.evaluate("(m=>m.scrollWidth<=m.clientWidth)(document.getElementById('main'))"),'settings fit 320px');check(c.evaluate("[...document.querySelectorAll('nav button')].every(b=>b.scrollWidth<=b.clientWidth)&&document.querySelector('nav').scrollWidth<=320"),'the tabs fit 320px');c.screenshot(path='6.png',full_page=True);c.click('nav >> text=Indstillinger');c.wait_for_selector('.people-list');check(c.evaluate("(m=>m.scrollWidth<=m.clientWidth)(document.getElementById('main'))"),'group page fits 320px');c.screenshot(path='7.png')
    # undo
    u=phone(b,locale='da-DK');start(u,U,'Una');order=[]
    for k in ('ArrowLeft','ArrowRight','ArrowUp','ArrowLeft','ArrowRight','ArrowUp','ArrowLeft'): order+=swipe(u,[{v:k2 for k2,v in KEYS.items()}[k]])
    upcoming=u.inner_text('.card .name');u.click('nav >> text=Søg');u.fill('input[type=search]',order[-1]);u.locator('.found li',has=u.locator(f'text="{order[-1]}"')).first.locator('.yes').click();until(lambda:mine(u)[order[-1]]=='yes','an answer is changed in search',u)
    u.click('nav >> text=Navne');u.wait_for_selector('.card');back=[]
    while u.locator('text=Fortryd').is_visible() and len(back)<9:
        was=u.inner_text('.card .name');u.click('text=Fortryd');end=time.time()+4
        while time.time()<end and u.inner_text('.card .name')==was: u.wait_for_timeout(15)
        back.append(u.inner_text('.card .name'))
    check(back==order[-2:1:-1],f'undo goes back through the last five, but not one changed since ({len(back)})');check(set(mine(u))=={order[0],order[1],order[-1]},'and withdraws the answers');check(swipe(u,['no']*4)==back[::-1] and u.inner_text('.card .name')==upcoming,'then they come again in the same order')
    # a server that takes a start code
    srv2=serve(names,start_codes=True,places=1,admin_password='x');first=srv2.app.admin({'password':'x','start':'Dea'},'t')['new_start']['code'];d=phone(b,locale='da-DK');d.goto(srv2.url);check(not d.locator('input').count(),'the first page asks nothing');d.click('text=Start en gruppe');d.click('button:text-is("Drengenavn")');d.fill('input[type=text]','Dea');box=d.get_by_label('Startkode');box.wait_for()
    d.screenshot(path='8.png');box.fill('nej');d.click('text=Start en gruppe');until(lambda:'Startkoden virker ikke' in d.inner_text('#toast'),'a wrong code is refused',d);box.fill(first.lower());d.click('text=Start en gruppe');d.wait_for_selector('.pick');check(d.inner_text('h1')=='Regler','a new group starts with the rules');[d.locator('.pick',has_text=x).locator('.switch').click() for x in ('i brug nu','sjældne')];until(lambda:'Næste (1.' in d.inner_text('.stick') or 'Næste (2.' in d.inner_text('.stick'),'and counts as they are chosen',d);d.screenshot(path='11.png')
    d.click('.stick .btn');d.wait_for_selector('.people-list');d.screenshot(path='12.png');check(d.evaluate("import('/store.js').then(s=>s.me().filters.standard)")==['rare'],'then the group page');d.click('text=Begynd at vælge navne');d.click('dialog >> text=Spring over');d.wait_for_selector('.card');d.click('nav >> text=Regler');until(lambda:'Vis navne' in d.inner_text('.stick'),'after that the rules lead to the names',d);d.click('.stick .btn');d.wait_for_selector('.card')
    e=phone(b,locale='da-DK');join(e,d,'Eva');check(True,'joining takes no code');e.click('nav >> text=Indstillinger');e.wait_for_selector('.people-list');check(not e.locator('text=Invitér en person').count() and not e.locator('.people-list').first.locator('button').count(),'only the owner can invite and change people');check(not e.locator('input[name=reveal]').count() and 'Dea bestemmer det' in e.inner_text('main'),'B sees when answers show, but cannot change it');e.locator('text=Dea bestemmer det').scroll_into_view_if_needed();e.screenshot(path='10.png')
    d.on('dialog',lambda x:x.accept());d.click('nav >> text=Indstillinger');d.check('input[value=always]');sync(d);sync(e);until(lambda:e.evaluate("import('/store.js').then(s=>s.me().reveal)")=='always' and 'Altid' in e.inner_text('main'),'the owner changes it for both, and the page follows',e)
    b.close()
print('ERRORS',[e for e in errs if '426' not in e and '403' not in e])
