"""Made-up archive, one issue for each rule. Run with the venv's Python in an empty folder: python test_scan.py /path/to/scan.py"""
import bson,struct,subprocess,sys,json,copy,collections
def U(n): return {'name':n,'key':n}
def hist(t,a,*items): return {'created':t,'author':U(a),'items':[dict(zip(('field','from','fromString','to','toString'),i)) for i in items]}
C=lambda v,i='10',old=None,oid=None,f='Component':(f,oid,old,i,v)
def issue(key,H,**k):
    f={'created':'2015-01-01T10:00:00.000+0000','reporter':U('rep'),'creator':U('rep'),'summary':'Printing a page fails','description':'Steps: open a page, then print it.','comments':[],'issuelinks':[]}; now={}
    for h in H:
        for i in h['items']:
            if i['field']=='Component': now.pop(i['from'],None); now.update({i['to']:i['toString']} if i['to'] else {})
    f['components']=[{'id':a,'name':b} for a,b in now.items()]; f['updated']=f['created']; f.update(k)
    return {'key':key,'fields':f,'changelog':{'startAt':0,'total':len(H),'histories':H}}
T1='2015-01-02T10:00:00.000+0000'; ok=[hist(T1,'dev',C('Printing'))]; X=[]
def add(name,want,H=ok,edit=None,**k):
    d=issue(f'P-{len(X)+1}',copy.deepcopy(H),**k)
    if edit: edit(d)
    X.append((name,want,d))
add('plain case',1); add('time zone in the filing time',1,created='2015-01-02T11:30:00.000+0200')
add('set by the reporter',0,[hist(T1,'rep',C('Printing'))]); add('two values at once',0,[hist(T1,'dev',C('Printing'),C('Fonts','11'))])
add('changed after 5 days',0,ok+[hist('2015-01-07T10:00:00.000+0000','dev',C(None,None,'Printing','10'))]); add('changed after 40 days',1,ok+[hist('2015-02-11T10:00:00.000+0000','dev',C(None,None,'Printing','10'))])
add('set at filing, then changed',0,[hist(T1,'dev',C('Printing',old='Fonts',oid='11'))]); add('from a collecting value',1,[hist(T1,'dev',C('Printing',old='General',oid='1'))])
add('to a collecting value',0,[hist(T1,'dev',C('Other','1'))]); add('comment before',0,comments=[{'created':'2015-01-01T12:00:00.000+0000'}]); add('comment after',1,comments=[{'created':'2015-01-03T12:00:00.000+0000'}])
add('attachment before',0,[hist('2015-01-01T12:00:00.000+0000','rep',('Attachment',None,None,'5','a.png'))]+ok); add('attachment after',1,ok+[hist('2015-01-03T12:00:00.000+0000','rep',('Attachment',None,None,'5','a.png'))]); add('comment deleted before',0,[hist('2015-01-01T12:00:00.000+0000','rep',('Comment',None,'x',None,None))]+ok)
add('no list of comments',0,edit=lambda d:d['fields'].pop('comments')); add('log cut short',0,edit=lambda d:d['changelog'].update(total=9)); add('creator is another person',0,creator=U('bot'))
add('title changed later, joins up',1,ok+[hist('2015-01-05T10:00:00.000+0000','dev',('summary',None,'Printing breaks',None,'Printing a page fails'))]); add('title change does not join up',0,ok+[hist('2015-01-05T10:00:00.000+0000','dev',('summary',None,'A',None,'B'))])
add('title changed in the same step',0,[hist(T1,'dev',C('Printing'),('summary',None,'Printing breaks',None,'Printing a page fails'))]); add('e-mail in the text',0,description='Write to someone@example.org about it.'); add('empty description',0,description=None); add('text too long',0,description='x '*600)
add('field about versions',0,[hist(T1,'dev',C('Printing',f='Product version'))]); add('team field',1,[hist(T1,'dev',C('Printing',f='Dev Team'))]); add('set in the filing second',0,[hist('2015-01-01T10:00:00.000+0000','dev',C('Printing'))])
P=[{'id':'10','name':'Printing'}]; F={'id':'11','name':'Fonts'}; late=lambda t:[hist(t,'dev',C('Printing'))]
add('had another component at filing',0,components=P+[F]); add('only the other one is left',0,components=[F]); add('no component is left',0,components=[]); add('no list of components',0,components=None); add('renamed since',1,components=[{'id':'10','name':'Print'}])
add('log without a start',0,edit=lambda d:d['changelog'].pop('startAt')); add('log without a total',0,edit=lambda d:d['changelog'].pop('total')); add('30 days end after the crawl',0,late('2021-12-05T10:00:00.000+0000'),created='2021-12-01T10:00:00.000+0000'); add('30 days end just before it',1,late('2021-12-01T10:00:00.000+0000'),created='2021-11-30T10:00:00.000+0000')
add('another one added after 5 days',0,ok+[hist('2015-01-07T10:00:00.000+0000','dev',C('Fonts','11'))]); add('another one added after 40 days',1,ok+[hist('2015-02-11T10:00:00.000+0000','dev',C('Fonts','11'))])
add('collecting value taken off in the same step',1,[hist(T1,'dev',C(None,None,'General','1'),C('Printing'))]); add('real value taken off in the same step',0,[hist(T1,'dev',C(None,None,'Fonts','11'),C('Printing'))]); add('real value kept, collecting one taken off',0,[hist(T1,'dev',C(None,None,'General','1'),C('Printing'))],components=P+[F])
add('team changes that do not join',0,[hist(T1,'dev',C('Printing',f='Dev Team')),hist('2015-03-11T10:00:00.000+0000','dev',C('Fonts','11','Paper','12',f='Dev Team'))])
E=bson.encode; term=b'\xff\xff\xff\xff'
A=struct.pack('<I',0x8199e26d)+E({'version':'0.1'})+E({'db':'J','collection':'Tr'})+term+E({'db':'J','collection':'Tr','EOF':False})+b''.join(E(d) for *_,d in X[:12])+term+E({'db':'J','collection':'Tr','EOF':False})+b''.join(E(d) for *_,d in X[12:])+term+E({'db':'J','collection':'Tr','EOF':True})+term
p=subprocess.run([sys.executable,sys.argv[1]],input=A,capture_output=True);
if p.returncode: print(p.stderr.decode()[-1500:]); sys.exit(1)
rows=[json.loads(l) for l in open('cases.jsonl')]; got=collections.Counter(x['id'] for x in rows); assert all(x['label'].isdigit() and not x['name'].isdigit() for x in rows),'label is the number, name the word'; bad=[(n,w,got[d['key']]) for n,w,d in X if got[d['key']]!=w]
print(len(X)-len(bad),'of',len(X),'as expected'); [print('WRONG',b) for b in bad]
r={json.loads(l)['id']:json.loads(l) for l in open('cases.jsonl')}; print('restored title:',r['P-17']['text'].split('\n')[0] if 'P-17' in r else None)
