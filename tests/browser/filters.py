import sys,time,random
from common import *
from playwright.sync_api import sync_playwright
names=read(server.Names(P/'data'));srv=serve(names);U=srv.url;app=srv.app
boys=[n for n in names.list if n.gender!='F'];fmt=lambda x:f'{x:,}'.replace(',','.')
with sync_playwright() as p:
    b=chrome(p)
    make=lambda **k:phone(b,**k)
    a=make(locale='da-DK');a.goto(U);a.click('text=Start en gruppe');a.click('button:text-is("Drengenavn")');a.fill('input[type=text]','Ann');a.click('text=Start en gruppe');through(a)
    def soon(get,want,m):
        end=time.time()+4
        while time.time()<end and get()!=want: a.wait_for_timeout(30)
        got=get();check(got==want,f'{m}: {got}'+('' if got==want else f' WANTED {want}'))
    label=lambda n:f'Vis navne ({fmt(n)})' if n else 'Ingen navne passer'
    leaves=lambda test,m:soon(lambda:a.inner_text('.stick .btn'),label(sum(map(bool,map(test,boys)))),m)
    gives=lambda test,m:soon(lambda:a.inner_text('.soft[aria-live]'),f'Filteret giver {fmt(sum(map(bool,map(test,boys))))} navne alene.',m)
    fits=lambda a:a.evaluate("(m=>m.scrollWidth<=m.clientWidth)(document.getElementById('main'))")
    pick=lambda text:a.locator('.pick',has_text=text).locator('.switch')
    # ready-made filters: switches that work at once
    a.click('nav >> text=Regler');leaves(lambda n:1,'no filters');check(not a.locator('.rule, .chips, .formula').count(),'nothing advanced in sight')
    rare=lambda n:sum(n.series.get('M',()))<4
    soon(lambda:a.locator('.pick',has_text='sjældne').inner_text().split('·')[1].strip(),f'skjuler {fmt(sum(map(rare,boys)))}','rare hides')
    a.screenshot(path='1.png');pick('sjældne').click();leaves(lambda n:not rare(n),'without rare names')
    pick('dobbeltnavne').click();pick('korte').click();leaves(lambda n:not rare(n) and '-' not in n.name and ' ' not in n.name and len(n.name)<=5,'three in quick succession')
    a.reload();a.wait_for_selector('.card');a.click('nav >> text=Regler');leaves(lambda n:not rare(n) and '-' not in n.name and ' ' not in n.name and len(n.name)<=5,'kept after reload')
    for x in ('sjældne','dobbeltnavne','korte'): pick(x).click()
    leaves(lambda n:1,'all off again')
    # leaving at once: the cards must follow the new filters
    pick('korte').click();a.click('nav >> text=Navne');a.wait_for_timeout(700);a.wait_for_selector('.card');check(len(a.inner_text('.card .name'))<=5,'card follows a filter changed just before');a.keyboard.press('ArrowLeft');a.wait_for_timeout(400);check(len(a.inner_text('.card .name'))<=5,'and swiping goes on');a.click('.top .link');a.wait_for_timeout(300)
    a.click('nav >> text=Regler');pick('korte').click();leaves(lambda n:1,'off')
    # my own filter, the simple way
    K=lambda n:n.low.startswith('a');E=lambda n:n.low.endswith('n');R=lambda n:'r' in n.low;S=lambda n:n.low.endswith('o');M=lambda n:n.low.startswith('b')
    def add(kind,text=None,where=None):
        w=(where or a.locator('#main > div').first)
        if not w.locator('.chips').count(): w.locator('> .btn.add').last.click()
        w.locator('.chips button').filter(has_text=kind).first.click()
        if text: a.locator('.editor input[type=text]').fill(text);a.click('.editor .btn')
    a.click('text=Lav dit eget filter');check(a.locator('.stick .btn').is_disabled(),'an empty filter cannot be saved');a.screenshot(path='2.png')
    add('Starter med','a');gives(K,'a…');add('Slutter på','n');gives(lambda n:K(n) and E(n),'a… and …n')
    check(not a.locator('text=( )').count() and not a.locator('text=Sæt i parentes').count(),'no parentheses unless advanced')
    a.click('nav >> text=Søg');a.click('nav >> text=Regler');gives(lambda n:K(n) and E(n),'an unfinished filter survives a look elsewhere')
    a.screenshot(path='3.png');a.click('text=Gem filteret');leaves(lambda n:K(n) and E(n),'saved and in use');check('Starter med: a OG Slutter på: n' in a.locator('.pick').last.inner_text(),'unnamed filter shows what it does');a.screenshot(path='4.png')
    pick('Starter med').click();leaves(lambda n:1,'switched off');pick('Starter med').click()
    # advanced
    a.locator('.edit').click();a.locator('label',has_text='Avanceret').locator('.switch').click()
    a.locator('.rule .remove').last.click();gives(K,'condition removed')
    add('( ) Parentes');G=a.locator('.rule.group .inside').first;add('Slutter på','n',G);add('Indeholder','r',G);gives(lambda n:K(n) and E(n) and R(n),'a… AND (…n AND r)')
    G.locator('> .join-choice select').select_option('any');gives(lambda n:K(n) and (E(n) or R(n)),'a… AND (…n OR r)')
    G.locator('> .seg button',has_text='Må ikke').click();gives(lambda n:K(n) and not(E(n) or R(n)),'a… AND NOT (…n OR r)')
    add('( ) Parentes',None,G);G2=a.locator('.rule.group .rule.group .inside');add('Slutter på','o',G2);add('Starter med','b',G2);G2.locator('> .join-choice select').select_option('one')
    G.locator('> .seg button',has_text='Skal').click();deep=lambda n:K(n) and (E(n) or R(n) or (S(n)!=M(n)));gives(deep,'three levels, exactly one');print(a.inner_text('.formula'))
    a.evaluate("document.getElementById('main').scrollTop=100");a.wait_for_timeout(200);a.screenshot(path='5.png')
    a.locator('.rule-text').first.click();a.locator('.editor >> text=Sæt i parentes').click();gives(deep,'wrapping changes nothing')
    a.locator('.editor .tools select').first.select_option('1');gives(lambda n:K(n) or E(n) or R(n) or (S(n)!=M(n)),'moved a… into the OR parenthesis')
    a.locator('label:has-text("Navn på filteret") input').fill('Mit');a.click('text=Gem filteret');any4=lambda n:K(n) or E(n) or R(n) or (S(n)!=M(n));leaves(any4,'saved');check(a.locator('.edit').count()==1,'changed, not added')
    a.click('text=Lav dit eget filter');a.locator('label',has_text='Avanceret').locator('.switch').click();add('★ Mit');add('Starter med','c');gives(lambda n:any4(n) and n.low[0]=='c','own filter as a building block');a.click('text=Tilbage');check(a.locator('.edit').count()==1,'back drops it')
    a.set_viewport_size({'width':320,'height':568});check(fits(a),'rules fit 320px');a.screenshot(path='6.png');check(a.evaluate("[...document.querySelectorAll('nav button,.seg.four button')].every(b=>b.scrollWidth<=b.clientWidth)") ,'tab and order names fit');a.locator('.edit').click();a.wait_for_timeout(200);check(fits(a),'maker fits 320px');a.set_viewport_size({'width':375,'height':667})
    a.once('dialog',lambda d:d.accept());a.click('text=Slet filteret');leaves(lambda n:1,'deleted')
    a.click('text=Lav dit eget filter');add('Starter med','b, c');a.click('text=Gem filteret');leaves(lambda n:n.low[0] in 'bc','b or c')
    a.click('.seg.four >> text=Alfabetisk');a.locator('.seg.four').scroll_into_view_if_needed();a.wait_for_timeout(200);a.screenshot(path='7.png');a.click('.stick .btn');a.wait_for_selector('.card');check(a.inner_text('.card .name')[0] in 'BC','order and filter used')
    # progress
    scroll=lambda sel,d=80:a.evaluate("([s,d])=>{const m=document.getElementById('main'),e=[...document.querySelectorAll(s)].pop();m.scrollTop+=e.getBoundingClientRect().top-d}",[sel,d])
    st=a.evaluate("import('/store.js').then(s=>s.me())")
    a.click('nav >> text=Status');a.wait_for_selector('.bar');a.screenshot(path='p5.png')
    z=make(locale='en-GB',color_scheme='dark');z.goto(U+'#join='+st['code']);z.wait_for_timeout(500);print('JOIN PAGE:',z.inner_text('body')[:200].replace(chr(10),' | '),errs);z.click('text=I am new');z.fill('input','Ben');z.click('button:text-is("Join")');z.wait_for_selector('.card')
    now=int(time.time());rnd=random.Random(1);pool=[n.name for n in boys];rnd.shuffle(pool)
    ids=[m['id'] for m in app._members(st['code'])];rows=[];used=0
    for d in range(12,-1,-1):
        k=rnd.randint(60,220);day=pool[used:used+k];used+=k
        for w,m in enumerate(ids):
            for i,nm in enumerate(day):
                v=rnd.choices(('yes','maybe','no'),(1,1,6))[0]
                if w and any(r[1]==ids[0] and r[3]==nm and r[4]=='no' for r in rows[-400:]): continue
                rows.append((st['code'],m,f'row-{len(rows):06}',nm,v,(now-d*86400-3000*(w+1)+i*5)*1000))
    app.db.executemany('INSERT INTO log(group_code,member_id,id,name,vote,at) VALUES(?,?,?,?,?,?)',rows);app.db.commit();sync(a);sync(z)
    a.click('nav >> text=Status');a.wait_for_timeout(600);on=lambda:a.locator('.seg [aria-pressed=true]').first.inner_text();check(on()=='Med filtre','progress starts with the filters');a.click('button:text-is("Alle navne")');a.click('nav >> text=Navne');a.wait_for_selector('.card');a.click('nav >> text=Status');a.wait_for_timeout(600);check(on()=='Alle navne','and keeps the choice');a.wait_for_timeout(100);a.screenshot(path='p6.png');print(a.locator('#main > div').nth(1).inner_text()[:600].replace('\n',' | '))
    scroll('.left-chart',120);a.screenshot(path='p7.png')
    a.click('button:text-is("Med filtre")');a.wait_for_timeout(100);scroll('.left-chart',330);a.screenshot(path='p8.png')
    z.click('nav >> text=Progress');z.wait_for_selector('.left-chart');z.screenshot(path='p9.png');bx=z.locator('.chart').bounding_box()
    z.locator('.left-chart').scroll_into_view_if_needed();bx=z.locator('.chart').bounding_box();z.mouse.move(bx['x']+bx['width']*.6,bx['y']+50);print(z.inner_text('.left-chart .readout'));z.screenshot(path='p10.png')
    z.set_viewport_size({'width':320,'height':568});check(z.evaluate("(m=>m.scrollWidth<=m.clientWidth)(document.getElementById('main'))"),'lists fit 320px')
    b.close()
print('ERRORS',errs)
