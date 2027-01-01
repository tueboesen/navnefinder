"""New versions while the app is open, putting it on the home screen, and going to another server."""
from common import *
from playwright.sync_api import sync_playwright
names=read(server.Names(P/'data'));srv=serve(names);other=serve(names)
settings=lambda g:(g.click('nav >> text=Indstillinger'),g.wait_for_selector('.state'))
with sync_playwright() as p:
    b=chrome(p);a=phone(b,320,700,locale='da-DK');asked=[]
    a.expose_function('asked',lambda:asked.append(1));a.add_init_script("navigator.storage.persisted=async()=>false;navigator.storage.persist=async()=>{window.asked();return true}")
    start(a,srv.url);a.evaluate("navigator.serviceWorker.ready");a.wait_for_timeout(500)
    check(a.locator('#update').is_hidden(),'the first version is not announced as new')
    a.keyboard.press('ArrowRight');a.wait_for_timeout(200);a.reload();a.wait_for_selector('.card');until(lambda:asked,'asks the browser to keep the data',a)
    check(a.locator('#update').is_hidden(),'nor when opening again')
    old=server._build;server._build=lambda:'newer';a.evaluate("navigator.serviceWorker.getRegistration().then(r=>r.update())")
    until(lambda:a.locator('#update').is_visible(),'a new version is announced',a);a.screenshot(path='update.png');check(a.locator('.card').count()>0,'and the card stays')
    with a.expect_navigation(): a.click('text=Opdatér')
    a.wait_for_selector('.card');check(a.evaluate("caches.keys()")==['faellesnavn-newer'] and a.locator('#update').is_hidden(),'and used after a tap')
    check(a.evaluate("import('/store.js').then(s=>[...s.group().votes.values()].reduce((n,v)=>n+v.size,0))")==1,'with the answers');server._build=old
    settings(a);check(a.locator('text=Åbn browserens menu').is_visible() and a.locator('text=Installér appen').is_hidden(),'tells how to install')
    a.evaluate("""()=>{const e=new Event('beforeinstallprompt',{cancelable:true});e.prompt=()=>{window.prompted=1};e.userChoice=Promise.resolve({outcome:'accepted'});dispatchEvent(e)}""")
    check(a.locator('text=Åbn browserens menu').is_hidden(),'or offers it where the browser can');a.click('text=Installér appen');until(lambda:a.locator('text=Læg appen på').is_hidden() and a.evaluate('window.prompted')==1,'and does it',a)
    i=phone(b,locale='da-DK',user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605 Version/18.0 Safari/604');start(i,srv.url);settings(i);check(i.locator('text=Åbn siden i Safari').is_visible(),'iPhones have their own way');i.locator('text=Åbn siden i Safari').scroll_into_view_if_needed();i.screenshot(path='iphone.png')
    s=phone(b,locale='da-DK');s.add_init_script("Object.defineProperty(navigator,'standalone',{value:true})");start(s,srv.url);settings(s);check(s.locator('text=Læg appen på').count()==0,'nothing to install when opened from the home screen')
    t=a.inner_text('main');import datetime;d=datetime.date.fromisoformat((P/'data/updated.txt').read_text().strip());check(f'Vores liste er sidst opdateret {d.day}. ' in t and str(d.year) in t.split('sidst opdateret')[1][:30],'tells how old the list is')
    r=a.request.get(srv.url+'source',max_redirects=0);check(a.locator('a[href$="/source"]').count()==1 and r.status==302 and r.headers['location']==server.SOURCE,'and where the code is');a.locator('a[href$="/source"]').scroll_into_view_if_needed();a.screenshot(path='about.png')
    check(a.locator(f"text={srv.url.split('/')[2]}").count()==1,'shows the server');a.click('text=Brug en anden server');box=a.get_by_label('Serverens adresse')
    for bad in ('javascript:alert(1)','ftp://x.dk','http://a:b@x.dk','a b'):
        box.fill(bad);a.click('text=Gå til serveren');until(lambda:'gyldig adresse' in a.inner_text('#toast'),f'refuses {bad}',a);a.evaluate("document.getElementById('toast').textContent=''")
    check(a.url==srv.url,'and stays');a.locator('text=Gå til serveren').scroll_into_view_if_needed();a.screenshot(path='server.png');box.fill(other.url+'some/page');a.click('text=Gå til serveren');a.wait_for_url(other.url);a.wait_for_selector('.logo');check(True,'goes to the other server')
    b.close()
print('ERRORS',errs)
