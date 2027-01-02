"""What the browser tests share: a server on real names, Chrome, and checks that print ok or FAIL."""
import json,os,pathlib,re,socket,sys,tempfile,threading,time
P=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(P));sys.dont_write_bytecode=True
import server
OUT=tempfile.mkdtemp(prefix='navnefinder-');os.chdir(OUT);print('screenshots in',OUT)
errs=[]

class Name:
    def __init__(self,line):
        self.name,self.gender,o,self.of,m,f,_,*_=line.split('\t');self.low=self.name.lower();self.origins=[x for x in o.split(',') if x]
        self.series={k:[int(x) for x in v.split(',')] for k,v in (('M',m),('F',f)) if v}

def read(names):
    head,*lines=names.files['/data/names'][0].decode().split('\n');names.list=[Name(l) for l in lines];names.by={n.name:n for n in names.list};names.head=json.loads(head);return names

def serve(names,db=None,port=0,**k):
    srv=server.make_server(db or tempfile.mkdtemp(dir=OUT)+'/t.db',names,port=port,**k);srv.app=srv.RequestHandlerClass.app;srv.clients=[];accept=srv.get_request
    def get():
        c=accept();srv.clients.append(c[0]);return c
    srv.get_request=get
    threading.Thread(target=srv.serve_forever,kwargs={'poll_interval':.02},daemon=True).start();srv.url=f'http://127.0.0.1:{srv.server_address[1]}/';return srv

def stop(srv):
    """Like the end of the process: open connections break too."""
    srv.shutdown();[c.shutdown(socket.SHUT_RDWR) for c in srv.clients if c.fileno()>=0];srv.server_close();srv.app.db.close()

def check(c,m): print('ok  ' if c else 'FAIL',m)

def until(f,m,page=None,wait=8):
    e=time.time()+wait
    while time.time()<e:
        try:
            if f(): return check(True,m)
        except Exception as x:
            if 'context was destroyed' not in str(x): raise
        page.wait_for_timeout(30) if page else time.sleep(.03)
    check(False,m)

def chrome(p): return p.chromium.launch(channel=os.environ.get('CHANNEL','chrome'))

def phone(b,w=375,height=667,**k):
    """A new phone: storage of its own."""
    c=b.new_context(viewport={'width':w,'height':height},device_scale_factor=2,**k);c.set_default_timeout(6000);return page(c)
def page(c):
    g=c.new_page();g.on('pageerror',lambda e:errs.append(str(e)))
    g.on('console',lambda m:m.type in('error','warning') and '401' not in m.text and 'ERR_INTERNET' not in m.text and 'ERR_CONNECTION' not in m.text and errs.append(m.text));return g

def start(g,url,name='Ann'):
    g.goto(url);g.click('text=Start en gruppe');g.click('button:text-is("Drengenavn")');g.fill('input[type=text]',name);g.click('text=Start en gruppe');through(g)
def through(g):
    """From the rules of a new group, past the group page and the offer of a recovery code, to the names."""
    g.click('text=Næste (');g.wait_for_selector('.people-list');g.click('text=Begynd at vælge navne');g.click('dialog >> text=Spring over');g.wait_for_selector('.card')
    api(g,'filters',{'standard':[],'own':[]});g.reload();g.wait_for_selector('.card') # every name, also the rare ones
def invite(a,name=None,**k): return api(a,'invite',{'kind':'join','nickname':name,**k} if name else k)['link']
def join(g,a,name='Ben'):
    """a invites g."""
    use(g,invite(a,name))
def use(g,link):
    g.goto('about:blank');g.goto(link);g.locator('main button.btn.main').click();g.wait_for_selector('.card')
def api(g,path,body=None): return g.evaluate("([p,b])=>import('/store.js').then(s=>s.api(p,b))",[path,body or {}])
def sync(g): return g.evaluate("()=>import('/store.js').then(async s=>{await s.sync(true);return s.getStatus()})")
def sealed(g,rows):
    """[member, id, name, vote, at] as the phones would seal it, for putting into the database."""
    return g.evaluate("""async rows=>{const c=await import('/crypto.js');const k=await c.readKey(localStorage.getItem('navnefinder-key'));
        return Promise.all(rows.map(async([m,i,n,v,at])=>[m,i,await c.seal(k,`answer ${m} ${i}`,[n,v,at],48)]))}""",rows)
