from sanctuary_mesh import *
from random import Random

def shape(key,lod):
    q=Mesh(lod);s=q.stem;b=q.bulb
    rng=Random(key);r=rng.uniform
    def angles(n):return [tau*i/n for i in range(n)]
    def path(n):return [i/n for i in range(n+1)]
    def tree(x,z,h,w,m=0,lean=0):
        ts=path(7 if lod else 15)
        s(m,[(x+lean*t+w*.18*sin(8*t),h*t,z+w*.21*sin(10*t)) for t in ts],
          [w*(1.17-.44*t+.06*cos(t*15)) for t in ts],twist=.12)
        for a in angles(5):
            s(3,[(x+cos(a)*w*t,w*y,z+sin(a)*w*t) for t,y in [(0,2),(.95,.85),(1.42,.33),(2.1,0)]],[.48*w,.44*w,.24*w,.05*w])
    def arch(w,h):
        for sign in (-1,1):
            for j in range(4):
                ts=path(8 if lod else 17)
                s(2 if j==1 else 0,[(sign*(w*.5*(1-t**3)+.21*sin(j*pi/2+t*8)),h*t,.23*cos(j*pi/2+t*8)) for t in ts],[w*(.079-.042*t) for t in ts],twist=.12)
            for j in range(10):
                t=.76+.024*j
                x=sign*w*.5*(1-t**3)
                s(3,[(x,h*t,0),(x-.12,h*t-.38,.05),(x+.06,h*t-r(.52,1.65),.12)],[.065,.043,.006])
    if key=='gallery':
        for j in (-1,1):
            b(5,j*.52,1.48,0,.71,1.55,.65)
            b(6,j*.53,.56,.55,.51,.39,.17)
            s(3,[(j*.57,0,.85),(j*.23,1,.66),(j*.39,2.4,.55),(j*.61,3.2,.74),(j*.9,3.6,2.3)],[.24,.18,.22,.35,.06])
            for k in range(3):
                x=j*(.2+.35*k)
                s(3,[(x,2.62,.34),(x,3.32,1.7),(x-.13,3.54,3.3)],[.2,.12,.021])
                s(3,[(x,3.26,1.63),(x-.08,r(2.18,2.94),1.72)],[.047,.006])
    elif key=='royal':
        for j in range(4):
            x=j-1.5
            tree(x,.05*x*x,19.9,.57,0)
            for a in angles(3):
                s(0,[(x+.55*cos(12*t+a),t*20,.54*sin(12*t+a)) for t in path(16 if lod else 35)],.174,twist=.11)
            s(0,[(x,17,0),(x,19,2),(x*.8,20,5),(x*.6,20,9)],[.52,.4,.22,.044])
    elif key.startswith('wall'):
        a=int(key[4:])*pi/180
        for j in range(4):
            x=j-1.5;z=a*x*x/8;h=r(5.56,6.3)
            tree(x,z,h,.56,2 if a and j==2 else 0)
            for i in range(2):
                s(0,[(x,h-.84,z),(x+.3,h-.28,z-.15),(x+r(-.6,.6),h+r(.2,.92),z+.09)],[.29,.17,.06])
            ts=path(10 if lod else 22)
            s(0,[(x+.5*sin(7*t),t*h,z+.54*cos(7*t)) for t in ts],[.24-.1*t for t in ts],twist=.16)
            b(6,x,.73,z+.51,.33,.44,.12)
    elif key=='tower':
        tree(0,0,11,1.72)
        for a in angles(11):
            ts=path(12 if lod else 26)
            s(2 if a==0 else 0,[(1.6*cos(a+2*t),10.6*t,1.6*sin(a+2*t)) for t in ts],[.57-.25*t for t in ts],twist=.1)
            h=r(12,14)
            p=(1.72*cos(a),11.4,1.72*sin(a))
            s(0,[(0,9,0),p,(2*cos(a),h-.6,2*sin(a)),(3*cos(a),h,3*sin(a))],[.7,.42,.18,.024])
            s(0,[p,(2.4*cos(a),11.9,2.4*sin(a)),(3.7*cos(a+.14),12.6,3.7*sin(a+.14))],[.21,.13,.012])
    elif key in ('gate','arch'):arch(6,7) if key=='gate' else arch(3.8,4.3)
    elif key.startswith('column'):
        h=20 if key.endswith('royal') else 6
        tree(0,0,h,.39)
        for a in angles(5):
            ts=path(18 if lod else 32)
            s(0,[(.39*cos(a+t*9),t*h,.39*sin(a+t*9)) for t in ts],.139,twist=.16)
            s(0,[(0,h-2,0),(.56*cos(a),h-.61,.56*sin(a)),(2*cos(a),h,2*sin(a))],[.39,.31,.06])
            if key=='column':break
    elif key.startswith('vault'):
        h={'vault':6,'vault-low':3.6,'vault-high':20}[key]
        for side in (-1,1):
            tree(side*2.82,0,h-.5,.29,3)
            for j in range(9):
                z=(j-4)*.69
                s(3 if h<5 else 0,[(side*2.82,h-1.5,0),(side*2.35,h-.38,z*.6),(0,h+.16*sin(j),z),(side*-2.86,h-.23,z*.78)],[.32,.24,.14,.038])
                s(3,[(side*2.4,h-.32,z*.51),(side*2.34,h-.61,z*.6),(side*2.27,h-r(.74,1.52),z*.69)],[.067,.044,.008])
    elif key.startswith('stairs'):
        n=int(key[6:])*4
        for j in range(n):
            t=j/n
            x=.75*sin(pi*t);z=(t-.5)*n*.38
            s(3,[(-1.54+x,j*.25,z),(-.64+x,j*.25,z+.043),(.82+x,j*.25,z-.03),(1.54+x,j*.25,z)],[.24,.26,.26,.24],.55)
        for sign in (-1,1):
            s(0,[(sign*1.43+.75*sin(pi*j/n),j*.25,(j/n-.5)*n*.38) for j in range(n)],.21,twist=.18)
    elif key=='hollow':
        for a in angles(40):
            if abs(sin(a))<.23:continue
            x,z=5.58*cos(a),5.58*sin(a)
            tree(x,z,6,.51,0)
            s(1,[(5.15*cos(a),0,5.15*sin(a)),(5.08*cos(a),3,5.08*sin(a)),(5.18*cos(a),6,5.18*sin(a))],.46)
            s(0,[(x,5,z),(.7*x,6.18,.7*z),(.32*x,6.4,.32*z),(.05*x,6.32,.05*z)],[.42,.29,.17,.032])
    elif key=='veil':
        for j in range(29):
            x=(j-14)*.103;h=r(.05,.56)
            s(3,[(x,4.8,0),(x+.16,3,.12*sin(j)),(x-.13,1.5,.13*cos(j)),(x,h+.21,0)],[.15,.11,.079,.051])
            s(1,[(x,h+.22,0),(x+.06,h,0)],[.052,.012])
    elif key.startswith('relic'):
        i=int(key[-1])
        tree(0,0,2.8,.47)
        for j in range(5):
            y=1.04+j*.112
            s(7,[(-.36,y,.27),(-.24,y+.08,.56),(.06,y,.63),(.32,y,.37)],[.042,.039,.033,.029])
        if i in (1,3,5):
            b(8 if i!=3 else 7,.05,1.85,.4,.24,.29,.25)
            for sign in (-1,1):b(0,.05+.09*sign,1.88,.625,.064,.046,.026)
        if i in (1,2,4):
            s(7,[(-.23,1.52,.4),(-.54,1.15,.68),(-.75,1.32,.88)],[.088,.07,.059])
            b(8,-.75,1.32,.88,.106,.116,.105)
            s(8,[(-.75,1.16,.88),(-.75,1.57,.88),(-.93,2.46,.88)],[.036,.077,.009],.3)
            s(8,[(-.95,1.49,.88),(-.56,1.49,.88)],.035)
        if i>=4:
            b(8,.3,1.21,.58,.42,.53,.097);b(8,.3,1.21,.68,.113,.12,.066)
        s(0,[(-.33,.48,.22),(.22,1,.7),(.41,1.6,.45),(.12,2.4,.21)],[.135,.095,.068,.032])
    elif key=='banner':
        tree(-.71,0,3.32,.16)
        s(0,[(-.71,3.19,0),(.09,3.34,0),(.91,3.28,.04)],[.13,.09,.038])
        for j in range(19):
            x=-.55+.07*j;h=r(.65,1.24)+.33*abs(x)
            s(9,[(x,3.27,.015),(x+.03,2.76,.061*sin(j)),(x,1.65,.11+.064*sin(j)),(x+.05,h,.13)],[.061,.065,.058,.018],.42)
    elif key.startswith('knot'):
        tree(0,0,2.31,.32,2)
        b(10,0,1.32,.3,.31,.46,.28)
        for j in range(5):
            x=(j-2)*.117
            s(0,[(0,.68,.18),(x,1.25,.56-.044*abs(j-2)),(0,1.93,.18)],[.11,.032,.091])
    elif key in ('creep','fallen','trace'):
        for j in range(1 if key=='fallen' else 5):
            ts=path(7 if lod else 15)
            s({'creep':3,'fallen':0,'trace':10}[key],[(2.6*t-1.3,.12*sin(pi*t)+.043*sin(t*8+j),.15*j+.16*sin(t*7+j)) for t in ts],[{'creep':.13,'fallen':.36,'trace':.018}[key]*(1-.77*t) for t in ts])
        if key=='fallen':s(0,[(0,.16,0),(.38,.57,.19),(.93,.67,.28)],[.14,.096,.042])
    elif key.startswith('stump'):
        h=.44+.24*int(key[-1])
        tree(0,0,h,.48)
        b(1,.08,h,.0,.42,.074,.39)
        for a in angles(9):
            s(0,[(.36*cos(a),h-.29,.36*sin(a)),(.41*cos(a),h+r(.03,.43),.41*sin(a))],[.097,.016])
    elif key=='rock':
        for j in (-1,1):
            b(5,.55*j,.58,0,.59,r(.65,1.26),.92)
            b(6,.61*j,.38,.78,.34,.31,.17)
        s(3,[(0,0,.96),(.09,.91,.66),(-.072,1.63,0),(.06,.98,-.76),(0,.05,-.96)],[.24,.18,.16,.14,.09])
    elif key=='pool':
        b(10,0,.08,.16,1.45,.085,1.24)
        s(2,[(-1,.1,-.55),(-1.12,1.79,-.52),(-.8,2.47,0),(.23,2.12,.2)],[.51,.47,.38,.22])
        for j in range(6):b(10,.23,1.85-j*.31,.2,.042,.083,.042)
    elif key=='throne':
        for j in range(3):
            for k in range(12-2*j):
                z=(k-(11-2*j)/2)*.39
                s(3,[(-2.45+.27*j,j*.26,z),(0,j*.26,z+.032),(2.45-.27*j,j*.26,z)],.245,.56)
        for j in range(11):
            x=(j-5)*.16
            s(2 if j%3==0 else 0,[(x,.62,.74),(x,1.46,.7),(x,1.48,-.46),(x*1.5,3.65,-.67),(x*2.4,4.8-abs(x),-.94)],[.14,.15,.15,.16,.033])
        for side in (-1,1):
            s(0,[(side*.9,.64,.7),(side*.9,2,.66),(side*.9,2,-.7)],.21)
        for a in angles(10):
            ts=path(22 if lod else 44)
            s(2 if a<3 else 0,[((1.22+3*t*t)*cos(7*t+a),.65+19.35*t,-1.33+(1+2*t*t)*sin(7*t+a)-.82*(1-t)) for t in ts],[.28+.16*t for t in ts],twist=.12)
    elif key=='crown':
        for j in range(12):
            a=tau*j/12;c=tau*(j+1)/12
            s(8,[(.46*cos(a),0,.46*sin(a)),(.46*cos(c),0,.46*sin(c))],.082)
            s(8,[(.46*cos(a),0,.46*sin(a)),(.52*cos(a),.36 if j%2 else .58,.52*sin(a))],[.104,.009])
        s(0,[(-.5,0,-.21),(-.37,.16,.35),(.19,.09,.5),(.49,.22,.18)],[.145,.11,.069,.032])
    else:raise KeyError(key)
    if key=='throne':
        crown=shape('crown',lod)
        for m,(ps,ns,uv,idx) in crown.data.items():
            p,n,u,i=q.data.setdefault(m,([],[],[],[]))
            i.extend(len(p)+a for a in idx)
            p.extend((x,y+3.51,z-.39) for x,y,z in ps)
            n.extend(ns);u.extend(uv)
    return q
