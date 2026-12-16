"""Build three independent Sanctuary revisions. Validate before publishing. No cooker."""
from sanctuary_kit import *
from collections import deque
import time
base='deep-ashen-root-sanctuary'
ids=[base]+[base+'-'+k for k in ('vestibule','lower','throne')]
prefix='ember-living-bastion-v02-'
palette='living-bastion-v02'
def load(p):return json.loads(Path('content/'+p+'.json').read_bytes())
def neighbours(p):
    x,y=p;t=y%2
    return [(x-1,y),(x+1,y)]+[(x+i,y+j) for i in (t-1,t) for j in (-1,1)]
def delta(p,q):
    return (p[0]-q[0]+.5*(p[1]%2-q[1]%2))*sqrt(3),1.5*(p[1]-q[1])
def distance(p,q):return hypot(*delta(p,q))
def flood(cells,entry):
    seen={entry};queue=deque([entry])
    while queue:
        for v in neighbours(queue.popleft()):
            if v in cells and v not in seen:seen.add(v);queue.append(v)
    return seen
def layout(i):
    mid=ids[i]
    c,h,entry,exit=[None,(16,54,50,3),(24,67,52,3),(15,38,34,None)][i]
    w=c*2+1
    mission=next(m for m in load('data/campaign')['missions'] if m['id']==mid)
    d={k:mission[k] for k in ('id','title','index','objective','place','win')}
    d.update(cols=w,rows=h,locationId='',hub=False,explore=True,autoTactics=False,fog=True,
        briefing=['','A muralha cresceu em torno do bosque. Sob a casca, uma trilha de seiva ainda pulsa.',
        'Duas galerias descem sob a colina. Os restos da guarda marcam uma delas. A outra brilha na escuridão.',
        'Uma coroa de ferro emerge das raízes. O trono ainda guarda o lugar do rei.'][i],
        environment='outdoor' if i==1 else 'indoor',underground=i!=1,timeOfDay='dusk' if i==1 else 'darkNight',
        sunIntensity=.19 if i==1 else 0,ambientIntensity=[0,.36,.21,.24][i],mistIntensity=[0,.24,.06,.12][i],
        emberTiles=palette,groundImage='living-bastion-v02.png',enemySpawns=[],neutralSpawns=[],playerSpawns=[],decorations=[],
        tileVariants=[None]*(w*h),tileRots=[0]*(w*h),waterLevels=[None]*(w*h))
    cells=[(x,y) for y in range(h) for x in range(w)]
    floor=set()
    def room(x,y,a,b):
        floor.update(p for p in cells if ((p[0]+p[1]%2*.5-x)/a)**2+((p[1]-y)/b)**2<=1)
    def path(radius,*points):
        for a,b in zip(points,points[1:]):
            vx,vy=delta(b,a)
            for p in cells:
                x,y=delta(p,a)
                t=max(0,min(1,(x*vx+y*vy)/(vx*vx+vy*vy)))
                if hypot(x-vx*t,y-vy*t)<=radius:floor.add(p)
    if i==1:
        room(c,44,12.6,8)
        room(c,30,6.7,5.4)
        room(c,19,4.1,4.5)
        path(2.8,(c,42),(c,29));path(1.29,(c,28),(c,18))
        path(1.1,(c,18),(c,3))
        floor={p for p in floor if p[1]!=14 or p[0]==c}
    elif i==2:
        room(c,46,6,7)
        path(3.2,(24,47),(21,40),(13,38),(9,32),(12,26),(20,22),(24,18))
        path(3.1,(24,46),(32,41),(39,37),(40,27),(33,23),(24,18))
        path(2.6,(24,21),(24,3))
        room(9,33,6.4,6.8);room(39,36,6.7,6.4);room(35,23,7.8,6.1)
        room(16,23,6,5);room(c,17,5,4);room(c,6,4,4)
    else:
        floor={p for p in cells if distance(p,(c,17))<=21.1}
        path(2.8,(c,26),(c,34))
    tile={p:('column' if p not in floor else
          ('woods' if abs(p[0]-c)>7 else 'plains') if i==1 and p[1]>=36 else
          'nave' if abs(p[0]-c)<=2 or i==1 and p[1]<24 else 'ruins') for p in cells}
    anchors=set()
    def add(k,x,y,rot=0,solid=False,**kw):
        p=x,y
        assert p in tile and p not in anchors,(i,k,p)
        anchors.add(p)
        if solid:tile[p]='barricade' if k in ('rock','fallen') else 'column'
        d['decorations'].append(dict(id=prefix+k,x=x,y=y,rot=round(rot,5),**kw))
    for y,to,back in [(entry,i-1,True)]+([(exit,i+1,False)] if exit else []):
        assert (c,y) in floor
        d['decorations'].append(dict(id='floor-connector',x=c,y=y,targetMapId=ids[to],returnConnector=back,connectorDirection='up' if back else 'down'))
        anchors.add((c,y))
        # The sealing door is behind the landing, never on a return connector.
        tile[c,y+(1 if back else -1)]='door'
    for x,y,name,cl in [(c-1,entry-2,'Kael','kaelFinal'),(c+1,entry-2,'Neera','neera'),(c,entry-2,'Voss','voss'),(c,entry-3,'Salazar','salazar')]:
        d['playerSpawns'].append(dict(name=name,classId=cl,x=x,y=y,level=12));anchors.add((x,y))
    if i==1:
        for x in (4,28):add('tower',x,38,solid=True)
        for x,y,r in [(7,37,-.23),(10,36,-.14),(22,36,.14),(25,37,.23)]:
            add('wall30',x,y,r,True)
        add('gate',16,35);add('banner',18,35,0,True)
        for x in (13,19):add('relic1',x,35,solid=True)
        for j,(x,y) in enumerate([(9,45),(22,48),(20,41),(7,43),(24,43),(13,40)]):
            add('stump'+str(1+j%3),x,y,j%4,True)
        for x,y in [(10,48),(23,45),(11,32),(21,29)]:add('fallen',x,y,.4,True)
        for x,y in [(14,43),(18,46),(12,38),(19,32),(14,29),(17,26),(12,44),(19,39)]:add('creep',x,y,.33*y%4)
        add('hollow',16,19)
        for x,y in [(14,17),(18,17),(14,21),(18,21)]:add('column' if x==14 else 'column-twist',x,y,0,True)
        for x,y in [(13,19),(19,19),(17,16)]:add('knot',x,y,1 if x<16 else -1,True)
        for y in (20,18,16):add('trace',16,y,1)
        tile[16,14]='door'
        add('veil',16,14,topple=dict(effect='bridge',cells=[[16,14]],text='As raízes se afastam. A escada desce sob a colina.'))
        add('stairs8',16,8)
        for x in (14,18):
            for y in (3,7,11):add('wall0',x,y,1 if x==14 else -1)
        for x in (12,20):add('wall60',x,25,.32 if x<16 else -.32)
    if i==2:
        add('stairs8',24,59)
        for x in (22,26):
            for y in (54,56,58,60,62,64):add('gallery',x,y,-1 if x==22 else 1)
        for j,(x,y) in enumerate([(5,34),(5,31),(8,28),(11,29),(13,34),(8,38)]):add('relic'+str(1+j%5),x,y,(j-2)*.43,True)
        add('pool',40,35);add('banner',15,20,0,True)
        d['decorations'].append(dict(id='ember-polyhaven-treasure-chest',x=16,y=21,chestTier='better'))
        anchors.add((16,21))
        for j,(x,y) in enumerate([(33,21),(37,25),(39,22),(33,26),(36,19),(31,23),(11,35),(42,38),(20,44),(26,16)]):
            add('fallen' if j in (1,4,5) else 'rock',x,y,.68*j%4,True)
        for x,y in [(10,31),(29,42),(24,44),(17,24),(36,23),(23,6)]:add('knot',x,y,0,True)
        for x,y,r in [(24,46,0),(15,38,1),(9,33,0),(16,23,1),(39,35,0),(36,24,1),(24,17,0),(24,7,0)]:
            add('vault-low',x,y,r)
            for j in (-2,2):
                p=(x+j,y) if not r else (x,y+j)
                if p not in anchors:tile[p]='column'
        add('stairs4',24,11);add('arch',24,4)
        for x,y in [(21,41),(12,31),(17,21),(37,37),(34,22),(26,45),(39,28),(30,39)]:add('creep',x,y,.6)
    if i==3:
        add('arch',15,30);add('throne',15,9,0,True)
        for x in (13,17):add('wall0',x,33,1)
        for x in range(13,18):
            for y in range(7,12):
                if abs(x-15)+abs(y-9)<=3:tile[x,y]='column'
        for j in range(16):
            if j in (4,12):continue
            a=tau*j/16
            y=round(17+11*sin(a));x=round(15+9.5*cos(a)-.5*(y%2))
            add('column-royal',x,y,j/4,True)
        for j,(x,y) in enumerate([(4,16),(6,23),(23,25),(25,14),(10,6)]):add('relic'+str(j+1),x,y,1 if x<15 else -1,True)
        add('banner',21,7,0,True)
        for side in (-1,1):
            for j,y in enumerate((26,20,14)):
                add(['knot-dim','knot','knot-hot'][j],15+side*3,y,side,True)
                add('creep',15+side*3,y-3,1)
        add('vault-high',15,22)
        for x in (13,17):tile[x,22]='column'
    # Fit contiguous wall sections tangent to the playable outline in world space.
    edge=[p for p in cells if p not in floor and any(v in floor for v in neighbours(p))]
    used=[(a['x'],a['y']) for a in d['decorations'] if a['id'].startswith(prefix+'wall') or a['id']==prefix+'tower']
    for p in edge:
        x,y=p
        if p in anchors or tile[p]=='door':continue
        if i==1 and (y<=25 or (35<=y<=38 and abs(x-c)<=12)):continue
        if i==3 and y>=30 and abs(x-c)<=3:continue
        if any(distance(p,q)<(2.86 if i==2 else 4.85) for q in used):continue
        near=[delta(q,p) for q in floor if distance(q,p)<5.1]
        dx,dz=map(sum,zip(*near))
        rot=atan2(-dx,dz)*2/pi
        k='gallery' if i==2 else 'royal' if i==3 else ('wall60' if y<35 else 'wall0')
        add(k,x,y,rot);used.append(p)
    if i==2:
        for p in edge:
            if p not in anchors and tile[p]!='door' and all(distance(p,a)>2.55 for a in used):
                add('rock',*p);used.append(p)
    if i==1:
        # A narrow throat through the north wall. Solid shoulders leave the stair unobstructed.
        for x in (15,17):add('column-twist',x,14,0,True)
        for x in (11,21):add('knot-dim',x,31,0,True)
    if i==2:
        for x,y,r in [(29,43,-.31),(37,40,.54),(39,30,0),(29,21,.4),(18,37,.23),(12,27,1)]:
            if (x,y) not in anchors and (x,y) in floor:add('creep',x,y,r)
    def elevation(p):
        x,y=p
        level=4
        if i==2:level+=min(6,max(0,y-8))
        if i==1:level=max(0,min(12,y-2,max(4,36-y)))
        if i==2 and y>=53:
            level=10 if abs(x-c)<=1 else 12
            if abs(x-c)<=1 and y>53:return 6
        return max(-1,level-4) if tile[p]=='column' else level
    d.update(tiles=[tile[p] for p in cells],terrainElevations=[elevation(p) for p in cells])
    return d

def validate(d):
    terrain=load('data/board')['terrain']
    w=d['cols']
    walk={(j%w,j//w) for j,t in enumerate(d['tiles']) if terrain[t]['passable']}
    entry, *exits=[(a['x'],a['y']) for a in d['decorations'] if a['id']=='floor-connector']
    assert entry in walk
    walk.difference_update((a['x'],a['y']) for a in d['decorations'] if a['id']=='ember-polyhaven-treasure-chest')
    closed=flood(walk,entry)
    if d['id']==ids[1]:
        assert exits[0] not in closed and (16,15) in closed
        walk.add((16,14))
    reach=flood(walk,entry)
    assert reach==walk,(d['id'],walk-reach)
    assert all(p in reach for p in exits)
    assert all((a['x'],a['y']) in closed for a in d['playerSpawns'])
    assert all(0<x<w-1 and 0<y<d['rows']-1 for x,y in walk)
    height=lambda p:d['terrainElevations'][p[0]+p[1]*w]
    assert all(abs(height(p)-height(q))<=1 for p in walk for q in neighbours(p) if q in walk)
    if d['id']==ids[2]:
        for pred in [lambda x,y:x<24,lambda x,y:x>24]:
            assert exits[0] in flood({(x,y) for x,y in walk if y!=32 or pred(x,y)},entry)
    print(d['id'],len(closed),len(reach),len(d['decorations']))

if __name__=='__main__':
    for i in range(1,4):
        d=layout(i)
        validate(d)
