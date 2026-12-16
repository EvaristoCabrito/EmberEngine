"""Single-threaded GLB serialization and map data registration. Never starts a cook."""
from living_bastion import *
import sys
names={'wall0':'Muralha reta','wall30':'Muralha curva 30°','wall60':'Muralha curva 60°','royal':'Muralha da árvore real','gallery':'Abóbada de rocha e raízes','tower':'Torre de tronco','gate':'Portão de raízes','arch':'Arco de galhos','column':'Coluna de raiz','column-twist':'Coluna torcida','column-royal':'Coluna do anel real','vault-low':'Teto baixo das galerias','vault-high':'Teto da nave real','hollow':'Tronco oco','veil':'Passagem entre raízes','stairs8':'Escada de raízes 8 m','stairs4':'Escada de raízes 4 m','banner':'Estandarte apodrecido','trace':'Rastro de seiva','pool':'Poça de seiva','rock':'Rocha rachada','knot':'Nó de seiva','knot-dim':'Nó de seiva fraco','knot-hot':'Nó de seiva intenso','creep':'Raízes rasteiras','fallen':'Galho caído','throne':'Trono e coroa engolida'}
names.update({'relic'+str(j):'Restos engolidos '+str(j) for j in range(1,6)})
names.update({'stump'+str(j):'Toco partido '+str(j) for j in range(1,4)})
def generate(keys):
    mats=list(materials())
    unique(Path('content/backdrops/living-bastion-v02.png'),mats[4][1]['color'])
    registry=[];trunks={}
    for k in sorted(keys):
        mid=prefix+k
        mesh=shape(k,0)
        pts=np.asarray([p for ps,*_ in mesh.data.values() for p in ps])
        center=(pts.min(0)+pts.max(0))*.5
        if k in ('gallery','royal','throne','tower','gate','hollow','arch'):
            trunks[mid]=dict(x=round(-center[0],5),z=round(-center[2],5))
        w,h,z=mesh.save(k,mats)
        shape(k,1).save(k+'-lod1',mats)
        solid=k.startswith(('wall','column','relic','stump','knot')) or k in ('tower','rock','throne','royal','gallery','fallen')
        file='/game/ember/deepashen/living-bastion-v02/'+k
        m=dict(id=mid,name=names[k],kit='deepashen',model=mid,file=file+'.glb',lod1=file+'-lod1.glb',
               height=round(h*1.47,4),width=round(w*1.47,4),footprint='one',section='Santuário das Raízes',blocks=solid,standOn=not solid)
        lum={'knot':(6,5.9,1.93),'knot-dim':(3,5,1.93),'knot-hot':(9,6.5,1.93),'pool':(14,8,1.32),'throne':(21,10,4.2),'hollow':(3,7,7.8),'vault-high':(3,7,6)}
        if k in lum:
            power,radius,height=lum[k]
            m['light']=dict(color=[.34,.51,.82] if k in ('hollow','vault-high') else [1,.219,.047],intensity=power,radius=radius,flicker=0,minHeight=height,offset=[0,0])
        registry.append(m)
    unique(root/'manifest.json',json.dumps(dict(models=registry,trunks=trunks),ensure_ascii=False,indent=2).encode())
def stage(keys):
    manifest=json.loads((root/'manifest.json').read_bytes())
    assert {m['id'] for m in manifest['models']}=={prefix+k for k in keys}
    for k in keys:
        counts=[]
        for suffix in ('','-lod1'):
            p=root/(k+suffix+'.glb')
            data=p.read_bytes()
            magic,version,size,n,typ=struct.unpack_from('<4sIIII',data)
            assert magic==b'glTF' and version==2 and size==len(data)
            g=json.loads(data[20:20+n]);count=0
            projected=np.zeros((2,3))
            for a in g['meshes'][0]['primitives']:
                mat=g['materials'][a['material']]
                assert all(x in mat for x in ('normalTexture','occlusionTexture','pbrMetallicRoughness'))
                def array(ix):
                    acc=g['accessors'][ix];v=g['bufferViews'][acc['bufferView']]
                    return np.frombuffer(data,dtype='<u4' if acc['type']=='SCALAR' else '<f4',count=v['byteLength']//4,offset=28+n+v['byteOffset'])
                ps=array(a['attributes']['POSITION']).reshape(-1,3)
                faces=array(a['indices']).reshape(-1,3)
                assert np.isfinite(ps).all() and faces.max()<len(ps) and ps[:,1].min()>=0
                u,v,w=ps[faces].transpose(1,0,2)
                area=np.cross(v-u,w-u)
                assert np.all(np.linalg.norm(area,axis=1)>0),k
                projected[0]+=np.maximum(area,0).sum(0)
                projected[1]+=np.maximum(-area,0).sum(0)
                count+=len(faces)
            assert (projected>0).all() and np.allclose(*projected,rtol=0.001), (k,projected)
            counts.append(count)
            unique(Path('build/meshes/src-v2/ember/deepashen/living-bastion-v02')/p.name,data)
        assert counts[0]>counts[1],(k,counts)
    return manifest
def publish(maps,manifest):
    active=load('maps/active');models=load('models/models');cat=load('data/editor-catalog');trunks=load('tree-trunks')
    editor=cat['editor']
    assert [active[k] for k in ids[1:]]==[9,8,7]
    assert not any(v['id'].startswith(prefix) for v in models['models'])
    assert not any(k.startswith(prefix) for k in cat['decorations'])
    for model in manifest['models']:
        if model['id']==prefix+'vault-high':
            model['light'].update(offset=[0,-19.5],minHeight=7.5,radius=9)
    models['models']+=manifest['models'];trunks['trunks'].update(manifest['trunks'])
    ref='ember-root-sanctuary-interwoven-root-wall-v02'
    for m in manifest['models']:
        k=m['id']
        cat['decorations'][k]=dict(cat['decorations'][ref],name=m['name'],blockingFootprint=[] if m['standOn'] else None,
            model={a:m[a] for a in ('file','model','height')},size=dict(w=m['width'],h=m['height']),light=m.get('light'),standOn=m['standOn'])
        editor['decoMeta'][k]=editor['decoMeta'][ref].copy()
        editor['decorationInfo'][k]=dict(section=m['section'],tile=None,thumb='',blocksByDefault=m['blocks'])
        editor['architectureOrder'].append(k)
    if m['section'] not in editor['decorationSections']:editor['decorationSections'].append(m['section'])
    outputs={}
    for d in maps:
        key=d['id'];active[key]+=1
        p=Path('content/maps/ember')/f'{key}{active[key]:03}.json'
        assert not p.exists(),p
        assert all(a['id'] in cat['decorations'] for a in d['decorations'])
        outputs[p]=json.dumps(dict(serial=active[key],savedAt=int(time.time()*1000),draft=d),ensure_ascii=False,indent=2).encode()
    for p,b in outputs.items():unique(p,b)
    for key,obj in [('models/models',models),('data/editor-catalog',cat),('tree-trunks',trunks),('maps/active',active)]:
        p=Path('content/'+key+'.json')
        old=p.read_bytes()
        new=json.dumps(obj,ensure_ascii=False,indent=2).encode()
        if old.endswith(b'\n'):new+=b'\n'
        if b'\r\n' in old:new=new.replace(b'\n',b'\r\n')
        assert json.loads(new)==obj
        tmp=p.with_suffix('.living-bastion.tmp')
        with tmp.open('xb') as f:f.write(new)
        assert p.read_bytes()==old
        tmp.replace(p)
if __name__=='__main__':
    maps=[layout(i) for i in range(1,4)]
    for d in maps:validate(d)
    keys={a['id'][len(prefix):] for d in maps for a in d['decorations'] if a['id'].startswith(prefix)}
    assert keys==names.keys(),keys^names.keys()
    if '--generate' in sys.argv:generate(keys)
    manifest=stage(keys)
    print(len(keys),'models verified at both levels')
    if '--publish' in sys.argv:publish(maps,manifest)
