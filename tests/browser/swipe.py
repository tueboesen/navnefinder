import sys,time
from common import *
from playwright.sync_api import sync_playwright
names=read(server.Names(P/'data'));srv=serve(names);U=srv.url;app=srv.app
def wait(g,js,arg=None):
    import time
    end=time.time()+6
    if '=>' not in js.split("'")[0]: js='()=>'+js
    while time.time()<end:
        if g.evaluate(js,arg): return
        g.wait_for_timeout(25)
    g.screenshot(path='fail.png'); raise SystemExit('timeout waiting: '+js+str(arg)+str(errs))
OWN=lambda t:{'type':'group','on':True,'not':False,'name':'','join':'all','rules':[{'type':'starts','on':True,'not':False,'text':t}]}
with sync_playwright() as p:
    b=chrome(p)
    a=phone(b,has_touch=True,locale='da-DK');z=phone(b,has_touch=True,locale='en-GB',color_scheme='dark')
    a.goto(U);a.wait_for_selector('.logo');a.screenshot(path='1.png')
    a.click('text=Start en gruppe');a.click('text=Drengenavn');a.fill('input[type=text]','Ann');a.click('text=Start en gruppe');through(a)
    a.wait_for_selector('.card');a.screenshot(path='2.png')
    a.click('nav >> text=Indstillinger');a.screenshot(path='3.png');link=invite(a,'Ben')
    z.goto(link);z.wait_for_selector('text=Ann invites you to find a name together. You are Ben.');check(z.locator('input').count()==0,'the link says who invites whom');z.screenshot(path='4.png');z.click('text=Continue');z.wait_for_selector('.card')
    check('#' not in z.url,'the secret is gone from the address after joining')
    for g in (a,z):
        api(a,'filters',{'order':'random','period':'year','standard':[],'own':[OWN('osc')]}) if g is a else None;sync(g);g.wait_for_timeout(100);g.reload();g.wait_for_selector('.card')
    def name(g): return g.inner_text('.card:not(.fly) .name')
    def swipe(g,dx,dy):
        n=name(g);q=g.locator('.card').bounding_box();x,y=q['x']+q['width']/2,q['y']+q['height']/2
        g.mouse.move(x,y);g.mouse.down();g.mouse.move(x+dx/2,y+dy/2);g.mouse.move(x+dx,y+dy)
        if g is z: g.screenshot(path='6.png')
        g.mouse.up();wait(g,"n=>{if(document.querySelector('.fly'))return false;const e=document.querySelector('.card .name');return e?e.textContent!==n:!!document.querySelector('h1')}",arg=n);return n
    print('left:',a.inner_text('.top span'))
    n0=name(a);swipe(a,30,0) if False else None
    q=a.locator('.card').bounding_box();a.mouse.move(q['x']+100,q['y']+80);a.mouse.down();a.mouse.move(q['x']+140,q['y']+80);a.mouse.up();a.wait_for_timeout(300)
    check(name(a)==n0,'short drag does not vote')
    no=swipe(a,-150,0);yes=swipe(a,150,0);may=swipe(a,0,-150);print(no,yes,may)
    a.click('text=Fortryd');wait(a,"n=>document.querySelector('.card .name').textContent===n",arg=may);check(True,'undo returns the card')
    a.wait_for_timeout(200)
    sync(a);sync(z)
    seen=[];matched=None
    q=z.locator('.card').bounding_box();z.mouse.move(180,q['y']+60);z.mouse.down();z.mouse.move(290,q['y']+60);z.screenshot(path='6.png');z.mouse.move(180,q['y']+60);z.mouse.up();z.wait_for_timeout(250)
    for i in range(80):
        if not z.locator('.card').count():break
        n=name(z)
        z.keyboard.press('ArrowRight') if n==yes else z.keyboard.press('ArrowUp')
        if n==yes: z.wait_for_selector('.agree');matched=z.inner_text('.agree');z.wait_for_timeout(500);z.screenshot(path='7.png');z.keyboard.press('ArrowLeft');z.click('text=Go on')
        seen.append(n);wait(z,"n=>{if(document.querySelector('.fly'))return false;const e=document.querySelector('.card .name');return e?e.textContent!==n:!!document.querySelector('h1')}",arg=n)
    check(matched and yes in matched,f'the moment you agree: {matched!r}')
    print('B saw',len(seen),'unique',len(set(seen)))
    check(len(seen)==len(set(seen)),'no repeats')
    print('rejected shown to B (at most the card already loaded):',no in seen)
    check(z.locator('h1').inner_text()=='No more names','empty page');z.screenshot(path='8.png')
    sync(z);sync(a);a.click('nav >> text=Status');a.wait_for_selector('.names.match li');print('row:',a.locator('.names.match .n').all_inner_texts());check(a.locator('.names.match .n [lang]').all_inner_texts()==[yes],'match in A list');a.screenshot(path='9.png')
    a.select_option('.names.match select','no');wait(a,"!document.querySelector('.names.match li')");check(True,'changing the answer removes the match')
    # new phone, same person
    c=phone(b,has_touch=True,locale='da-DK');back=api(a,'invite',{'kind':'recovery'})['secret'];c.goto(U);c.click('text=Jeg har en invitation');c.fill('input',back.lower());c.click('.btn.main');c.wait_for_selector('text=Velkommen tilbage, Ann.');c.click('.btn.main');c.wait_for_selector('.people-list');c.click('nav >> text=Navne');c.wait_for_selector('.card');check(True,'continue on another phone')
    c.click('.card .info');c.click('dialog >> text=Popularitet');c.wait_for_timeout(100)
    api(c,'filters',{'order':'popular','period':'year','standard':[],'own':[OWN('christia')]});c.wait_for_timeout(100);c.reload();c.wait_for_selector('.card');n=name(c)
    c.click('.card .info');c.click('dialog >> text=Popularitet');bx=c.locator('.chart').bounding_box();c.mouse.move(bx['x']+bx['width']*.4,bx['y']+50);r=c.inner_text('.readout');y=int(r[:4]);v=names.by[n].series['M'][y-1985]
    check(f'Drenge: {v}' in r.replace('.',''),f'graph {n}: {r!r}');c.click('text=Vis som tabel');check(c.locator('dialog tbody tr').count()==41,'table');c.click('dialog >> text=Vis som tabel');rk=1+sum(x.series['M'][y-1985]>v for x in names.list if 'M' in x.series);c.click('dialog >> button:text-is("Placering")');r=c.inner_text('.readout');check(r.startswith(str(y)) and f'Drenge: Nr. {rk}' in r,f'rank {n}: {r!r}');c.screenshot(path='rank.png');c.click('dialog >> text=Luk')
    c.click('nav >> text=Indstillinger')
    c.on('dialog',lambda d:d.accept());c.click('text=Forlad gruppen');c.click('dialog >> button:text-is("Forlad gruppen")');c.wait_for_selector('.logo');check(True,'leave')
    b.close()
print('ERRORS',errs)
