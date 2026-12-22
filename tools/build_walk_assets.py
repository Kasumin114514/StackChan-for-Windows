"""Rebuild the Strider geometry from an offline Yeq6X/stackchan-strider checkout.
Use the same revision as the printed Strider, d434dcb0acd8c33072bb4bd9cef2b98621ebd26f.
The resulting assets are used by strider_view.cpp and walk_rig.py.
Build DLL in the project root with the x64 Native Tools Command Prompt:
cl /nologo /LD /O2 /MT /utf-8 /std:c++17 /EHsc /Fe:tools\\walk_assets\\strider_view.dll tools\\strider_view.cpp
"""
from pathlib import Path
import sys, json, hashlib, shutil, gzip, re, base64, struct

def convert(upstream):
    out = Path(__file__).resolve().parent / 'walk_assets'
    out.mkdir(exist_ok=True)
    for n,fn in [('LICENSE','LICENSE-Strider.txt'),('refs/official_stl/LICENSE-M5_Hardware.txt','LICENSE-M5-Hardware.txt')]:
     shutil.copyfile(upstream/n,out/fn)
    s=(upstream/'docs/viewer.html').read_text('utf8')
    d=json.loads(re.search('<script type="application/json" id="walker-data">(.*?)</script>',s,re.S)[1])
    assert d['frames']==120 and len(d['instances'])==65 and len(d['parts'])==24
    geom=bytearray(struct.pack('<4I',0x53545244,120,len(d['parts']),len(d['instances'])))
    geom+=base64.b64decode(d['body'])+struct.pack('<12f',*d['level'])
    keys=list(d['parts'])
    for key,m in d['parts'].items():
     v=base64.b64decode(m['v']);ids=base64.b64decode(m['i'])
     assert len(ids)==m['tris']*12 and len(v)%12==0
     rgb={'chassis':'#004C97','accent':'#FFB500','link':'#145AA9'}.get(m.get('role'),m['color'])
     flags=(1 if key.startswith('sc_') else 0)|(2 if key in ('sc_eyes','sc_leds') else 0)|(4 if key=='sc_face' else 0)
     geom+=struct.pack('<4I',len(v)//12,m['tris'],int(rgb[1:],16),flags)+v+ids
    for obj in d['instances']:
     mat=base64.b64decode(obj['f']) if 'f' in obj else struct.pack('<12f',*obj['m'])
     assert len(mat) in (48,120*48)
     geom+=struct.pack('<II3f',keys.index(obj['part']),len(mat)//48,*obj['ex'])+mat
    geom+=base64.b64decode(d['feet'])
    doc={k:d[k] for k in ['legs','frames','level','forward','pitch','roll','support','dims']}
    doc['feet']=list(struct.unpack('<1440f',base64.b64decode(d['feet'])))
    doc['hash']=hashlib.sha256(geom).hexdigest()
    doc['source']='https://github.com/Yeq6X/stackchan-strider/tree/d434dcb0acd8c33072bb4bd9cef2b98621ebd26f'
    (out/'strider.bin.gz').write_bytes(gzip.compress(geom,compresslevel=9,mtime=0))
    (out/'positions.json').write_text(json.dumps(doc,separators=(',',':')),encoding='utf8')
    print('Geometry bytes',len(geom),doc['hash'],len(doc['feet']))
    

if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit("Specify the path to the Strider checkout.")
    convert(Path(sys.argv[1]))
