"""Synthetic regression: moving opaque subject, soft fur-like lines, corrupted baseline."""
import json, subprocess, sys, tempfile
from pathlib import Path
import cv2
import numpy as np
from ember_matte import linear, srgb

with tempfile.TemporaryDirectory() as t:
    root=Path(t); source=root/'input'; source.mkdir(); masks=root/'masks'; masks.mkdir()
    truths=[]; bg=np.array([96,96,96],np.uint8); fg=np.array([185,130,54],np.uint8)
    for i in range(7):
        a=np.zeros((128,160),np.float32); x=55+i*2
        cv2.ellipse(a,(x,65),(24,34),0,0,360,1,-1)
        for j in range(12):
            y=38+j*4; cv2.line(a,(x+15,y),(x+32+(j%3),y-3),.38,1)
        rgb=srgb(a[...,None]*linear(fg)+(1-a[...,None])*linear(bg))
        cv2.imwrite(str(source/f'{i:03}.png'),cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
        corrupt=a.copy()
        if i==3: corrupt[58:72,x-5:x+8]=0
        cv2.imwrite(str(masks/f'{i:03}.png'),np.rint(corrupt*255).astype(np.uint8)); truths.append(a)
    script=Path(__file__).with_name('ember_matte.py')
    for mode in ('auto','baseline','review'):
        out=root/mode; cmd=[sys.executable,str(script),str(source),str(out),'--background','606060','--backend','cpu']
        if mode!='auto': cmd+=['--baseline',str(masks)]
        if mode=='review': cmd+=['--review-only']
        subprocess.run(cmd,check=True)
        actual=cv2.imread(str(out/'sprites'/'000003.png'),cv2.IMREAD_UNCHANGED)
        r=json.loads((out/'report.json').read_text())['frames'][3]
        assert actual.shape==(128,160,4)
        assert actual[0,0,3]==0
        assert actual[65,20,3]==0
        if mode=='auto':
            err=np.abs(actual[...,3]/255-truths[3]).mean(); assert err<.08,err
            print('Synthetic mean absolute alpha error:',round(err,5))
        elif mode=='baseline':
            assert r['changed_pixels']>0,r
            assert actual[64,61,3]>200,actual[64,61,3]
            print('Repaired synthetic frame:',r)
        else:
            assert r['changed_pixels']==0 and r['repair_candidates']>0,r
            assert actual[64,61,3]==0
    print('PASS: synthetic CPU extraction, repair and review-only')
