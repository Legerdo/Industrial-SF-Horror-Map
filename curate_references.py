import json, pathlib, urllib.request, re, html, io, hashlib, concurrent.futures
from PIL import Image, ImageDraw
root=pathlib.Path(__file__).resolve().parent
ref=root/'references'
doc=json.loads((ref/'manifest.json').read_text(encoding='utf-8'))
# Visually reviewed contact sheet; remove only known generated duplicate / character-focused files.
drop={1,3,5,7,17,30,31,33,34,36,37,40,41}
keep=[]
for x in doc['images']:
    p=ref/x['file']
    if int(p.name[:3]) in drop:
        assert p.resolve().is_relative_to(ref.resolve())
        p.unlink(missing_ok=True)
    else: keep.append(x)
doc['images']=keep
doc['excluded_after_visual_review']=sorted(drop)
def fetch(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'*/*'}),timeout=10) as r:return r.read()
jobs=[
('callisto','lee_souder_prison_catwalk','https://www.behance.net/gallery/161793429/The-Callisto-Protocol-Prison','https://i.pinimg.com/originals/1c/7d/da/1c7dda476922a5438139ac132c7fb63a.jpg'),
('callisto','leeda_hallway_concept','https://www.pinterest.com/pin/the-callisto-protocol_hallway2-leeda-in-2025--612208143130335474/','https://i.pinimg.com/originals/6d/e2/51/6de251f201249c69dc590262dfd6581d.jpg'),
('callisto','prison_corridor_gameplay','https://www.ausgamers.com/news/read/3645441/the-callisto-protocol-review-beware-the-biophage','https://www.ausgamers.com/gameres/7915/images/695/01-12-2022_00-30-39-yzylx4jf.jpg'),
('real_industrial','turbine_hall','https://www.nuclearstudykenya.info/supply-chain.html','https://www.nuclearstudykenya.info/turbine%20hall.jpg'),
('real_industrial','edf_machine_hall','https://www.edf.fr/la-centrale-nucleaire-du-tricastin/les-actualites-de-la-centrale-nucleaire-du-tricastin/une-salle-des-machines-monumentale-au-coeur-de-la-centrale-du-tricastin','https://www.edf.fr/sites/groupe/files/styles/img_768x576/public/2026-03/EDF_SUIVI_M_21-12-2020-A5%C2%A9CRESPEAU-4740.jpg?itok=yNh0kxGW'),
('real_industrial','ship_engine_room','https://www.werkina-werkendam.nl/post/stap-in-de-wereld-die-machinekamer-heet','https://static.wixstatic.com/media/9b84ec_27d10e9e4ea6458fb0769f40b21c091e~mv2.jpg/v1/fill/w_1000%2Ch_667%2Cal_c%2Cq_85%2Cusm_0.66_1.00_0.01/9b84ec_27d10e9e4ea6458fb0769f40b21c091e~mv2.jpg'),
('real_industrial','cleanroom_drug_facility','https://www.autodesk.com/customer-stories/pm-group-construction-talent-management-story','https://images.ctfassets.net/v7wr16nrr0mz/5VrDzDv1Z52oXMIhnn2iAJ/6b23a61d0a71ddaa0c263cc0c94ab1df/pm-group-drug-facility-1920x1080.jpg'),
('real_industrial','pharma_process_facility','https://prtimes.jp/main/html/rd/p/000000327.000065135.html','https://prcdn.freetls.fastly.net/release_image/65135/327/65135-327-6b9c3edeb41cd0e05af34f7935b7131e-2880x1920.jpg?auto=webp&bg-color=fff&fit=bounds&format=jpeg&height=1350&quality=85%2C65&width=1950')]
def save(task):
    i,(cat,label,page,u)=task
    try:
        b=fetch(u);im=Image.open(io.BytesIO(b));im.load()
        w,h=im.size
        if w<700 or h<400:raise ValueError(f'Low res {w}x{h}')
        ext={'JPEG':'.jpg','PNG':'.png','WEBP':'.webp'}[im.format]
        name=f'{cat}/{i:03d}_{label}{ext}';p=ref/name;p.parent.mkdir(exist_ok=True);p.write_bytes(b)
        return {'file':name,'title':label,'source_page':page,'image_url':u,'width':w,'height':h,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},None
    except Exception as e:return None,{'source':page,'image_url':u,'error':str(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
    for item,err in ex.map(save,enumerate(jobs,43)):
        if item:doc['images'].append(item)
        else:doc['errors'].append(err)
doc['images'].sort(key=lambda x:x['file'])
(ref/'manifest.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf-8')
for cat in ['dead_space','callisto','real_industrial']:
    items=[x for x in doc['images'] if x['file'].startswith(cat+'/')]
    if not items:continue
    cols=3;cw=400;ch=250
    sheet=Image.new('RGB',(cols*cw,((len(items)+cols-1)//cols)*ch),(23,25,29));d=ImageDraw.Draw(sheet)
    for i,x in enumerate(items):
        im=Image.open(ref/x['file']).convert('RGB');im.thumbnail((cw-12,ch-30))
        a=(i%cols)*cw;b=(i//cols)*ch
        sheet.paste(im,(a+(cw-im.width)//2,b+4));d.text((a+7,b+ch-22),x['file'].split('/')[1][:50],fill='white')
    sheet.save(ref/f'contact_sheet_{cat}.jpg',quality=92)
# Rebuild overview after curation.
items=doc['images'];cw=320;ch=210;cols=4
sheet=Image.new('RGB',(cw*cols,ch*((len(items)+cols-1)//cols)),(23,25,29));d=ImageDraw.Draw(sheet)
for i,x in enumerate(items):
    im=Image.open(ref/x['file']).convert('RGB');im.thumbnail((cw-10,ch-30));a=i%cols*cw;b=i//cols*ch;sheet.paste(im,(a+(cw-im.width)//2,b+4));d.text((a+7,b+ch-23),x['file'][:43],fill='white')
sheet.save(ref/'contact_sheet.jpg',quality=90)
assert all((ref/x['file']).is_file() and hashlib.sha256((ref/x['file']).read_bytes()).hexdigest()==x['sha256'] for x in items)
print(json.dumps({'count':len(items),'categories':{c:sum(x['file'].startswith(c+'/') for x in items) for c in ['dead_space','callisto','real_industrial']},'total_bytes':sum(x['bytes'] for x in items),'new_errors':doc['errors'][5:]},ensure_ascii=False))

