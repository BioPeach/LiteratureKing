"""Render the native crown/book icon independently at every Windows DPI."""
from functools import lru_cache
from pathlib import Path
import io, json, os, re, struct, threading, time, uuid

from library import ROOT
PREFS=ROOT/'Database/appearance.json'
BASE=dict(mode='light',density='normal',tint=45,size=14,quality='auto',contrast=0)
SIZES=(16,20,24,28,32,36,40,44,48,56,60,64,72,80,96,128,256)

def check(x):
    for k,options in dict(mode=('light','dark','system'),density=('compact','normal','relaxed'),quality=('auto','high','light')).items():
        if x.get(k) not in options:raise ValueError('外观选项无效')
    for k,a,b in [('size',12,19),('tint',0,100),('contrast',0,100)]:
        if type(x.get(k))!=int or not a<=x[k]<=b:raise ValueError('外观参数无效')
    if not re.fullmatch(r'#[a-fA-F0-9]{6}',x.get('color','')):raise ValueError('主题色无效')
    return {k:x[k] for k in (*BASE,'color')}

def values():
    try:return check(json.loads(PREFS.read_text('utf8')))
    except (ValueError,AttributeError,OSError,TypeError):
        try:color=(ROOT/'Database/theme-color.txt').read_text('ascii').strip()
        except (UnicodeError,OSError):color=''
        return dict(BASE,color=color if re.fullmatch(r'#[a-fA-F0-9]{6}',color) else '#2657bf')

def save(x):
    v=check(x)
    for path,data in ((PREFS,json.dumps(v)),(PREFS.with_name('theme-color.txt'),v['color'])):
        tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
        tmp.write_text(data,'ascii')
        os.replace(tmp,path)
    return v

@lru_cache(maxsize=6)
def icons(color):
    from PIL import Image,ImageDraw
    header=struct.pack('<HHH',0,1,len(SIZES))
    offset=len(header)+len(SIZES)*16
    parts=[]
    for n in SIZES:
        k=6
        size=n*k
        im=Image.new('RGBA',(size,size))
        pen=ImageDraw.Draw(im)
        pen.rounded_rectangle((0,0,size-1,size-1),round(size*.224),color)
        def poly(points,fill):
            pen.polygon([(round(x*size),round(y*size)) for x,y in points],fill=fill)
        pale=sum(a*b for a,b in zip(bytes.fromhex(color.lstrip('#')),(.21,.72,.07)))>188
        gold='#ffcf50' if not pale else '#a85600'
        if n<28:poly([(.25,.15),(.40,.24),(.5,.095),(.60,.24),(.75,.15),(.68,.344),(.50,.394),(.32,.344)],gold)
        else:poly([(.272,.165),(.405,.25),(.50,.106),(.595,.25),(.728,.165),(.663,.34),(.50,.39),(.337,.34)],gold)
        a=round(n*.14)/n;gap=max(round(n*.033),1)/n
        poly([(a,.365),(.5-gap,.469),(.5-gap,.835),(a,.73)],'#16315a' if pale else '#d5e7ff')
        poly([(1-a,.365),(.5+gap,.469),(.5+gap,.835),(1-a,.73)],'#243b62' if pale else '#ffffff')
        buf=io.BytesIO()
        im.resize((n,n),Image.Resampling.LANCZOS).save(buf,format='PNG')
        data=buf.getvalue()
        header+=struct.pack('<BBBBHHII',n%256,n%256,0,0,1,32,len(data),offset)
        offset+=len(data);parts.append(data)
    return header+b''.join(parts)

def watch(_legacy_pid=None):
    # The server outlives closed windows. Edge can reuse its browser process
    # on a later launch, even when the short-lived launcher has already exited.
    def monitor():
        import pythoncom
        pythoncom.CoInitialize()
        try:
            track()
        finally:
            pythoncom.CoUninitialize()
    def track():
        import win32gui as gui,win32process as proc,ctypes,taskbar
        u=ctypes.windll.user32
        exe=ROOT/(taskbar.NAME+'.exe')
        profile=ROOT/'WindowProfile'
        try:taskbar.repair_desktop(exe)
        except Exception:pass
        handles={}
        def refresh(hwnd,unused):
            if not gui.IsWindowVisible(hwnd) or gui.GetClassName(hwnd)!='Chrome_WidgetWin_1':return
            if taskbar.NAME not in gui.GetWindowText(hwnd):return
            owner=proc.GetWindowThreadProcessId(hwnd)[1]
            if not taskbar.app_process(owner,profile):return
            # Edge can replace the ID after title/icon initialization. Check
            # independently from the theme cache and retry on the next pass.
            try:taskbar.identify_window(hwnd,exe)
            except Exception:pass
            dpi=u.GetDpiForWindow(hwnd) or 96
            color=values()['color']
            if handles.get(hwnd,())[:2]==(dpi,color):return
            path=ROOT/'Database/current-window.ico'
            tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
            tmp.write_bytes(icons(color));tmp.replace(path)
            prev=handles.get(hwnd,())[2:]
            fresh=[]
            for large,metric in [(0,49),(1,11)]:
                size=u.GetSystemMetricsForDpi(metric,dpi) or (32 if large else 16)
                h=gui.LoadImage(0,str(path),1,size,size,16)
                gui.SendMessageTimeout(hwnd,0x80,large,h,2,1000)
                fresh.append(h)
            handles[hwnd]=(dpi,color,*fresh)
            for old in prev:gui.DestroyIcon(old)
        def visit(hwnd,unused):
            try:refresh(hwnd,unused)
            except Exception:pass  # A window or process may disappear during enumeration.
        tick=0
        while True:
            try:
                gui.EnumWindows(visit,None)
                for hwnd in list(handles):
                    if not gui.IsWindow(hwnd):
                        for icon in handles.pop(hwnd)[2:]:gui.DestroyIcon(icon)
            except Exception:pass
            time.sleep(.25 if tick<12 else 1.25)
            tick+=1
    if os.name=='nt':threading.Thread(target=monitor,daemon=True).start()
