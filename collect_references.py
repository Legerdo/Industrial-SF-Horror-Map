import json, re, urllib.request, urllib.parse, pathlib, hashlib, concurrent.futures, html, io
from datetime import datetime
root=pathlib.Path(__file__).resolve().parent
ref=root/'references'
try:
    from PIL import Image, ImageOps, ImageDraw
except ImportError:
    Image=None
def fetch(u):
    req=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'*/*'})
    with urllib.request.urlopen(req,timeout=12) as resp:
        return resp.read()
jobs=[]
errors=[]
def add(category, label, page, url):
    if url not in [x[3] for x in jobs]:
        jobs.append((category,label,page,url))
pages=[
('dead_space','Pelletier Art Blast','https://pelletier3d.com/projects/elPV8G',9),
('dead_space','Joel Zakrisson Environments','https://joelzakrisson.com/deadspace_environments.html',8),
('dead_space','Liquid Development portfolio','https://www.liquiddevelopment.com/portfolio/dead-space',8),
]
def extract(entry):
    cat,label,page,limit=entry
    try:
        s=fetch(page).decode('utf-8','replace')
        urls=[]
        for m in re.finditer(r'(?:https?://[^\s"<>]+?\.(?:jpe?g|png|webp)(?:\?[^\s"<>]*)?|(?:src|data-src)=["\']([^"\']+\.(?:jpe?g|png|webp)(?:\?[^"\']*)?)["\'])',s,re.I):
            u=html.unescape(m.group(1) or m.group(0))
            u=urllib.parse.urljoin(page,u)
            u=u.split('&quot;')[0].split('&#')[0]
            if re.search(r'favicon|avatar|logo|thumb|/covers/|placeholder|icon|sprite|profile|banner|social|\.gif',u,re.I): continue
            if 'artstation' in u and '/assets/images/' not in u: continue
            if 'squarespace' in page or 'liquiddevelopment' in page:
                if not re.search(r'dead(?:%20|%2B|\+|_|-| )?space|deadspace',u,re.I): continue
            if 'joelzakrisson' in page and not re.search(r'dead.?space|\bds\b|ishimura|/ds_|/ds-|/ds\d',u,re.I): continue
            if u not in urls: urls.append(u)
        return entry,urls[:limit],None
    except Exception as e: return entry,[],str(e)
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
    for entry,urls,err in ex.map(extract,pages):
        if err or not urls: errors.append({'source':entry[2],'error':err or 'No matching images'})
        for u in urls: add(entry[0],entry[1],entry[2],u)
direct=[
('dead_space','Liquid Development industrial environment','https://www.liquiddevelopment.com/portfolio/dead-space','https://images.squarespace-cdn.com/content/v1/615dd9c46ea913604f68e0aa/7e51485a-46eb-488b-93a8-cf90a051b227/Dead%2BSpace%2BWB%2B%2812%29.jpg?format=2500w'),
('dead_space','Joel Boucquemont concept art','https://www.behance.net/gallery/8623411/Dead-Space-concept-art','https://mir-s3-cdn-cf.behance.net/project_modules/max_1200_webp/53d0d68623411.560c079a21dbe.jpg'),
('callisto','Prison interior distributor screenshot','https://meridiem-games.com/en/game/the-callisto-protocol','https://meridiem-games.com/backoffice/public/uploads/games/423/BhZry8.jpg'),
('callisto','Prison concept art','https://www.behance.net/gallery/161793429/The-Callisto-Protocol-Prison','https://mir-s3-cdn-cf.behance.net/project_modules/max_3840/977483161793429.63cac31ad9b80.jpg'),
]
for a in direct: add(*a)
for cat,appid in [('dead_space','1693980'),('callisto','1544020')]:
    page='https://store.steampowered.com/app/'+appid+'/'
    try:
        d=json.loads(fetch('https://store.steampowered.com/api/appdetails?appids='+appid))[appid]['data']
        for x in d.get('screenshots',[]): add(cat,'Official Steam screenshot',page,x['path_full'])
    except Exception as e: errors.append({'source':page,'error':str(e)})
def save(task):
    idx,(cat,label,page,u)=task
    try:
        b=fetch(u)
        if Image is None: raise RuntimeError('Pillow unavailable; cannot decode image')
        im=Image.open(io.BytesIO(b)); im.load()
        w,h=im.size
        if w<700 or h<400: raise ValueError(f'Low resolution {w}x{h}')
        ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp'}.get(im.format)
        if not ext: raise ValueError('Unsupported format '+str(im.format))
        name=f'{cat}/{idx:03d}_{re.sub(r"[^a-z0-9]+","_",label.lower()).strip("_")}{ext}'
        p=ref/name;p.parent.mkdir(exist_ok=True)
        p.write_bytes(b)
        return {'file':name,'title':label,'source_page':page,'image_url':u,'width':w,'height':h,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},None
    except Exception as e: return None,{'source':page,'image_url':u,'error':str(e)}
manifest=[];seen=set()
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
    for item,err in ex.map(save,enumerate(jobs,1)):
        if err: errors.append(err)
        elif item['sha256'] not in seen:
            seen.add(item['sha256']);manifest.append(item)
        else: (ref/item['file']).unlink()
(ref/'manifest.json').write_text(json.dumps({'date':datetime.now().astimezone().isoformat(),'images':manifest,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
if Image and manifest:
    cols=4;cw=320;ch=210
    sheet=Image.new('RGB',(cols*cw,((len(manifest)+cols-1)//cols)*ch),(23,25,29));draw=ImageDraw.Draw(sheet)
    for i,item in enumerate(manifest):
        im=Image.open(ref/item['file']).convert('RGB');im.thumbnail((cw-10,ch-30))
        x=(i%cols)*cw;y=(i//cols)*ch
        sheet.paste(im,(x+(cw-im.width)//2,y+4));draw.text((x+7,y+ch-23),item['file'][:43],fill='white')
    sheet.save(ref/'contact_sheet.jpg',quality=90)
print(json.dumps({'images':len(manifest),'by_category':{c:sum(x['file'].startswith(c+'/') for x in manifest) for c in ['dead_space','callisto']},'errors':errors,'files':[(x['file'],x['width'],x['height']) for x in manifest]},ensure_ascii=False))

