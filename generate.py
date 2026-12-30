"""Generate two self-contained SVGs using only the public contribution calendar."""
from datetime import date, timedelta
from html import unescape
from pathlib import Path
from urllib.request import Request, urlopen
import re, sys, os
from xml.etree import ElementTree as ET

def read_public(user):
    if not re.fullmatch(r'[a-zA-Z0-9-]{1,39}',user):
        raise ValueError('Invalid account')
    def read(path):
        req=Request('https://github.com'+path,headers={'User-Agent':'Mozilla/5.0','Accept':'text/html','Accept-Language':'en-US'})
        if '?' in path:req.add_header('X-Requested-With','XMLHttpRequest')
        with urlopen(req,timeout=25) as r:
            return r.read().decode('utf-8')
    html=read('/'+user)
    link=re.search(r'<include-fragment[^>]*src="(/[^"]+tab=contributions[^"]*)"',html)
    if not link or not link[1].startswith('/'+user+'?'):
        raise ValueError('Public contribution panel unavailable')
    fragment=read(unescape(link[1]))
    labels=dict(re.findall(r'for="(contribution-day-component-[\d-]+)"[^>]*>\s*(No|[\d,]+) contributions? on',fragment))
    entries=sorted(re.findall(r'data-date="([\d-]+)"[^>]*?id="(contribution-day-component-[\d-]+)"[^>]*?data-level="([0-4])"',fragment))
    days=[(date.fromisoformat(d),int(l),int(labels[key].replace('No','0').replace(',',''))) for d,key,l in entries]
    total=re.search(r'([\d,]+)\s+contributions?\s+in the last year',fragment)
    if not total or int(total[1].replace(',',''))!=sum(n for d,l,n in days):
        raise ValueError('Calendar total mismatch')
    if not 365<=len(days)<=372 or any(d!=days[0][0]+timedelta(days=i) or bool(l)!=bool(n) for i,(d,l,n) in enumerate(days)):
        raise ValueError('Unexpected calendar structure')
    return days

def route(active,cols):
    # Enter every occupied column at a boundary and sweep it exactly once.
    points=[]
    y=6
    for x in reversed(range(cols)):
        points.append((x,y))
        if any(i==x for i,j in active):
            dest=6-y
        elif any(i==x-1 for i,j in active):
            dest=0 if y<3 else 6
        else:
            dest=(3,3,3,2,2,2,3,4,4,4,3,3)[x%12]
        while y!=dest:
            y+=1 if dest>y else -1
            points.append((x,y))
    if not active.issubset(points) or len(points)!=len(set(points)):
        raise ValueError('Incomplete route')
    return points

themes={
'dark':('#090f13','#eaf6f3','#a2b5be','#25333b',['#1c292e','#104934','#128352','#21bc6c','#67ef90'],'#b5faff','#36caff','#101d24'),
'light':('#ffffff','#15221e','#54645c','#d4dfd9',['#e9efec','#a7e9ad','#58c775','#29964b','#126332'],'#023c77','#1688ea','#edf6fc')
}
def svg(days,theme):
    bg,fg,muted,border,colors,head,tail,chip=themes[theme]
    offset=(days[0][0].weekday()+1)%7
    vals={divmod(i+offset,7):(d,l,n) for i,(d,l,n) in enumerate(days)}
    active={pos for pos,(_,_,n) in vals.items() if n}
    cols=max(x for x,y in vals)+1
    points=route(active,cols)
    hit={p:i for i,p in enumerate(points)}
    dx=16
    left=(960-cols*dx)//2+14
    total=sum(n for d,l,n in days)
    peak=max(n for d,l,n in days)
    dur=max(len(points)+26, int(len(points)*1.08)+15)
    start=8
    out=[]
    add=out.append
    def rect(x,y,w,h,fill,r=3,attrs=''):
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" {attrs}/>')
    def text(x,y,s,sz,fill,wt=400,align='start'):
        add(f'<text x="{x}" y="{y}" fill="{fill}" font-size="{sz}" font-weight="{wt}" text-anchor="{align}">{s}</text>')
    def xy(p):return left+dx*p[0],121+16*p[1]
    def tr(p):
        x,y=xy(p)
        return f'translate({x}px,{y}px)'
    def percent(k):return f'{100*k/dur:.4f}%'
    def rgb(a,b,r):
        return '#'+''.join(f'{int(int(a[i:i+2],16)*(1-r)+int(b[i:i+2],16)*r):02x}' for i in [1,3,5])
    add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 290" width="960" height="290" role="img" aria-label="{total} contributions on {len(active)} active days. Daily peak {peak}.">')
    add('<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}')
    add(f'.go{{animation-duration:{dur*.1:.1f}s;animation-timing-function:linear;animation-iteration-count:infinite}}')
    add('@keyframes run{0%{opacity:1;transform:'+tr(points[0])+'}')
    for j,p in enumerate(points):
        add(percent(j+start)+'{transform:'+tr(p)+'}')
    add(percent(start+len(points))+'{opacity:1}'+percent(start+len(points)+3)+'{opacity:0;transform:'+tr(points[-1])+'}100%{opacity:0;transform:'+tr(points[-1])+'}}')
    for p in sorted(active):
        j=hit[p]+start
        add('@keyframes eat'+str(j)+'{0%,'+percent(j-.35)+'{opacity:1}'+percent(j+.3)+',94%{opacity:0}99%,100%{opacity:1}}')
        add('@keyframes bank'+str(j)+'{0%,'+percent(j-.35)+'{opacity:0}'+percent(j+.3)+',94%{opacity:1}99%,100%{opacity:0}}')
    add('@media(prefers-reduced-motion:reduce){.go{animation:none!important}.snake{display:none}}</style>')
    rect(.6,.6,958.8,288.8,bg,14,f'stroke="{border}"')
    for x,number,label in [(32,total,'Contributions'),(200,len(active),'Active days'),(355,peak,'Peak day')]:
        text(x,45,number,28,fg,650)
        text(x,68,label,15,muted)
    for x in (172,327):rect(x,23,1,45,border,0)
    text(926,39,'GitHub activity',19,fg,600,'end')
    text(926,64,days[0][0].strftime('%d %b %Y')+' – '+days[-1][0].strftime('%d %b %Y'),15,muted,400,'end')
    rect(31,83,898,1,border,0)
    for (x,y),(d,l,n) in vals.items():
        a,b=xy((x,y))
        if d.day==1 and x<=cols-2:text(a,109,d.strftime('%b'),14,muted)
        if x==1 and y in (1,3,5):text(left-10,b+11,d.strftime('%a'),13,muted,400,'end')
        rect(a,b,13,13,colors[0])
        if n:
            j=hit[(x,y)]+start
            rect(a,b,13,13,colors[l],3,f'class="go" style="animation-name:eat{j}"')
    text(32,264,'Trail',15,fg,600)
    rect(71,253,12,12,tail)
    text(100,264,'Collected contributions',14,muted)
    # Transfer eaten contributions to a strip, with width proportional to daily totals.
    cursor=288
    for p in sorted(active,key=hit.get):
        d,l,n=vals[p]
        width=415*n/total
        j=hit[p]+start
        rect(cursor,255,max(.4,width-.6),7,colors[l],1,'class="go" style="animation-name:bank'+str(j)+';opacity:0"')
        cursor+=width
    text(741,264,'Less',14,muted)
    for i,col in enumerate(colors):rect(781+i*19,252,13,13,col)
    text(884,264,'More',14,muted)
    add('<g class="snake">')
    for i in reversed(range(11)):
        size=14 if i==0 else 13-(i//4)
        pos=(13-size)/2
        add(f'<g class="go" style="animation-name:run;animation-delay:{i*.1:.1f}s;opacity:0">')
        rect(pos,pos,size,size,rgb(head,tail,min(i/5,1)),4,f'opacity="{1-i*.066:.2f}"')
        if not i:
            for x in (2.7,8.1):rect(x,3.5,2.2,3.2,bg,1)
        add('</g>')
    add('</g></svg>')
    data=''.join(out)
    ET.fromstring(data)
    return data

if __name__=='__main__':
    user=os.environ.get('GITHUB_REPOSITORY_OWNER') or sys.argv[1]
    days=read_public(user)
    assets={theme:svg(days,theme) for theme in themes}
    dest=Path(__file__).resolve().parent/'assets'
    dest.mkdir(exist_ok=True)
    for theme,value in assets.items():
        (dest/('snake-'+theme+'.svg')).write_text(value,encoding='utf-8')
    print(len(days),'days;',sum(n for d,l,n in days),'contributions;',sum(n>0 for d,l,n in days),'active days;',max(n for d,l,n in days),'peak')
