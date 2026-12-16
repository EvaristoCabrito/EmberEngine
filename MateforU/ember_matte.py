"""MateforU v0.1: deterministic, local alpha extraction for controlled backgrounds."""
import argparse, json, re, tempfile
from pathlib import Path
import cv2
import numpy as np


def linear(x):
    x=np.asarray(x,dtype=np.float32)/255.0
    return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4).astype(np.float32)


def srgb(x):
    x=np.clip(x,0,1)
    return np.rint(255*np.where(x<=.0031308,12.92*x,1.055*x**(1/2.4)-.055)).astype(np.uint8)


def background(rgb, fixed):
    if fixed is not None: return np.array(fixed,np.uint8)
    h,w=rgb.shape[:2]; k=max(1,min(h,w)//40)
    samples=np.concatenate([rgb[:k].reshape(-1,3),rgb[-k:].reshape(-1,3),rgb[:,:k].reshape(-1,3),rgb[:,-k:].reshape(-1,3)])
    return np.median(samples,axis=0).astype(np.uint8)


def nearest_colors(im, seed):
    if not seed.any(): return im.copy()
    _, labels=cv2.distanceTransformWithLabels((~seed).astype(np.uint8),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
    lut=np.zeros((int(labels.max())+1,3),np.float32)
    lut[labels[seed]]=im[seed]
    return lut[labels]


class Math:
    def __init__(self, mode):
        self.xp=np; self.name='cpu'
        if mode!='cpu':
            try:
                import cupy as cp
                cp.zeros(1).sum().item(); self.xp=cp; self.name='cuda-cupy'
            except Exception as e:
                if mode=='cuda': raise RuntimeError('CUDA/CuPy unavailable') from e
    def host(self,x): return x if self.xp is np else self.xp.asnumpy(x)
    def distance(self,im,bg):
        x=self.xp; return self.host(x.sqrt(x.sum((x.asarray(im)-x.asarray(bg))**2,axis=2)))
    def project(self,im,bg,fg):
        x=self.xp; u=x.asarray(im)-x.asarray(bg); v=x.asarray(fg)-x.asarray(bg)
        den=x.sum(v*v,axis=2); a=x.clip(x.sum(u*v,axis=2)/x.maximum(den,1e-8),0,1)
        residual=x.sqrt(x.sum((u-a[...,None]*v)**2,axis=2))
        return tuple(self.host(z) for z in (a,residual,den))


def spatial(rgb,bg8,math,args,baseline=None):
    im=linear(rgb); bg=linear(bg8); d=math.distance(im,bg)
    # Color differences are linear RGB Euclidean distances, not alpha values.
    seed=(d>=args.solid) if baseline is None else (baseline>=.98)
    if baseline is None:
        core=cv2.erode(seed.astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)
        if core.any(): seed=core
    fg=nearest_colors(im,seed)
    a,res,den=math.project(im,bg,fg)
    # Keep subtle evidence rather than applying a global erosion/feather.
    a[d<=args.noise]=0; a[seed]=1
    if not seed.any(): a[:]=0
    candidate=a.copy()
    if baseline is not None: a=baseline.copy()
    return a.astype(np.float32),candidate.astype(np.float32),res.astype(np.float32),d.astype(np.float32),fg,seed


def gray(rgb): return cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)


def flow(a,b):
    return cv2.calcOpticalFlowFarneback(a,b,None,.5,4,21,4,7,1.5,0)


def warp_neighbor(cur,nxt,alpha,fg):
    h,w=cur.shape; yy,xx=np.mgrid[:h,:w].astype(np.float32)
    f=flow(cur,nxt); r=flow(nxt,cur); mx=xx+f[...,0]; my=yy+f[...,1]
    def remap(x): return cv2.remap(x,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT,borderValue=0)
    back=remap(r); err=np.linalg.norm(f+back,axis=2)
    phot=np.abs(cur.astype(np.float32)-remap(nxt).astype(np.float32))
    valid=(mx>=0)&(mx<w-1)&(my>=0)&(my<h-1)&(err<=1.5)&(phot<=18)
    weight=np.exp(-err**2/2)*np.exp(-phot**2/200)*valid
    return remap(alpha),weight.astype(np.float32),remap(fg)


def temporal(a,candidate,res,d,neighbors,args,rgb,bg8,math):
    pos=np.zeros_like(a); neg=np.zeros_like(a); total=np.zeros_like(a); accum=np.zeros_like(a); count=np.zeros_like(a)
    fg_sum=np.zeros((*a.shape,3),np.float32); fg_weight=np.zeros_like(a)
    for warped,weight,offset,fg in neighbors:
        weight=weight/(1+abs(offset))
        delta=warped-a
        pos+=weight*(delta>args.delta); neg+=weight*(delta<-args.delta)
        total+=weight; accum+=weight*warped; count+=(weight>.05)
        fw=weight*(warped>.10); fg_sum+=fg*fw[...,None]; fg_weight+=fw
    consensus=accum/np.maximum(total,1e-8)
    discrepancy=(np.maximum(pos,neg)>=.65*total)&(total>.15)&(count>=2)&(np.abs(consensus-a)>args.delta)
    # Current RGB must support a repair; temporal evidence alone never paints pixels.
    alternate,alt_res,_=math.project(linear(rgb),linear(bg8),fg_sum/np.maximum(fg_weight[...,None],1e-8))
    use_alt=(fg_weight>.12)&(alt_res<=args.residual)&(np.abs(alternate-consensus)<np.abs(candidate-consensus))
    candidate=np.where(use_alt,alternate,candidate); res=np.where(use_alt,alt_res,res)
    corroborated=(np.abs(candidate-consensus)<=.18)&(res<=args.residual)
    # Strong foreground/background constraints prevent painting ghost silhouettes.
    safe_up=(consensus>a)&(d>args.noise*1.5)&(candidate>a)
    safe_down=(consensus<a)&(candidate<a)&(d<args.solid)
    repair=discrepancy&corroborated&(safe_up|safe_down)
    out=a.copy()
    if not args.review_only: out[repair]=candidate[repair]
    return out,discrepancy,repair


def recover(rgb,bg8,a,fg):
    im=linear(rgb); bg=linear(bg8); aa=a[...,None]
    # Solve I = a F + (1-a) B; stabilize very low alpha with local color prior.
    raw=(im-(1-aa)*bg)/np.maximum(aa,1e-5)
    mix=np.clip(aa/.08,0,1)
    color=srgb(raw*mix+fg*(1-mix)); color[a>=.999]=rgb[a>=.999]; color[a<=0]=0
    return np.dstack([color,np.rint(a*255).astype(np.uint8)])


def key(p): return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)',p.name)]


def frames(path):
    if path.is_dir():
        fs=sorted([p for p in path.iterdir() if p.suffix.lower() in ('.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff')],key=key)
        for p in fs:
            b=cv2.imread(str(p),cv2.IMREAD_COLOR)
            if b is None: raise RuntimeError(f'Cannot read {p}')
            yield cv2.cvtColor(b,cv2.COLOR_BGR2RGB)
    else:
        cap=cv2.VideoCapture(str(path))
        if not cap.isOpened(): raise RuntimeError(f'Cannot open {path}')
        try:
            while True:
                ok,b=cap.read()
                if not ok: break
                yield cv2.cvtColor(b,cv2.COLOR_BGR2RGB)
        finally: cap.release()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path); p.add_argument('output',type=Path)
    p.add_argument('--background',help='Fixed RGB hex, e.g. 606060; otherwise border median')
    p.add_argument('--backend',choices=['auto','cpu','cuda'],default='auto')
    p.add_argument('--baseline',type=Path,help='Existing alpha PNGs, sorted in same order as frames (grayscale or RGBA)')
    p.add_argument('--window',type=int,default=2,help='Temporal neighbors on each side (0-15)')
    p.add_argument('--noise',type=float,default=.025); p.add_argument('--solid',type=float,default=.20)
    p.add_argument('--delta',type=float,default=.22); p.add_argument('--residual',type=float,default=.045)
    p.add_argument('--review-only',action='store_true',help='Flag anomalies without automatic alpha changes')
    args=p.parse_args()
    if not 0<=args.window<=15 or not 0<args.noise<args.solid or not 0<args.delta<1 or args.residual<=0: p.error('Invalid thresholds/window')
    fixed=None
    if args.background:
        s=args.background.lstrip('#')
        if not re.fullmatch('[0-9a-fA-F]{6}',s): p.error('Background must be RRGGBB')
        fixed=[int(s[i:i+2],16) for i in (0,2,4)]
    if not args.input.exists(): p.error('Input does not exist')
    if args.output.exists() and any(args.output.iterdir()): p.error('Output must be a new or empty directory')
    math=Math(args.backend); args.output.mkdir(parents=True,exist_ok=True)
    masks=sorted(args.baseline.glob('*.png'),key=key) if args.baseline else None
    if masks is not None and not masks: p.error('Baseline has no PNGs')
    out=args.output; (out/'sprites').mkdir(); (out/'review').mkdir()
    report=[]; shape=None
    with tempfile.TemporaryDirectory(prefix='ember_matte_') as tmp:
        tmp=Path(tmp); n=0
        for i,rgb in enumerate(frames(args.input)):
            if shape is None: shape=rgb.shape
            if rgb.shape!=shape: raise RuntimeError('All frames must have same resolution')
            baseline=None
            if masks is not None:
                if i>=len(masks): raise RuntimeError('Not enough baseline masks')
                m=cv2.imread(str(masks[i]),cv2.IMREAD_UNCHANGED)
                if m is None or m.shape[:2]!=shape[:2]: raise RuntimeError('Baseline mask size mismatch')
                if m.ndim==3:
                    if m.shape[2]!=4: raise RuntimeError('Baseline must be grayscale or RGBA')
                    m=m[...,3]
                baseline=m.astype(np.float32)/np.iinfo(m.dtype).max
            bg=background(rgb,fixed); a,c,res,d,fg,seed=spatial(rgb,bg,math,args,baseline)
            np.savez(tmp/f'{i}.npz',rgb=rgb,bg=bg,a=a,c=c,res=res,d=d,fg=fg,seed=seed)
            n+=1
            if n%10==0: print(f'Spatial: {n}',flush=True)
        if n==0: raise RuntimeError('No frames found')
        if masks is not None and len(masks)!=n: raise RuntimeError('Baseline count mismatch')
        for i in range(n):
            with np.load(tmp/f'{i}.npz') as v:
                rgb,bg,a,c,res,d,fg,seed=[v[k] for k in ('rgb','bg','a','c','res','d','fg','seed')]
            def neighbors():
                for j in range(max(0,i-args.window),min(n,i+args.window+1)):
                    if i==j: continue
                    with np.load(tmp/f'{j}.npz') as v:
                        w,q,f=warp_neighbor(gray(rgb),gray(v['rgb']),v['a'],v['fg'])
                    yield w,q,j-i,f
            final,suspect,repair=temporal(a,c,res,d,neighbors(),args,rgb,bg,math)
            # A large disagreement with current RGB or no solid seeds requires review.
            ambiguous=(d>args.noise*2)&(a<.95)&(res>args.residual)
            flagged=suspect|ambiguous
            rgba=recover(rgb,bg,final,fg)
            name=f'{i:06d}.png'
            if not cv2.imwrite(str(out/'sprites'/name),cv2.cvtColor(rgba,cv2.COLOR_RGBA2BGRA)): raise RuntimeError('PNG write failed')
            if flagged.any() or not seed.any():
                overlay=rgb.copy(); overlay[flagged]=[255,35,35]; overlay[repair]=[255,200,0]
                cv2.imwrite(str(out/'review'/name),cv2.cvtColor(overlay,cv2.COLOR_RGB2BGR))
            report.append(dict(frame=i,background_rgb=bg.tolist(),alpha_area=float(final.sum()),suspect_pixels=int(flagged.sum()),repair_candidates=int(repair.sum()),changed_pixels=int(np.count_nonzero(final!=a)),no_foreground_seed=not bool(seed.any())))
            if (i+1)%10==0: print(f'Temporal/export: {i+1}/{n}',flush=True)
    (out/'report.json').write_text(json.dumps(dict(backend=math.name,flow_backend='cpu',frames=report,config={k:str(v) if isinstance(v,Path) else v for k,v in vars(args).items()}),indent=2),encoding='utf-8')
    print(f'Exported {n} frames; backend={math.name}, flow=cpu')

if __name__=='__main__': main()
