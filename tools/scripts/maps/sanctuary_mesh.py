"""Root sanctuary • closed swept solids, metres, glTF Y up."""
from pathlib import Path
from math import *
import json, struct, io, os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from PIL import Image
root=Path('content/models/deepashen/living-bastion-v02')
tex=Path('content/models/textures')
def unique(p,b):
    p.parent.mkdir(exist_ok=True,parents=True)
    if p.exists():
        assert p.read_bytes()==b,p
    else:
        with p.open('xb') as f:f.write(b)

def materials():
    # Periodic UV fields sample the project's photographic scans. Packed R AO, G roughness, B metal.
    sources=['wisp-dead-bark-v01.jpg','farmhouse-wood-v01-color.jpg','wisp-dead-bark-v01.jpg','wisp-root-soil-v01.jpg','wisp-root-soil-v01.jpg','fire-grave-stone-v01.jpg','mossy-ground.jpg','bone-photo-v01.png','fire-iron-v01.jpg','fabric-detail-v01.jpg','wisp-dead-bark-v01.jpg']
    names=['Casca Retorcida','Cerne Exposto','Rachadura de Seiva','Raiz Terrosa','Chão de Raízes','Rocha da Colina','Musgo Morto','Osso','Ferro oxidado','Vinho desbotado','Seiva viva']
    tints=[(.52,.45,.41),(1.18,1.17,1.14),(.5,.42,.4),(.74,.63,.52),(.65,.56,.49),(.45,.49,.53),(.64,.7,.58),(1,.95,.81),(.57,.41,.31),(.46,.13,.16),(.72,.31,.11)]
    y,x=np.indices((512,512),dtype='f')/512
    u,v=tau*x,tau*y
    for i,src in enumerate(sources):
        a=np.asarray(Image.open(tex/src).convert('RGB').resize((512,512)),dtype='f')
        # Blend across the boundaries in the middle of the tile.
        for ax,w in [(0,v),(1,u)]:
            t=(.5-.5*np.cos(w))[:,:,None]
            a=t*a+(1-t)*np.roll(a,256,axis=ax)
        wave=u+.11*np.sin(v)+.04*np.sin(3*v+2*u)+.016*np.sin(7*v+4*u)
        if i==4:
            wave=np.where(np.cos(4*u+np.sin(v))*np.cos(4*v+np.sin(u))>0,wave,v+.16*np.cos(2*u))
        if i==1:wave=np.sqrt(2.01-np.cos(u)-np.cos(v))*3+.025*np.sin(5*v)
        relief=a.mean(2)/255
        cut=np.abs(np.sin(wave*(17 if i==1 else 5)+.3*np.sin(11*u)+.44*relief))
        if i in (0,1,2,3,4,10):
            relief=relief*.6+.4*cut**.4
            a*= (.54+.55*cut**.4)[:,:,None]
        if i in (1,5,6,9):a=.8*a.mean(2,keepdims=True)+.2*a
        a*=np.array(tints[i])
        dx,dy=[(np.roll(relief,1,k)-np.roll(relief,-1,k))*2.3 for k in (1,0)]
        n=np.stack([dx,dy,np.ones_like(dx)],2)
        n/=np.linalg.norm(n,axis=2,keepdims=True)
        arm=np.stack([.52+.48*relief,(.54 if i in (0,2,5,8,10) else .93)-.17*relief,np.full_like(dx,.78 if i==8 else 0)],2)
        fields={'color':a,'normal':127.5*(n+1),'orm':255*arm}
        if i in (2,10):
            f=np.maximum(0,1-cut/.16)*np.clip(1.6*np.sin(v+3*u)+.2,0,1) if i==2 else .42+.58*relief
            fields['emission']=f[:,:,None]*[255,64,6]
        data={}
        for k,img in fields.items():
            buf=io.BytesIO()
            Image.fromarray(np.clip(img,0,255).astype('uint8')).save(buf,'PNG')
            data[k]=buf.getvalue()
            unique(root/'materials'/f'{i:02}-{k}.png',data[k])
        yield names[i],data

def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def cross(a,b):
    x,y,z=a;u,v,w=b
    return y*w-z*v,z*u-x*w,x*v-y*u
def length(a):return sqrt(sum(x*x for x in a))
def norm(a):
    l=length(a)
    return tuple(x/l for x in a)

class Mesh:
    def __init__(self,lod):
        self.data={}
        self.lod=lod

    def stem(self,m,pts,r,flat=1,twist=0):
        pos,ns,uv,idx=self.data.setdefault(m,([],[],[],[]))
        start=len(pos)
        if isinstance(r,(float,int)):r=[r]*len(pts)
        n=(7 if self.lod else 13) if max(r)>.2 else (5 if self.lod else 8)
        dist=0
        caps=[]
        for j,p in enumerate(pts):
            before=pts[max(0,j-1)];after=pts[min(len(pts)-1,j+1)]
            if j:dist+=length(sub(p,before))
            axis=norm(sub(after,before))
            if not j:side=(1,0,0) if abs(axis[0])<.85 else (0,0,1)
            up=norm(cross(axis,side));side=cross(up,axis)
            for k in range(n+1):
                t=tau*k/n
                s=r[j]*(1+.075*sin(t*3+dist)+.046*cos(t*5-dist*2))
                pos.append(tuple(p[h]+s*(cos(t)*side[h]+sin(t)*up[h]*flat) for h in range(3)))
                ns.append(norm(tuple(cos(t)*side[h]+sin(t)*up[h]/flat for h in range(3))))
                uv.append((k/n*max(1,round(tau*max(r)/1.6))+dist*twist,dist/1.6))
                if j and k:
                    a=len(pos)-n-3;b=a+n+1
                    idx.extend([a,a+1,b,b,a+1,b+1])
            if j in (0,len(pts)-1):
                # Separate flat end normals. Fan winding follows the transported frame.
                caps.append((len(pos)-n-1,axis,j))
        for base,axis,j in caps:
                for k in range(n):
                    a=tau*k/n
                    pos.append(pos[base+k]);ns.append(tuple(q*(1 if j else -1) for q in axis))
                    uv.append((.5+.48*cos(a),.5+.48*sin(a)))
                h=len(pos)-n
                for k in range(1,n-1):idx.extend([h,h+k,h+k+1] if j else [h,h+k+1,h+k])

    def bulb(self,m,x,y,z,w,h,d):
        ts=[-1,-.72,0,.72,1] if self.lod else [-1,-.9,-.65,-.35,0,.35,.65,.9,1]
        self.stem(m,[(x,y+h*t,z) for t in ts],[w*sqrt(1.002-t*t) for t in ts],d/w)

    def save(self,name,materials):
        blob=bytearray()
        g=dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0,name=name)],meshes=[dict(primitives=[])],materials=[],textures=[],images=[],bufferViews=[],accessors=[])
        def view(b):
            g['bufferViews'].append(dict(buffer=0,byteOffset=len(blob),byteLength=len(b)))
            blob.extend(b);blob.extend(bytes(-len(blob)%4))
            return len(g['bufferViews'])-1
        def acc(a,kind):
            scalar=kind=='SCALAR'
            a=np.asarray(a,dtype='<u4' if scalar else '<f4')
            rec=dict(bufferView=view(a.tobytes()),componentType=5125 if scalar else 5126,count=len(a),type=kind)
            if kind=='VEC3':rec.update(min=a.min(0).tolist(),max=a.max(0).tolist())
            g['accessors'].append(rec)
            return len(g['accessors'])-1
        pts=np.asarray([p for ps,*_ in self.data.values() for p in ps])
        lo,hi=pts.min(0),pts.max(0)
        offset=(lo+hi)/2;offset[1]=lo[1]
        for m,(ps,ns,uv,idx) in self.data.items():
            label,fields=materials[m]
            tags={}
            for k,b in fields.items():
                tags[k]=dict(index=len(g['textures']))
                g['textures'].append(dict(source=len(g['images'])))
                g['images'].append(dict(bufferView=view(b),mimeType='image/png'))
            mat=dict(name=label,pbrMetallicRoughness=dict(baseColorTexture=tags['color'],metallicRoughnessTexture=tags['orm']),normalTexture=tags['normal'],occlusionTexture=tags['orm'])
            if 'emission' in tags:mat.update(emissiveTexture=tags['emission'],emissiveFactor=[1,.69,.43])
            prim=dict(attributes=dict(POSITION=acc(ps-offset,'VEC3'),NORMAL=acc(ns,'VEC3'),TEXCOORD_0=acc(uv,'VEC2')),indices=acc(idx,'SCALAR'),material=len(g['materials']))
            g['materials'].append(mat);g['meshes'][0]['primitives'].append(prim)
        g['buffers']=[dict(byteLength=len(blob))]
        header=json.dumps(g,separators=(',',':')).encode()
        header+=b' '*(-len(header)%4)
        unique(root/(name+'.glb'),struct.pack('<4sIIII',b'glTF',2,28+len(header)+len(blob),len(header),0x4e4f534a)+header+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
        return (hi-lo).tolist()
