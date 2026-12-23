"""Bilingual query planning. Only the user's query goes to the chosen model."""
import base64, json, re, os, uuid
from urllib.parse import urlsplit
import httpx
import library as L

def path():return L.ROOT/'Database/model250.json'

def load():
    return json.loads(path().read_text('utf8')) if path().is_file() else {}

def view():
    data=load()
    return dict(endpoint=data.get('endpoint',''),model=data.get('model',''),protected=bool(data.get('key')))

def address(url):
    p=urlsplit(url)
    if not p.hostname or p.username is not None or p.password is not None or p.query or p.fragment or '\\' in url or re.search(r'\s',url):
        raise ValueError('请填写不含凭据和参数的模型接口地址')
    if p.scheme!='https' and not (p.scheme=='http' and p.hostname in ('127.0.0.1','localhost','::1')):
        raise ValueError('远程模型仅支持 HTTPS，HTTP 仅限本机回环')
    return url.rstrip('/')

def save(x):
    if x.get('clear'):
        path().unlink(missing_ok=True)
        return view()
    url=address(x['endpoint'].strip())
    model=x['model'].strip()
    if not model or len(model)>180:raise ValueError('请填写模型名')
    data=dict(endpoint=url,model=model)
    if x.get('remember'):
        key=x.get('key','').strip()
        if key:
            try:
                import win32crypt
                data['key']=base64.b64encode(win32crypt.CryptProtectData(key.encode(),'LK model',None,None,None,1)).decode()
            except Exception:raise ValueError('系统加密不可用，请取消记住密钥') from None
        else:
            old=load()
            if old.get('endpoint')==url and old.get('key'):data['key']=old['key']
            elif old.get('key'):raise ValueError('地址变化后需重新输入密钥')
    tmp=path().with_suffix('.'+uuid.uuid4().hex+'.tmp')
    tmp.write_text(L.enc(data),'utf8')
    os.replace(tmp,path())
    return view()

def expand(q,key=''):
    d=load()
    if not d:raise ValueError('请先配置模型')
    url=address(d['endpoint'])
    if not url.endswith('/chat/completions'):url+='/chat/completions'
    if not key and d.get('key'):
        try:
            import win32crypt
            key=win32crypt.CryptUnprotectData(base64.b64decode(d['key']),None,None,None,1)[1].decode()
        except Exception:raise ValueError('无法解密，请重新保存密钥') from None
    headers={'Authorization':'Bearer '+key} if key else {}
    payload=dict(model=d['model'],messages=[dict(role='system',content='Turn the question into up to 7 precise bilingual Chinese and English literal search phrases, acronyms or synonyms for a local paper index. Exclude filler words. Return ONLY JSON {"terms":["..."]}.'),dict(role='user',content=q)],max_tokens=450)
    try:
        with httpx.stream('POST',url,headers=headers,json=payload,timeout=28,trust_env=False,follow_redirects=False) as r:
            if r.status_code!=200:raise ValueError('模型接口返回 HTTP '+str(r.status_code))
            buf=bytearray()
            for data in r.iter_bytes():
                buf.extend(data)
                if len(buf)>262144:raise ValueError('模型响应过长')
        msg=json.loads(buf)['choices'][0]['message']['content'].strip()
        o=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',msg,flags=re.I))
        terms=o['terms']
        if not isinstance(terms,list):raise TypeError()
    except httpx.HTTPError:raise ValueError('模型连接失败，请检查网络和接口地址') from None
    except (json.JSONDecodeError,AttributeError,TypeError,IndexError,KeyError):raise ValueError('模型未返回有效的检索词列表') from None
    out=[]
    for v in [q]+terms:
        if isinstance(v,str):
            t=' '.join(v.split())
            if 1<len(t)<=100 and t.casefold() not in {x.casefold() for x in out} and not re.search(r'://|[<>]',t):out.append(t)
        if len(out)>=8:break
    if not out:raise ValueError('无可用扩展词')
    return out

def run(x):
    if x['op']=='model':return view()
    if x['op']=='saveModel':return save(x)
    q=x['query'].strip()
    if not 1<=len(q)<=256:raise ValueError('请输入 1 至 256 字的问题')
    return expand(q,x.get('key','').strip())
