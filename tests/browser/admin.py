"""The administrator's page."""
from common import *
from playwright.sync_api import sync_playwright
names=read(server.Names(P/'data'));srv=serve(names,admin_password='secret')
with sync_playwright() as p:
    b=chrome(p);a=phone(b,locale='da-DK');code=start(a,srv.url);join(phone(b,locale='da-DK'),srv.url,code);a.keyboard.press('ArrowRight');a.wait_for_timeout(300);sync(a)
    g=phone(b,320,700,locale='en-GB');g.goto(srv.url+'admin');g.fill('input','wrong');errs_before=len(errs);g.click('text=Continue');until(lambda:'wrong' in g.inner_text('[role=alert]'),'a wrong password',g);del errs[errs_before:]
    g.fill('input','secret');g.click('text=Continue');g.wait_for_selector('.admin li');check('Ann: 1 answer · Ben: 0 answers' in g.inner_text('.admin') and code not in g.content(),'lists the group without its code');g.screenshot(path='admin.png')
    check(g.evaluate('document.documentElement.scrollWidth<=innerWidth'),'fits a small phone')
    g.once('dialog',lambda d:d.dismiss());g.click('text=Delete');g.wait_for_timeout(150);check(len(srv.app.all('SELECT 1 FROM groups'))==1,'only after confirming')
    g.once('dialog',lambda d:d.accept());g.click('text=Delete');g.wait_for_selector('text=Bring back');check(not srv.app.all('SELECT 1 FROM groups'),'deleted');g.screenshot(path='deleted.png')
    sync(a);a.click('nav >> text=Indstillinger');until(lambda:'Alle dine svar er stadig her' in a.inner_text('main'),'the phone says so and keeps the answers',a)
    g.click('text=Bring back');until(lambda:len(srv.app.all('SELECT 1 FROM log'))==1,'brought back',g)
    a.click('text=Jeg har en gruppekode');a.fill('input',code);a.click('text=Find gruppen');a.click('text=Jeg er allerede med');a.click('text=Jeg er Ann');a.wait_for_selector('.card');check(sync(a)['lost'] is False,'and the phone is in again with the code')
    bar=a.locator('#message');check(bar.is_hidden(),'no message');g.get_by_label('Danish').fill('Serveren er nede i aften.\nI morgen virker den igen <b>');g.once('dialog',lambda d:d.accept());g.click('text=Send the message');g.wait_for_selector('text=The message is out.');g.screenshot(path='message-admin.png',full_page=True)
    check(g.evaluate('document.documentElement.scrollWidth<=innerWidth'),'the message form fits a small phone')
    sync(a);until(lambda:bar.is_visible() and '<b>' in bar.inner_text(),'the message comes, as plain text',a);check(a.locator('.card').count()>0,'and the card stays');a.screenshot(path='message.png')
    a.reload();a.wait_for_selector('.card');check(bar.is_visible(),'still there when opening again');bar.get_by_role('button').click();check(bar.is_hidden(),'gone after OK');a.reload();a.wait_for_selector('.card');sync(a);check(bar.is_hidden(),'and stays gone')
    g.get_by_label('English').fill('x'*500);g.once('dialog',lambda d:d.accept());g.click('text=Replace the message');g.wait_for_selector('text=The message is out.');sync(a);until(bar.is_visible,'a new one is shown',a);g.click('button:text-is("Take it away")');g.wait_for_selector('text=The message is gone.');sync(a);until(bar.is_hidden,'and goes when it is taken away',a)
    e=phone(b,320,568,locale='en-GB');srv.app.admin({'password':'secret','message':{'en':'x '*250}},'t');e.goto(srv.url);e.wait_for_selector('.logo');check(e.locator('#message').is_hidden(),'nothing before joining')
    e.click('text=How we handle your data');e.wait_for_selector('text=Who is responsible?');check(e.evaluate("document.documentElement.scrollWidth<=innerWidth"),'the privacy page fits');e.screenshot(path='privacy.png');e.click('text=← Navnefinder');e.wait_for_selector('.logo')
    e.goto('about:blank');join(e,srv.url,code,'Cat');check(e.locator('#message').is_visible() and e.evaluate("document.querySelector('#message').offsetHeight<innerHeight*.4"),'a long message leaves room');e.screenshot(path='long.png')
    a.click('nav >> text=Indstillinger');a.wait_for_selector('.state');check('i 12 måneder' in a.inner_text('main'),'settings tell when groups are deleted');a.locator('text=Sådan behandler vi').scroll_into_view_if_needed();a.screenshot(path='settings.png')
    b.close()
print('ERRORS',errs)
