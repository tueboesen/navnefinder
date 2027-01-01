"""Not a test: takes the pictures for the app stores, in both languages, and puts them in fastlane/.
The group is made up. Look at them before committing."""
import random
from common import *
from playwright.sync_api import sync_playwright
names=read(server.Names(P/'data'))
TEXT={'da-DK':('Sofie','Jonas','Status','Regler','Navne','Søg','Alle siger ja','Populære'),'en-US':('Emma','Jack','Progress','Rules','Names','Search','Everyone says yes','Popular')}
SAY={'da-DK':('Start en gruppe','Drengenavn','Næste (','Begynd at vælge navne','Spring over'),'en-US':('Start a group','Boy','Next (','Start choosing names','Skip')}
LIKED=['Aksel','Anton','Theo','Emil','Villads','Viggo','Otto','Storm','Elias','Johan','Asger','Karl','Bertil','Ebbe','Konrad','Albert','Hjalmar','Sylvester','Valdemar','Malthe']
def begin(g,url,name,say):
    g.goto(url);g.click(f'text={say[0]}');g.locator('form .seg button').first.click();g.fill('input[type=text]',name);g.click(f'button:text-is("{say[0]}")')
    g.click(f'text={say[2]}');g.wait_for_selector('.people-list');g.click(f'text={say[3]}');g.click(f'dialog >> text={say[4]}');g.wait_for_selector('.card')
with sync_playwright() as p:
    b=chrome(p)
    for lang,(one,two,progress,rules,names_tab,search,yes_title,popular) in TEXT.items():
        to=P/'fastlane/metadata/android'/lang/'images/phoneScreenshots';to.mkdir(parents=True,exist_ok=True);r=random.Random(7)
        srv=serve(names);a,c=(phone(b,412,870,locale=lang,color_scheme='light') for _ in range(2))
        begin(a,srv.url,one,SAY[lang]);use(c,invite(a,two))
        common=[n.name for n in names.list if 'M' in n.series and sum(n.series['M'])>3000]
        for g,yes in ((a,LIKED[:14]),(c,LIKED[5:])):
            for n in yes: api(g,'vote',{'name':n,'vote':'yes'})
            for n in [x for x in common if x not in LIKED][:60]: api(g,'vote',{'name':n,'vote':r.choice(['no','no','maybe'])})
        for g in (a,c,a): sync(g)
        pretty={'Magnus','Lauge','Vilfred','Birk','Sigurd','Felix','Mikkel','Gustav','Holger','Alfred','Arthur','Frederik','August','Hugo','Christian','Oskar','Marius','Silas','Sander','Erik'}
        a.click(f'nav >> text={rules}')
        for i in (0,5): a.locator('input.switch').nth(i).click();a.wait_for_timeout(200)
        sync(a);sync(c);a.evaluate('scrollTo(0,0)')
        def shot(i): i==4 and a.wait_for_selector('#toast.show',state='detached',timeout=9000);a.wait_for_timeout(700);a.screenshot(path=to/f'{i}.png')
        shot(4)
        a.click(f'button:text-is("{popular}")');sync(a);a.click(f'nav >> text={names_tab}')
        for _ in range(120):
            if a.locator('.card h1,.card .name').first.inner_text().strip() in pretty: break
            a.keyboard.press('ArrowLeft');a.wait_for_timeout(260)
        else: check(False,'a familiar name')
        shot(1)
        a.click(f'nav >> text={search}');a.fill('input[type=search]','Aksel');a.wait_for_timeout(900);a.locator('.names button',has_text='Aksel').first.click();a.wait_for_selector('.about');a.locator('.about [role=tab],.about .tabs button,.about button').nth(1).click();shot(2)
        a.goto(srv.url);a.click(f'nav >> text={progress}');a.wait_for_timeout(300);a.locator('h2',has_text=yes_title).evaluate("e=>e.scrollIntoView()");shot(3)
    b.close()
print('ERRORS',errs)
