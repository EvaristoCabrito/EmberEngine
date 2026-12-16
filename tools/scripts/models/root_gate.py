"""Living gate. All four meshes share the same metre-space origin and hinge line.
Photographic scan: https://polyhaven.com/a/jolcham_oak_bark_01 (CC0).
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import numpy as np
from PIL import Image
from pathlib import Path
from math import sin,cos,pi,tau
from random import Random
import json,struct
from collections import defaultdict

out=Path('content/models/deepashen/heartwood')
scan=Path('content/textures/polyhaven/jolcham_oak_bark_01')
name='jolcham_oak_bark_01_'
rng=Random(8489)
rand=rng.uniform
height=np.asarray(Image.open(scan/(name+'disp_4k.jpg')).convert('L'))
def unit(a):
    return a/np.maximum(1e-10,np.linalg.norm(a,axis=-1,keepdims=True))
def sample(knots,n):
    p=np.asarray(knots,dtype=float)
    knots=np.vstack([2*p[0]-p[1],p,2*p[-1]-p[-2]])
    x=np.linspace(0,len(p)-1,n)
    i=np.minimum(x.astype(int),len(p)-2)
    t=(x-i)[:,None]
    a,b,c,d=[knots[i+k] for k in range(4)]
    v=.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)
    v[:,3]=np.maximum(.002,v[:,3])
    return v

class Wood:
    def __init__(self):
        self.parts=defaultdict(list)
    def limb(self,pts,mat='oak',depth=1,twist=.13,detail=1):
        # Sculpt buttresses, spiral flutes and asymmetric grain in local parallel-transport frames.
        radius=max(p[3] for p in pts)
        length=np.linalg.norm(np.diff(np.array(pts)[:,:3],axis=0),axis=1).sum()
        n=max(3,len(pts)*2,int(length*(10 if radius>.12 else 4)*detail))
        sides=48 if radius>.5 else 28 if radius>.21 else 16 if radius>.085 else 9 if radius>.03 else 6
        line=sample(pts,n)
        P=line[:,:3];R=line[:,3,None]
        T=unit(np.gradient(P,axis=0))
        ref=np.array([0.,0.,1.])
        if abs(T[0,2])>.9:ref=np.array([0.,1.,0.])
        A=np.zeros_like(P)
        for j,t in enumerate(T):
            ref=unit(ref-t*np.dot(ref,t));A[j]=ref
        B=np.cross(T,A)
        D=np.r_[0,np.linalg.norm(np.diff(P,axis=0),axis=1).cumsum()][:,None]
        a=np.linspace(0,tau,sides+1)[None,:]
        seed=rand(0,tau)
        phase=a+twist*D+.07*np.sin(2.6*D+seed)
        field=.076*np.cos(3*phase+seed)+.061*np.cos(5*phase-.42*D)+.038*np.sin(9*phase+seed)
        field-=.096*np.exp(-17*np.sin(3*phase+.3*np.sin(D))**2)
        uv=np.empty((n,sides+1,2))
        uv[:,:,0]=a/tau*max(1,round(tau*radius/1.36))+D*twist/tau+seed
        uv[:,:,1]=D/2.72+seed*.36
        disp=height[(uv[:,:,1]%1*height.shape[0]).astype(int),(uv[:,:,0]%1*height.shape[1]).astype(int)]/255.-.5
        rad=R*(1+field)+np.minimum(.075,.24*R)*disp
        X=P[:,None,:]+rad[:,:,None]*(depth*np.cos(a)[:,:,None]*A[:,None,:]+np.sin(a)[:,:,None]*B[:,None,:])
        X[:,-1]=X[:,0]
        u=np.roll(X[:,:-1],-1,axis=1)-np.roll(X[:,:-1],1,axis=1)
        normals=unit(np.cross(np.concatenate([u,u[:,:1]],axis=1),np.gradient(X,axis=0)))
        ix=np.arange((n-1)*(sides+1)).reshape(n-1,-1)[:,:-1].ravel()
        iy=ix+sides+1
        tri=np.stack([ix,ix+1,iy,iy,ix+1,iy+1],axis=1).reshape(-1,3)
        self.parts[mat].append((X.reshape(-1,3),normals.reshape(-1,3),uv.reshape(-1,2),tri))
        for j,sign in [(0,-1),(-1,1)]:
            pos=np.vstack([P[j],X[j,:-1]])
            cap=np.vstack([[.5,.5],.5+.46*np.column_stack([np.cos(a[0,:-1]),np.sin(a[0,:-1])])])
            ids=np.arange(sides)
            faces=np.column_stack([ids*0,ids+1,(ids+1)%sides+1])[:,::sign]
            self.parts[mat].append((pos,np.tile(sign*T[j],(sides+1,1)),cap,faces))
    def solid(self,mat,front,back):
        # A relief panel with front, reverse and a continuous deep edge.
        n,m,_=front.shape
        for surf,rev in [(front,False),(back,True),(np.stack([front[0],back[0]]),True),
                         (np.stack([front[-1],back[-1]]),False),
                         (np.stack([front[:,0],back[:,0]]),False),(np.stack([front[:,-1],back[:,-1]]),True)]:
            h,w,_=surf.shape
            normal=unit(np.cross(np.gradient(surf,axis=1),np.gradient(surf,axis=0)))
            if rev:normal=-normal
            a=np.arange((h-1)*w).reshape(h-1,w)[:,:-1].ravel()
            ids=np.stack([a,a+1,a+w,a+w,a+1,a+w+1],axis=1).reshape(-1,3)
            uv=surf[:,:,:2]/[1.35,2.7]+surf[:,:,2:]*[.27,.15]
            self.parts[mat].append((surf.reshape(-1,3),normal.reshape(-1,3),uv.reshape(-1,2),ids[:,::-1] if rev else ids))

def arch():
    w=Wood()
    for sign in (-1,1):
        def sweep(pts,*a,**kw):
            w.limb([(sign*x,y,z,r) for x,y,z,r in pts],*a,**kw)
        # Deep structural heart. The crown closes over the seam without obstructing the swept doors.
        sweep([(3.56,0,0,1.04),(3.68,1.24,-.09,.92),(3.53,3.05,-.16,.8),(3.25,4.58,-.05,.78),
               (2.52,5.72,.04,.77),(1.36,6.21,.13,.67),(-.26,6.49,.04,.47)],depth=1.2)
        sweep([(5.85,.08,.14,.06),(5.01,.44,.27,.48),(4.53,1.74,.1,.84),(4.22,3.05,.21,.68),
               (4.79,4.44,.08,.58),(4.61,5.33,.14,.4),(4.19,6.52,.06,.04)],'umber')
        for j in range(7):
            f=j/6;z=-.98+f*1.96;h=rand(4.72,6.65)
            sweep([(5.75,.04,z,.27),(5.28,.93,z*.8,.51),(5.11,2.18,z,.46),(5.4,3.83,z*.88,.49),
                   (5.19,h-.45,z,.32),(5.39,h,z-.13,.04)],'umber' if j%3 else 'oak')
        # Thick flaring surface roots turn back into the shoulder. Different sides have distinct silhouette.
        for j in range(14):
            a=tau*j/14
            x=3.72+cos(a)*.68
            end=rand(1.13,2.44)
            sweep([(x,rand(1.14,2.9),sin(a)*.64,.24),(x+.21*cos(a),.91,sin(a)*1.05,.36),
                   (max(2.52,x+.65*cos(a)),.38,1.48*sin(a),.29),
                   (max(2.52,x+end*cos(a)),.12,(end+.94)*sin(a),.102),
                   (max(2.54,x+(end+.42)*cos(a)),.035,(end+1.3)*sin(a),.012)],'umber' if j%2 else 'oak')
        for face in (-1,1):
            for j in range(6):
                p=j/5;z=face*(.53+.23*sin(p*pi));u=sign*.18
                sweep([(4.96-p*1.94,.12,z+.26*face,.24),(4.4-p*1.34,1.4,z,.27),
                       (3.42+.56*cos(p*pi+u),2.85,z+.13*face*sin(j),.24),
                       (3.34+.52*cos(4*p+u),4.17,z,.26),
                       (3.32-p*.9,5.18+.46*(1-p),z,.22),(2.31-p*.85,6.16-.84*p,z*.86,.19),
                       (.54,6.86-.92*p,z*.77,.134),(-.7,6.15+.33*(1-p),z*.56,.021)],
                      'silver' if j==1 and sign==-1 else 'oak',twist=.39)
            for j in range(13):
                x=rand(.25,4.4);y=6.64-.27*x+.26*sin(x*3)+rand(-.15,.35)
                sweep([(x,y-.6,face*.34,.13),(x+.16,y,face*.41,.112),(x+.34,y+rand(.21,.88),face*.54,.014)],'umber')
        for j in range(26):
            x=rand(.16,2.67);y=6.17-.4*x;z=rand(.7,1.0)
            sweep([(x,y+.15,z,.046),(x-.08,y-.28,z+.07,.029),(x-.01,y-.49,z,.015),(x-.065,y-rand(.58,1.56),z+.09,.003)],'silver')
        for j in range(5):
            x=3.4+.21*sin(j);z=.94
            sweep([(x,.57+j*.67,z,.018),(x+.15,.84+j*.67,z+.027,.026),(x-.08,1.21+j*.67,z,.007)],'sap')
    # A snapped limb bearing a pleated, torn, double-skinned wine standard.
    w.limb([(3.66,4.1,.77,.24),(4.05,5.57,1.06,.21),(4.52,6.57,1.28,.16),(5.86,6.94,1.32,.044)])
    v,u=np.mgrid[0:1:29j,0:1:64j]
    cloth=np.stack([4.55+1.17*u+.048*np.sin(8*v+3*u),6.56+.33*u-(1-v)*(1.88+.15*np.sin(u*29)+.28*np.cos(41*u)+.08*np.sin(u*107)),1.34+.067*np.sin(29*u+1.7*v)+.11*(1-v)],axis=2)
    w.solid('cloth',cloth,cloth-[0,0,.023])
    for j in range(25):
        x,y,z=cloth[0,rng.randrange(64)]
        w.limb([(x,y+.04,z,.013),(x+.04,y-.18,z+.02,.009),(x+.041,y-rand(.22,.59),z+.064,.003)],'cloth')
    # Clear the swept space behind the jambs. Leave a recess for the organic pivot.
    for chunks in w.parts.values():
        for ps,*_ in chunks:
            x,y,z=ps.T
            inner=3.19-.64*np.clip((z+.12)/.67,0,1)
            r=np.clip((y-5.15)/.85,0,1)
            a=np.abs(x)
            start=np.where(a<inner,inner+.08*(a-inner),a)
            x[:]=np.sign(x)*(a*r+start*(1-r))
    return w

def door(side):
    w=Wood()
    # Continuous irregular-core valve. The narrow centre joint is shared by both leaves.
    v,u=np.mgrid[0:1:105j,0:1:55j]
    x=2.51*(u-1 if side<0 else u)
    y=.035+v*(5.96-.95*(x/2.51)**2)
    z=.178+.03*np.sin(23*x+1.8*np.sin(2*y))+.021*np.cos(11*x+y)
    w.solid('umber',np.stack([x,y,z],2),np.stack([x,y,-z],2))
    for f in (-1,1):
        for j in range(11):
            t=j/10;x=.13+t*2.23
            pts=[]
            for k in range(9):
                a=k/8
                xx=x+.093*sin(9*a+j*.88+side)+.139*sin(5*a)*sin(pi*t)
                pts.append((side*xx,.17+(5.66-.86*t*t)*a,f*(.21+.035*cos(j+5*a)),.127+.028*sin(7*a+j)))
            w.limb(pts,'umber' if j%3 else 'oak',twist=.38)
        for j in range(3):
            h=.58+1.55*j
            def vein(pts,m):w.limb([(side*x,y,f*z,r) for x,y,z,r in pts],m)
            vein([(2.41,h-.36,.23,.115),(1.93,h,.38,.18),(1.13,h+.16,.37,.13),
                  (.63,h+.61,.34,.1),(.12,h+.86,.29,.023)],'oak')
            vein([(1.93,h+.02,.52,.017),(1.37,h+.07,.51,.021),(1.06,h+.22,.49,.008),(.72,h+.51,.46,.002)],'sap')
        for j in range(4):
            w.limb([(side*(.64+.21*cos(a)),2.71+.49*sin(a),f*.418,.054) for a in np.linspace(.71*j,2.65+j*1.7,13)],'silver')
    # Round the meeting edges about the hinge to keep the moving surfaces apart.
    for chunks in w.parts.values():
        for ps,*_ in chunks:
            x,y,z=ps.T
            edge=2.51-np.sqrt(2.507**2-z*z)
            a=x*side
            x[:]=side*(edge+np.logaddexp(0,32*(a-edge))/32)
    return w

def save(label,objects):
    g=dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0,name=label)],meshes=[dict(primitives=[])],materials=[],textures=[],images=[],bufferViews=[],accessors=[])
    data=bytearray()
    def attr(arr,kind):
        arr=np.ascontiguousarray(arr,dtype='<u4' if kind=='SCALAR' else '<f4')
        assert np.isfinite(arr).all()
        ix=len(g['bufferViews'])
        g['bufferViews'].append(dict(buffer=0,byteOffset=len(data),byteLength=arr.nbytes))
        data.extend(arr.tobytes())
        rec=dict(bufferView=ix,componentType=5125 if kind=='SCALAR' else 5126,count=len(arr),type=kind)
        if kind=='VEC3':rec.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
        g['accessors'].append(rec)
        return ix
    for i,role in enumerate(['diff','nor_gl','arm']):
        g['images'].append(dict(uri=name+role+'_4k.jpg'))
        g['textures'].append(dict(source=i))
    g['images'].append(dict(uri='fabric-detail-v01.jpg'));g['textures'].append(dict(source=3))
    for mat,tint in [('oak',[.81,.67,.56]),('umber',[.42,.33,.29]),('silver',[1,.94,.82]),('sap',[.71,.13,.015]),('cloth',[.37,.054,.061])]:
        pieces=[p for w in objects for p in w.parts.get(mat,[])]
        if not pieces:continue
        pos,normal,uv,tri=zip(*pieces)
        starts=np.cumsum([0]+list(map(len,pos[:-1])))
        faces=np.vstack([t+i for t,i in zip(tri,starts)])
        xyz=np.vstack(pos)
        assert faces.max()<len(xyz)
        a,b,c=xyz[faces].transpose(1,0,2)
        assert np.all(np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-12)
        material=dict(name=mat,pbrMetallicRoughness=dict(baseColorFactor=tint+[1],metallicFactor=0,baseColorTexture=dict(index=3 if mat=='cloth' else 0)))
        if mat!='cloth':
            material.update(normalTexture=dict(index=1),occlusionTexture=dict(index=2))
            material['pbrMetallicRoughness']['metallicRoughnessTexture']=dict(index=2)
        if mat=='sap':material['emissiveFactor']=[.93,.114,.009]
        g['meshes'][0]['primitives'].append(dict(material=len(g['materials']),indices=attr(faces.ravel(),'SCALAR'),attributes=dict(POSITION=attr(xyz,'VEC3'),NORMAL=attr(np.vstack(normal),'VEC3'),TEXCOORD_0=attr(np.vstack(uv),'VEC2'))))
        g['materials'].append(material)
    g['buffers']=[dict(byteLength=len(data))]
    h=json.dumps(g,separators=(',',':')).encode()
    h+=b' '*(-len(h)%4)
    blob=struct.pack('<4sIIII',b'glTF',2,28+len(h)+len(data),len(h),0x4e4f534a)+h+struct.pack('<I4s',len(data),b'BIN\0')+data
    path=out/('root-gate-'+label+'.glb')
    print(path,len(blob))
    with path.open('wb') as f:f.write(blob)
if __name__=='__main__':
    out.mkdir(parents=True,exist_ok=True)
    frame,left,right=arch(),door(-1),door(1)
    for label,group in [('closed',[frame,left,right]),('frame',[frame]),('left',[left]),('right',[right])]:
        save(label,group)
    for src in [*scan.glob('*_4k.jpg'),Path('content/models/textures/fabric-detail-v01.jpg')]:
        if not (out/src.name).exists():os.link(src,out/src.name)
