import sys,time
from common import *
from playwright.sync_api import sync_playwright
names=read(server.Names(P/'data'));srv=serve(names);U=srv.url;app=srv.app
boys=sorted((n.name for n in names.list if n.gender!='F'),key=server.alphabetical);fmt=lambda x:f'{x:,}'.replace(',','.')
with sync_playwright() as p:
    b=chrome(p)
    make=lambda **k:phone(b,**k)
    a=make(locale='da-DK');a.goto(U);a.click('text=Start en gruppe');a.click('button:text-is("Drengenavn")');a.fill('input[type=text]','Ann');a.click('text=Start en gruppe');through(a)
    code=a.evaluate("import('/store.js').then(s=>s.me().code)")
    z=make(locale='en-GB',color_scheme='dark');z.goto(U+'#join='+code);z.click('text=I am new');z.fill('input','Ben');z.click('button:text-is("Join")');z.wait_for_selector('.card')
    shown=lambda g:g.locator('.found .n [lang]').all_inner_texts()
    until_page=until
    def until(f,m): until_page(f,m,a)
    a.click('nav >> text=Søg');until(lambda:shown(a)[:50]==boys[:50],'alphabetical from the start');a.screenshot(path='1.png')
    a.locator('#main').evaluate('e=>e.scrollTop=e.scrollHeight');until(lambda:len(shown(a))>=100 and shown(a)==boys[:len(shown(a))],'more load by themselves, in order')
    a.click('.letters >> button:text-is("Ø")');fi=next(i for i,n in enumerate(boys) if server.fold(n)[0]=='ø');until(lambda:shown(a)[:5]==boys[fi:fi+5],f'jump to Ø: {boys[fi]}');a.wait_for_timeout(200);a.screenshot(path='2.png')
    a.fill('input[type=search]','andre');until(lambda:shown(a)[:1]==['Andre'] and 'André' in shown(a)[:3],'andre finds Andre and André first');a.wait_for_timeout(100);a.screenshot(path='3.png')
    row=lambda g,n:g.locator('.found li').filter(has=g.locator(f'.n [lang]:text-is("{n}")'))
    row(a,'André').locator('.yes').click();until(lambda:row(a,'André').locator('.yes').get_attribute('aria-pressed')=='true','yes from the search')
    sync(a);sync(z);z.click('nav >> text=Search');z.fill('input[type=search]','ANDRÉ');until(lambda:'André' in shown(z),'B finds it');check('Ann' not in row(z,'André').inner_text(),"Ann's yes is hidden until B answers")
    row(z,'André').locator('.yes').click();z.wait_for_selector('#toast.show');check('André' in z.inner_text('#toast'),'match from the search');until(lambda:'Ann: yes' in row(z,'André').inner_text(),"then Ann's answer shows");z.screenshot(path='4.png')
    row(a,'Andre').locator('.maybe').click();until(lambda:row(a,'Andre').locator('.maybe').get_attribute('aria-pressed')=='true','maybe');row(a,'Andre').locator('.maybe').click();until(lambda:row(a,'Andre').locator('.maybe').get_attribute('aria-pressed')=='false','same button withdraws')
    for t,want in (('Alma','kun godkendt som pigenavn'),('Qwertyx','ikke på listen')):
        a.fill('input[type=search]',t);until(lambda:want in a.inner_text('#main'),t+': '+want)
        if t=='Qwertyx':a.screenshot(path='5.png')
    a.fill('input[type=search]','andré');a.click('text=Kun navne uden svar');until(lambda:shown(a) and 'André' not in shown(a) ,'answered names can be hidden');print(a.locator('#main [aria-live] ').first.inner_text())
    a.fill('input[type=search]','');until(lambda:shown(a)[:3]==boys[:3],'cleared');a.locator('.found .n').first.click();a.wait_for_selector('dialog[open]');a.click('dialog >> text=Luk')
    check(a.locator('text=Vis alle navne').count()==0,'nothing to turn off without filters')
    flip=lambda:(a.click('nav >> text=Regler'),a.click('text=Kun korte navne'),a.wait_for_timeout(300));flip();a.click('nav >> text=Søg');a.fill('input[type=search]','');short=[n for n in boys if len(n)<=5]
    until(lambda:shown(a)[:40]==short[:40],'the filters count from the start');a.fill('input[type=search]','oskar');until(lambda:'Oskar' in shown(a),'a name that fits');a.fill('input[type=search]','alexander');until(lambda:'skjult af dine valg' in a.inner_text('#main'),'says that a name is hidden')
    a.fill('input[type=search]','Anders');until(lambda:'skjult af dine valg' in a.inner_text('#main'),'also here');a.screenshot(path='hidden.png');a.click('text=Vis alle navne');until(lambda:shown(a)[:1]==['Anders'] and 'skjult' not in a.inner_text('#main'),'show all names');a.screenshot(path='all.png')
    flip();a.click('nav >> text=Søg')
    a.fill('input[type=search]','Thor');until(lambda:shown(a)[:1]==['Thor'],'finds Thor');row(a,'Thor').locator('.n').first.click();a.wait_for_selector('dialog[open] h3')
    d=a.locator('dialog');check('Nordisk mytologi' in d.inner_text() and 'gud' in d.inner_text(),'the god is told about');check(d.locator('a[href="https://ordnet.dk/dnl/ordbog/thor"]').count()==1,'link to the dictionary');a.screenshot(path='thor.png')
    d.locator('text=Kendte').click();until(lambda:d.locator('.people li').count()>=3 and all(x.startswith('Thor') for x in d.locator('.people a').all_inner_texts()),'famous people called Thor');a.screenshot(path='people.png');d.locator('text=Luk').click()
    a.click('nav >> text=Regler');a.click('button:text-is("Alfabetisk")');a.wait_for_timeout(200);a.locator('.stick .btn').scroll_into_view_if_needed();a.screenshot(path='6.png');a.click('.stick .btn');a.wait_for_selector('.card')
    seen=[]
    for _ in range(15):
        n=a.inner_text('.card .name');seen.append(n);a.keyboard.press('ArrowUp');until_=time.time()+4
        while time.time()<until_ and (a.locator('.fly').count() or a.inner_text('.card .name')==n): a.wait_for_timeout(20)
    part=a.evaluate("Promise.all([import('/store.js'),import('/logic.js')]).then(([s,l])=>{const g=s.group();return g.names.list.filter(n=>n.gender!=='F'&&l.firstReader(n,g.members)===g.me).map(n=>n.name)})");check(seen==part[:15],f'cards alphabetical across batches: {seen[:4]}…');a.screenshot(path='7.png')
    a.set_viewport_size({'width':320,'height':568});a.click('nav >> text=Søg');a.wait_for_timeout(300);a.screenshot(path='8.png');check(a.evaluate("(m=>m.scrollWidth<=m.clientWidth)(document.getElementById('main'))&&document.documentElement.scrollWidth<=320"),'fits 320px')
    a.click('nav >> text=Regler');a.wait_for_timeout(200);a.screenshot(path='9.png');z.fill('input[type=search]','');z.wait_for_timeout(400);z.screenshot(path='10.png')
    b.close()
print('ERRORS',errs)
