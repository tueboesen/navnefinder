"""Not a test: takes the pictures for the app stores (fastlane/), in both languages, and the one in the README (docs/).
The groups are made up: two parents, a few weeks and about halfway through the names their filters leave. Look at the
pictures before committing. Needs Pillow."""
import io,random
from common import *
from playwright.sync_api import sync_playwright
from PIL import Image
names=read(server.Names(P/'data'));DAYS=24
SAY={'da':dict(start='Start en gruppe',next='Næste (',begin='Begynd at vælge navne',skip='Spring over',status='Status',rules='Regler',names='Navne',search='Søg',yes='Alle siger ja',far='Hvor langt er I?',popular='Populære',own='Enkle filtre'),
     'en':dict(start='Start a group',next='Next (',begin='Start choosing names',skip='Skip',status='Progress',rules='Rules',names='Names',search='Search',yes='Everyone says yes',far='How far',popular='Popular',own='Simple filters')}
BOYS='Viggo Aksel Otto Storm Elias Johan Asger Karl Bertil Ebbe Konrad Albert Anton Theo'.split();GIRLS='Freja Alma Signe Asta Karla Liv Ellen Agnes Vigga Ingrid Astrid Esther Ronja Solveig'.split()
NEXT={'M':'Magnus Lauge Vilfred Birk Sigurd Felix Mikkel Gustav Holger Alfred Arthur Frederik August Hugo Christian Oskar Marius Silas Sander Erik'.split(),
      'F':'Clara Ida Emma Sofia Josefine Laura Mathilde Nora Olivia Frida Marie Johanne Luna Ella Maja Anna Caroline Victoria Cecilie Emilie'.split()}

def begin(g,url,name,say,which):
    g.goto(url);g.click(f'text={say["start"]}');g.locator('form .seg button').nth(which).click();g.fill('input[type=text]',name);g.click(f'button:text-is("{say["start"]}")')
    g.click(f'text={say["next"]}');g.wait_for_selector('.people-list');g.click(f'text={say["begin"]}');g.click(f'dialog >> text={say["skip"]}');g.wait_for_selector('.card')

def answers(ids,sex,liked):
    """Three and a half weeks: each reads a part of the names, and then what the other liked."""
    r=random.Random(11);pool=[n.name for n in names.list if n.series.get(sex,[0])[-1]>=3 and n.name not in liked and n.name not in NEXT[sex] and not re.search(r'[\s-]',n.name)];r.shuffle(pool)
    pool=pool[:int(len(pool)*.52)];both=liked[:11];one=liked[11:];now=int(time.time())
    weight=[0 if d in (5,12,13,20) else r.uniform(.5,1.6)*(1.3 if d>16 else 1) for d in range(DAYS)];rows=[];at=0
    for d in range(DAYS):
        n=round(len(pool)*weight[d]/sum(weight));today=pool[at:at+n];at+=n;seconds=[now-(DAYS-1-d)*86400-5400,now-(DAYS-1-d)*86400-9000]
        def say(who,name,vote): seconds[who]+=r.choice((2,2,3,3,4,6));rows.append((ids[who],f'picture-{len(rows):06}',name,vote,min(seconds[who],now-60)*1000))
        for i,name in enumerate(today):
            vote=r.choices(('no','maybe','yes'),(90,6,4))[0];say(i%2,name,vote)
            if vote!='no' and (d<DAYS-4 or r.random()<.3): say(1-i%2,name,'no' if r.random()<.93 else 'maybe')
        for i,name in enumerate(both):
            if i*2+1==d: say(0,name,'yes');say(1,name,'yes')
        for i,name in enumerate(one):
            if d==DAYS-3+i%2: say(0,name,'yes')
    return rows

def group(b,lang,say,people,sex,w,h):
    srv=serve(names);a,c=(phone(b,w,h,locale=lang,color_scheme='light') for _ in range(2))
    begin(a,srv.url,people[0],say,'MF'.index(sex));use(c,invite(a,people[1]));app=srv.app
    ids=[m['id'] for m in app.all('SELECT id FROM members ORDER BY id')];code=app.one('SELECT code FROM groups')[0]
    app.db.executemany('INSERT INTO log(group_code,member_id,id,data) VALUES(?,?,?,?)',[(code,*row) for row in sealed(a,answers(ids,sex,BOYS if sex=='M' else GIRLS))]);app.db.commit()
    a.click(f'nav >> text={say["rules"]}')
    for i in (0,5): a.locator('input.switch').nth(i).click();a.wait_for_timeout(200)
    a.click(f'button:text-is("{say["popular"]}")')
    for g in (a,c,a): sync(g)
    return srv,a

def shot(g):
    g.wait_for_selector('#toast.show',state='detached',timeout=9000);g.wait_for_timeout(700);return g.screenshot()
def card(g,say,sex):
    g.goto(g.url.split('#')[0]);g.wait_for_selector('.card');g.click(f'nav >> text={say["names"]}')
    for _ in range(80):
        if g.locator('.card h1,.card .name').first.inner_text().strip() in NEXT[sex]: return shot(g)
        g.keyboard.press('ArrowLeft');g.wait_for_timeout(260)
    check(False,'a familiar name')
def about(g,say,name,tab):
    g.click(f'nav >> text={say["search"]}');g.fill('input[type=search]',name);g.wait_for_timeout(900);g.locator('.names button',has_text=name).first.click();g.wait_for_selector('.about')
    g.locator('.about button').nth(tab).click();x=shot(g);g.keyboard.press('Escape');return x
def status(g,say,lists=False):
    g.click(f'nav >> text={say["status"]}');g.wait_for_timeout(500)
    g.locator('h2',has_text=say['yes' if lists else 'far']).evaluate('e=>e.scrollIntoView()')
    return shot(g)

with sync_playwright() as p:
    b=chrome(p)
    for lang,people in {'da-DK':('Sofie','Jonas'),'en-US':('Emma','Jack')}.items():
        say=SAY[lang[:2]];srv,a=group(b,lang,say,people,'M',412,870);to=P/'fastlane/metadata/android'/lang/'images/phoneScreenshots';to.mkdir(parents=True,exist_ok=True)
        for i,x in enumerate((status(a,say),status(a,say,True),about(a,say,'Aksel',1),card(a,say,'M')),1): (to/f'{ {1:3,2:4,3:2,4:1}[i] }.png').write_bytes(x)
        a.click(f'nav >> text={say["rules"]}');a.click('button:text-is("Smart")');a.evaluate("document.querySelector('#main').scrollTop=0;scrollTo(0,0)");(to/'5.png').write_bytes(shot(a))
        a.locator('h2',has_text=say['own']).evaluate('e=>e.scrollIntoView()');(to/'6.png').write_bytes(shot(a))
    say=SAY['en'];srv,a=group(b,'en-GB',say,('Anna','Bo'),'F',375,720);last=status(a,say);print(a.inner_text('#main')[:420].replace('\n',' | '));facts=[about(a,say,'Freja',i) for i in (0,1)];row=[card(a,say,'F'),*facts,last]
    out=Image.new('RGB',(4*375+3*20,720),'white')
    for i,x in enumerate(row): out.paste(Image.open(io.BytesIO(x)).convert('RGB').resize((375,720),Image.LANCZOS),(i*395,0))
    out.save(P/'docs/screenshots.png',optimize=True);b.close()
print('ERRORS',errs)
