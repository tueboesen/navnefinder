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
    soon(lambda:f'Der er {fmt(len(boys))} godkendte drengenavne i alt. {fmt(len(boys))} er ubesvarede' in a.inner_text('#main'),True,'how many names there are')
    soon(lambda:a.locator('.pick',has_text='sjældne').inner_text().split('·')[1].strip(),f'skjuler {fmt(sum(map(rare,boys)))}','rare hides')
    a.screenshot(path='1.png');pick('sjældne').click();leaves(lambda n:not rare(n),'without rare names')
    pick('dobbeltnavne').click();pick('korte').click();leaves(lambda n:not rare(n) and '-' not in n.name and ' ' not in n.name and len(n.name)<=5,'three in quick succession')
    a.reload();a.wait_for_selector('.card');a.click('nav >> text=Regler');leaves(lambda n:not rare(n) and '-' not in n.name and ' ' not in n.name and len(n.name)<=5,'kept after reload')
    for x in ('sjældne','dobbeltnavne','korte'): pick(x).click()
    leaves(lambda n:1,'all off again')
    # leaving at once: the cards must follow the new filters
    pick('korte').click();a.click('nav >> text=Navne');a.wait_for_timeout(700);a.wait_for_selector('.card');check(len(a.inner_text('.card .name'))<=5,'card follows a filter changed just before');a.keyboard.press('ArrowLeft');a.wait_for_timeout(400);check(len(a.inner_text('.card .name'))<=5,'and swiping goes on');a.click('.top .link');a.wait_for_timeout(300)
    a.click('nav >> text=Regler');pick('korte').click();leaves(lambda n:1,'off')
    # my own filter: the expression is drawn, and its parts can be tapped
    K=lambda n:n.low.startswith('a');E=lambda n:n.low.endswith('n');R=lambda n:'r' in n.low;S=lambda n:n.low.endswith('o');M=lambda n:n.low.startswith('b')
    read=lambda w='.board':' '.join(a.evaluate("""s=>{const walk=e=>e.matches('.paren.left')?'(':e.matches('.paren.right')?')':e.matches('.term,.op,.before')?e.textContent:[...e.children].map(walk).join(' ');return [...document.querySelectorAll(s)].pop().children.length?walk([...document.querySelectorAll(s)].pop()):''}""",w).split())
    shows=lambda want,m:check(read()==want,f'{m}: {read()}')
    term=lambda text:a.locator('.board .term',has_text=text);op=lambda i:a.locator('.board .op').nth(i);panel=lambda text:a.locator('.panel button',has_text=text)
    def fill(text): a.fill('.panel input[type=text]',text);a.click('.panel >> text=Færdig')
    def add(kind,text=None):
        if a.locator('.btn.add').count() and not a.locator('.panel .chips').count(): a.locator('.btn.add').click()
        a.locator('.panel .chips button').filter(has_text=kind).first.click()
        if text: fill(text)
    done=lambda:panel('Færdig').click()
    def simple(name,*rules):
        a.click('text=Nyt enkelt filter')
        for r in rules: add(*r)
        a.fill('label:has-text("Navn på filteret") input',name);a.click('text=Gem filteret');a.wait_for_selector(f'.drawn:has-text("{name}")')
    a.click('text=Nyt enkelt filter');check(a.locator('.stick .btn').is_disabled() and not a.locator('.board').is_visible(),'an empty filter cannot be saved');a.screenshot(path='2.png')
    check(not a.locator('text=( )').count(),'no parentheses in a simple filter')
    add('Starter med','a');gives(K,'a…');add('Slutter på','n');gives(lambda n:K(n) and E(n),'a… and …n');shows('Starter med: a OG Slutter på: n','two conditions')
    a.click('nav >> text=Søg');a.click('nav >> text=Regler');gives(lambda n:K(n) and E(n),'an unfinished filter survives a look elsewhere');add('Indeholder','r');gives(lambda n:K(n) and E(n) and R(n),'three')
    op(1).click();check(panel('mindst ét').count()==1 and not panel('parentes').count() and not panel('præcis').count(),'only and/or');panel('mindst ét').click();shows('Starter med: a ELLER Slutter på: n ELLER Indeholder: r','one choice for all of it');a.screenshot(path='3.png');panel('alle (og)').click();done()
    term('Indeholder').click();a.fill('.panel input[type=text]','rs');check('Indeholder: rs' in read(),'the expression follows while typing');panel('Må ikke').click();shows('Starter med: a OG Slutter på: n OG IKKE Indeholder: rs','not');panel('Fjern').click();gives(lambda n:K(n) and E(n),'condition removed')
    a.click('text=Gem filteret');leaves(lambda n:K(n) and E(n),'saved and in use');check(read('.drawn')=='Starter med: a OG Slutter på: n','unnamed filter shows what it does');a.screenshot(path='4.png')
    pick('Starter med').click();leaves(lambda n:1,'switched off')
    a.locator('.edit').click();a.once('dialog',lambda d:d.accept());a.click('text=Slet filteret');a.wait_for_selector('.edit',state='detached')
    # a composite one: ((c1 AND c2) OR (c3 OR (c4 AND c5)))
    for name,rule in (('C1',('Starter med','a')),('C2',('Slutter på','n')),('C3',('Indeholder','r')),('C4',('Starter med','b'))): simple(name,rule)
    short=lambda n:len(n.name)<=5;leaves(lambda n:K(n) and E(n) and R(n) and M(n),'each works on its own')
    for i in range(4): a.locator('.edit').nth(i).locator('xpath=..').locator('.switch').click()
    leaves(lambda n:1,'and can be off while others use them')
    a.click('text=Nyt sammensat filter');a.screenshot(path='14.png');check(not a.locator('.panel button',has_text='Starter med').count(),'made from filters only')
    for c in ('C1','C2','C3','C4','Kun korte navne'): add(c)
    shows('C1 OG C2 OG C3 OG C4 OG Kun korte navne','five in a row')
    op(0).click();a.screenshot(path='5.png');panel('Sæt de to').click();done()
    op(3).click();panel('Sæt de to').click();done();shows('( C1 OG C2 ) OG C3 OG ( C4 OG Kun korte navne )','two pairs')
    op(2).click();panel('Sæt de to').click();panel('mindst ét').click();shows('( C1 OG C2 ) OG ( C3 ELLER ( C4 OG Kun korte navne ) )','and/or can be chosen right away');done()
    op(1).click();panel('mindst ét').click();done();shows('( C1 OG C2 ) ELLER ( C3 ELLER ( C4 OG Kun korte navne ) )','((c1 and c2) or (c3 or (c4 and c5)))')
    want=lambda n:(K(n) and E(n)) or (R(n) or (M(n) and short(n)));gives(want,'and it counts that way');a.screenshot(path='8.png')
    term('C4').click();check('Starter med: b' in a.inner_text('.panel .drawn').replace('\n',' '),'a filter shows what is in it');a.screenshot(path='9.png');check(a.evaluate("document.querySelector('.panel h2').getBoundingClientRect().top>=document.querySelector('.board').getBoundingClientRect().bottom-1"),'what is being changed is not under the expression');panel('Må ikke').click();gives(lambda n:(K(n) and E(n)) or (R(n) or (not M(n) and short(n))),'a filter can be turned round');panel('Skal').click();done()
    left=a.locator('.board .paren.left');left.nth(0).click();panel('Må ikke').click();gives(lambda n:not(K(n) and E(n)) or (R(n) or (M(n) and short(n))),'so can parentheses');check(read().startswith('IKKE ('),'and it says so');panel('Skal').click();panel('præcis ét').click();gives(lambda n:(K(n)!=E(n)) or (R(n) or (M(n) and short(n))),'exactly one of');check(read().startswith('præcis ét af ('),'and that is said too');a.screenshot(path='10.png');panel('alle (og)').click()
    a.locator('.board .paren.right').last.click();panel('Tilføj i parentesen').click();add('Skjul dobbeltnavne');shows('( C1 OG C2 ) ELLER ( C3 ELLER ( C4 OG Kun korte navne ) ELLER Skjul dobbeltnavne )','added inside');term('Skjul dobbelt').click();panel('Fjern').click();gives(want,'and removed again')
    term('C3').click();a.locator('.panel .tools select').last.select_option(label='C1 OG C2');gives(lambda n:(K(n) and E(n) and R(n)) or (M(n) and short(n)),'moved into other parentheses')
    left.nth(1).click();panel('Ophæv parentes').click();shows('( C1 OG C2 OG C3 ) ELLER ( C4 OG Kun korte navne )','superfluous parentheses can go')
    term('C1').click();a.locator('.panel .tools select').first.select_option(label='C3');shows('( ( C1 OG C3 ) OG C2 ) ELLER ( C4 OG Kun korte navne )','two that are apart can be put together');done()
    four=lambda n:(K(n) and E(n) and R(n)) or (M(n) and short(n));gives(four,'which changes nothing by itself')
    term('C4').focus();a.keyboard.press('Enter');check(a.evaluate("document.activeElement.textContent")=='C4','the keyboard keeps its place');done()
    a.locator('label:has-text("Navn på filteret") input').fill('Mit');a.click('text=Gem filteret');leaves(four,'saved and in use');check('Mit' in a.inner_text('.drawn >> nth=-1') and read('.drawn').count('(')==3,'drawn in the list too');a.locator('.drawn').last.scroll_into_view_if_needed();a.screenshot(path='11.png')
    # built on another composite one, and following what it is made of
    a.click('text=Nyt sammensat filter');add('C2');add('Mit');op(0).click();panel('mindst ét').click();done();gives(lambda n:four(n) or E(n),'a composite filter in another one')
    add('( ) Tom parentes');check(panel('C1').count()==1,'empty parentheses ask what goes in them');panel('Annullér').click();check(read().endswith('( ＋ )'),'and show a plus');a.locator('.paren.left').click();panel('Fjern').click();a.fill('label:has-text("Navn på filteret") input','Stor');a.click('text=Gem filteret');leaves(lambda n:four(n),'both on')
    pick('Mit').first.click();leaves(lambda n:four(n) or E(n),'works with the one inside switched off')
    edit=lambda name:a.locator(f'.pick:has(.drawn:text("{name}")) .edit').first
    edit('C2').click();term('Slutter').click();fill('o');a.click('text=Gem filteret');E=lambda n:n.low.endswith('o');leaves(lambda n:four(n) or E(n),'changing a simple filter changes those made from it')
    edit('Mit').click();a.locator('.btn.add').click();check(not panel('Stor').count() and not panel('★ Mit').count() and panel('★ C1').count()==1,'no filter can end up in itself');a.click('text=Tilbage')
    edit('C1').click();a.click('text=Slet filteret');until(lambda:'bruges i »Mit«' in a.inner_text('#toast'),'one that is in use cannot be deleted',a);a.click('text=Tilbage')
    a.reload();a.wait_for_selector('.card');a.click('nav >> text=Regler');leaves(lambda n:four(n) or E(n),'kept after reload')
    # typed instead
    a.click('text=Nyt sammensat filter');a.click('text=Skriv det selv i stedet');area=a.locator('.typed textarea');save=a.locator('.stick .btn');says=lambda:a.inner_text('.problem');check(save.is_disabled() and not says(),'nothing typed yet')
    area.fill('((C1 and C2) or (C3 or (c4 and kun korte navne)))');shows('( C1 OG C2 ) ELLER ( C3 ELLER ( C4 OG Kun korte navne ) )','typed, and drawn');typed=lambda n:(K(n) and E(n)) or R(n) or (M(n) and short(n));gives(typed,'and counted');check(save.is_enabled(),'can be saved');a.screenshot(path='15.png')
    area.fill('(C1 OG C2) ELLER (C3 ELLER C9)');check(says()=='Der er ikke noget filter, der hedder »C9«.' and save.is_disabled() and a.locator('text=Tryk i stedet').is_disabled(),'says what is wrong, and cannot be saved');check(a.evaluate("document.querySelector('.problem').getBoundingClientRect().bottom<document.querySelector('.stick').getBoundingClientRect().top"),'in sight');a.wait_for_timeout(300);check(a.inner_text('.soft[aria-live]')=='' and save.is_disabled(),'nor a little later');a.screenshot(path='16.png')
    area.fill('(C1 OG C2');check('lukket' in says(),'open parenthesis');a.click('nav >> text=Søg');a.click('nav >> text=Regler');check(area.input_value()=='(C1 OG C2' and save.is_disabled(),'what is typed survives a look elsewhere')
    a.locator('.typed button:text-is(")")').click();check(area.input_value().strip()=='(C1 OG C2)' and save.is_enabled(),'parts can be tapped in');a.locator('.typed button:text-is("ELLER")').click();a.locator('.typed button:text-is("C3")').click();shows('( C1 OG C2 ) ELLER C3','at the cursor')
    offered=lambda:a.locator('.choice button').all_inner_texts();area.fill('');a.locator('.operators button',has_text='præcis ét af').click();check(area.input_value()=='præcis ét af (' and len(offered())>=12,'exactly one of is among the operators, and all filters below');area.press_sequentially('kun ko');check(offered()==['Kun korte navne'] and says()=='Vælg herunder, eller skriv videre.' and area.get_attribute('aria-invalid')=='false' and save.is_disabled(),'suggests while typing, without calling it wrong');a.screenshot(path='17.png')
    a.click('.choice button');check(area.input_value()=='præcis ét af (Kun korte navne ','a suggestion can be tapped');check(not a.locator('.typed button:text-is(",")').count(),'no comma');area.press_sequentially('el');area.press('Enter');area.press_sequentially('dobb');area.press('Enter');a.locator('.typed button:text-is(")")').click();check(area.input_value()=='præcis ét af (Kun korte navne ELLER Skjul dobbeltnavne) ','no space before a parenthesis');area.press_sequentially('e');check(offered()==['ELLER'],'only and/or after a filter');area.press('Tab');area.press_sequentially('c3');shows('præcis ét af ( Kun korte navne ELLER Skjul dobbeltnavne ) ELLER C3','Enter and Tab take the first');gives(lambda n:short(n)!=('-' not in n.name and ' ' not in n.name) or R(n),'and it counts');a.screenshot(path='18.png')
    area.fill('C1 OG C2');area.evaluate('e=>e.setSelectionRange(1,1)');area.press('ArrowRight');area.evaluate('e=>e.setSelectionRange(2,2)');area.press_sequentially(' eller mi');check(offered()==['★'] or offered()==['Mit'],'in the middle as well');area.press('Enter');shows('C1 ELLER ( Mit OG C2 )','without touching the rest');area.fill('(C1 OG C2) ELLER C3')
    check(fits(a),'typing fits');a.click('text=Tryk i stedet');op(1).click();panel('alle (og)').click();done();shows('( C1 OG C2 ) OG C3','tapping goes on from there');a.click('text=Skriv det selv');check(area.input_value()=='(C1 OG C2) OG C3','and back')
    area.fill('C1 eller C2 og C3');shows('C1 ELLER ( C2 OG C3 )','and before or is shown');a.fill('label:has-text("Navn på filteret") input','Skrevet');save.click();a.wait_for_selector('.drawn:has-text("Skrevet")');leaves(lambda n:(four(n) or E(n)) and (K(n) or (E(n) and R(n))),'saved and in use')
    edit('Skrevet').click();a.click('text=Skriv det selv');check(area.input_value()=='C1 ELLER (C2 OG C3)','can be typed on later');area.fill('Skrevet');check('indgå i sig selv' in says(),'not itself');a.click('text=Tilbage');edit('Skrevet').click();shows('C1 ELLER ( C2 OG C3 )','back drops it');a.once('dialog',lambda d:d.accept());a.click('text=Slet filteret');a.wait_for_selector('.drawn:has-text("Skrevet")',state='detached')
    a.set_viewport_size({'width':320,'height':568});check(fits(a),'rules fit 320px');a.screenshot(path='6.png',full_page=True);check(a.evaluate("[...document.querySelectorAll('nav button,.seg.four button')].every(b=>b.scrollWidth<=b.clientWidth)") ,'tab and order names fit');edit('Mit').click();a.wait_for_timeout(200);check(fits(a) and a.evaluate("(m=>m.scrollWidth<=m.clientWidth)(document.querySelector('.board'))"),'maker fits 320px');a.screenshot(path='12.png');a.click('text=Tilbage');a.set_viewport_size({'width':375,'height':667})
    pick('Stor').click();leaves(lambda n:1,'all off');simple('BC',('Starter med','b, c'));leaves(lambda n:n.low[0] in 'bc','b or c')
    a.click('.seg.four >> text=Alfabetisk');a.locator('.seg.four').scroll_into_view_if_needed();a.wait_for_timeout(200);a.screenshot(path='7.png');a.click('.stick .btn');a.wait_for_selector('.card');check(a.inner_text('.card .name')[0] in 'BC','order and filter used')
    # progress
    scroll=lambda sel,d=80:a.evaluate("([s,d])=>{const m=document.getElementById('main'),e=[...document.querySelectorAll(s)].pop();m.scrollTop+=e.getBoundingClientRect().top-d}",[sel,d])
    a.click('nav >> text=Status');a.wait_for_selector('.bar');a.screenshot(path='p5.png')
    z=make(locale='en-GB',color_scheme='dark');join(z,a)
    now=int(time.time());rnd=random.Random(1);pool=[n.name for n in boys];rnd.shuffle(pool)
    ids=[m['id'] for m in app.all('SELECT id FROM members ORDER BY id')];rows=[];used=0
    for d in range(12,-1,-1):
        k=rnd.randint(60,220);day=pool[used:used+k];used+=k
        for w,m in enumerate(ids):
            for i,nm in enumerate(day):
                v=rnd.choices(('yes','maybe','no'),(1,1,6))[0]
                if w and any(r[0]==ids[0] and r[2]==nm and r[3]=='no' for r in rows[-400:]): continue
                rows.append((m,f'row-{len(rows):06}',nm,v,(now-d*86400-3000*(w+1)+i*5)*1000))
    code=app.one('SELECT code FROM groups')[0];app.db.executemany('INSERT INTO log(group_code,member_id,id,data) VALUES(?,?,?,?)',[(code,*r) for r in sealed(a,rows)]);app.db.commit();sync(a);sync(z)
    a.click('nav >> text=Status');a.wait_for_timeout(600);on=lambda:a.locator('.seg [aria-pressed=true]').first.inner_text();check(on()=='Med filtre','progress starts with the filters');a.click('button:text-is("Alle navne")');a.click('nav >> text=Navne');a.wait_for_selector('.card');a.click('nav >> text=Status');a.wait_for_timeout(600);check(on()=='Alle navne','and keeps the choice');a.wait_for_timeout(100);a.screenshot(path='p6.png');print(a.locator('#main > div').nth(1).inner_text()[:600].replace('\n',' | '))
    scroll('.left-chart',120);a.screenshot(path='p7.png')
    a.click('button:text-is("Med filtre")');a.wait_for_timeout(100);scroll('.left-chart',330);a.screenshot(path='p8.png')
    z.click('nav >> text=Progress');z.wait_for_selector('.left-chart');z.screenshot(path='p9.png');bx=z.locator('.chart').bounding_box()
    z.locator('.left-chart').scroll_into_view_if_needed();bx=z.locator('.chart').bounding_box();z.mouse.move(bx['x']+bx['width']*.6,bx['y']+50);print(z.inner_text('.left-chart .readout'));z.screenshot(path='p10.png')
    z.set_viewport_size({'width':320,'height':568});check(z.evaluate("(m=>m.scrollWidth<=m.clientWidth)(document.getElementById('main'))"),'lists fit 320px')
    b.close()
print('ERRORS',errs)
