"""The designs, light and dark, the card, and that every text can be read on what it stands on."""
from common import *
from playwright.sync_api import sync_playwright
srv=serve(read(server.Names(P/'data')));U=srv.url
# text on ground, as used in style.css; 4.5 is what WCAG asks of normal text, 3 of symbols and large text
TEXT='ink/bg ink/panel soft/bg soft/panel on-field/field soft-field/field name/card fact/card on-action/action mark/bg mark/panel bad/panel bad/bg'.split()
SIGNS='no-mark/round maybe-mark/round yes/panel maybe/panel no/panel action/bg'.split()
CONTRAST="""pairs=>{const c=document.createElement('canvas').getContext('2d',{willReadFrequently:true});const s=getComputedStyle(document.documentElement);
  const lum=v=>{c.fillStyle=s.getPropertyValue('--'+v);c.fillRect(0,0,1,1);const [r,g,b]=[...c.getImageData(0,0,1,1).data].map(x=>(x/=255)<=.04045?x/12.92:((x+.055)/1.055)**2.4);return .2126*r+.7152*g+.0722*b};
  return pairs.map(p=>{const [a,b]=p.split('/').map(lum);return [p,(Math.max(a,b)+.05)/(Math.min(a,b)+.05)]})}"""
ground=lambda g:g.evaluate("getComputedStyle(document.body).backgroundColor");bar=lambda g:g.get_attribute('meta[name=theme-color]','content')
rgb=lambda h:'rgb(%d, %d, %d)'%tuple(bytes.fromhex(h[1:]))
with sync_playwright() as p:
    b=chrome(p);a=phone(b,locale='da-DK');a.goto(U);a.click('text=Start en gruppe');a.click('button:text-is("Drengenavn")');a.fill('input[type=text]','Ann');a.click('text=Start en gruppe')
    a.wait_for_selector('text=Næste (');on=a.locator('.pick:has(input:checked)');check(on.count()==1 and 'Kun navne i brug nu' in on.inner_text(),'a new group starts with the names in use')
    a.click('text=Næste (');a.click('text=Begynd at vælge navne');a.click('dialog >> text=Spring over');a.wait_for_selector('.card');until(lambda:rgb(bar(a))==ground(a),'the bar of the phone has the colour of the cards',a);cards=ground(a)
    api(a,'filters',{'standard':[],'own':[{'type':'group','on':True,'not':False,'name':'','join':'all','rules':[{'type':'starts','on':True,'not':False,'text':'niklas'}]}]});a.reload();a.wait_for_selector('.card')
    for _ in range(12):
        if a.inner_text('.card .name')=='Niklas': break
        a.keyboard.press('ArrowLeft');a.wait_for_timeout(260)
    check('Græsk' in a.inner_text('.card .from') and a.locator('.card .trend').count()==1 and '1985' in a.inner_text('.card .since'),'origin and popularity on the card')
    # the name stays where it is, whatever is known about it
    api(a,'filters',{'standard':['current'],'own':[]});a.reload();a.wait_for_selector('.card');seen={}
    for _ in range(40):
        y=a.evaluate("(()=>{const q=s=>document.querySelector('.card '+s),r=q('.name').getBoundingClientRect(),t=q('.trend').getBoundingClientRect(),f=q('.from').getBoundingClientRect();const c=document.querySelector('.card').getBoundingClientRect();return [[c.top,c.height,r.top,r.height,f.top,f.height].map(Math.round).join(),!!q('.from .none')]})()");seen.setdefault(y[1],set()).add(y[0]);assert a.locator('.card .trend .line').bounding_box()['width']>100;a.keyboard.press('ArrowLeft');a.wait_for_timeout(230)
    check(set(seen)=={True,False} and len(set.union(*seen.values()))==1,f'every name is in the same place: {seen}')
    a.set_viewport_size({'width':320,'height':568});a.wait_for_timeout(200);seen=set()
    for _ in range(25):
        seen.add(a.evaluate("(()=>{const c=document.querySelector('.card'),b=c.getBoundingClientRect(),r=c.querySelector('.name').getBoundingClientRect(),e=c.querySelector('.ends').getBoundingClientRect();return [Math.round(b.height),Math.round(r.top),e.bottom<=b.bottom].join()})()"));a.keyboard.press('ArrowLeft');a.wait_for_timeout(230)
    check(len(seen)==1 and 'true' in str(seen),f'also on a small phone: {seen}');a.set_viewport_size({'width':375,'height':667})
    a.click('nav >> text=Indstillinger');a.wait_for_selector('text=Udseende');until(lambda:rgb(bar(a))==ground(a)!=cards,'and of the other pages',a)
    root=lambda:a.evaluate("[document.documentElement.dataset.look,document.documentElement.hasAttribute('data-dark')]");check(root()==['tape',False],'name tape and light at first')
    a.emulate_media(color_scheme='dark');until(lambda:root()==['tape',True],'dark with the phone',a);a.click('button:text-is("Lyst")');check(root()==['tape',False],'light whatever the phone says')
    for light in ('Lyst','Mørkt'):
        a.click(f'button:text-is("{light}")')
        for look in ('Navnebånd','Enkelt','Blødt'):
            a.click(f'button:text-is("{look}")')
            for pairs,least in ((TEXT,4.5),(SIGNS,3)):
                low=[(x,round(c,2)) for x,c in a.evaluate(CONTRAST,pairs) if c<least];check(not low,f'{look}, {light.lower()}: can be read {low or ""}')
    a.reload();a.wait_for_selector('nav');check(root()==['soft',True],'kept');until(lambda:rgb(bar(a))==ground(a),'also by the bar',a)
    a.goto(U+'privacy');check(root()==['soft',True],'the same on the page about privacy');a.goto(U);a.wait_for_selector('.card')
    a.click('nav >> text=Indstillinger');a.get_by_label('Efternavn på kortene').fill('Overgaard-Vestergaard-Christensen');a.set_viewport_size({'width':320,'height':480});a.click('nav >> text=Navne');a.wait_for_selector('.surname')
    check(a.inner_text('.surname')=='Overgaard-Vestergaard-Christensen' and a.evaluate("[...document.querySelectorAll('.card .name,.surname')].every(x=>x.scrollWidth<=x.clientWidth)"),'a long surname fits on a small card')
    inside=a.evaluate("(c=>{const b=c.getBoundingClientRect();return [...c.children].filter(x=>!x.matches('.verdict')).every(x=>{const r=x.getBoundingClientRect();return !r.height||r.top>=b.top&&r.bottom<=b.bottom})})(document.querySelector('.card'))");a.screenshot(path='small.png');check(inside,'everything stays on the card')
    check(a.evaluate("(m=>m.scrollHeight<=m.clientHeight&&document.documentElement.scrollWidth<=320)(document.getElementById('main'))"),'and the page on a small phone')
    check('Overgaard' not in json.dumps(api(a,'me')) and 'Overgaard' not in a.evaluate("import('/store.js').then(s=>s.backup())"),'the surname is not in the group')
    b.close()
print('ERRORS',errs)
