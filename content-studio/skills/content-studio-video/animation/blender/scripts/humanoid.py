"""Neutral, editable humanoid anatomy for isolated Blender model studies.

Z-up, facing -Y. The chin is at zero and a cranium is about three units
tall. Joint anchors describe anatomy only. No rig or motion is implied.
"""
from math import cos, exp, pi, sin, sqrt
from mathutils import Vector
from portrait_mesh import sample, rings


def levels(rows, rate=8):
    """Retain each control ring exactly once, including closely spaced joints."""
    return [a[0]+(b[0]-a[0])*i/count for a,b in zip(rows,rows[1:])
            for count in [max(1, round((b[0]-a[0])*rate))]
            for i in range(count)]+[rows[-1][0]]


def loft(name, rows, paint, *, segments=32, detail=8, sculpt=None):
    """Rows contain z, center X/Y, transverse and sagittal radii and twist."""
    if len(rows)<2 or any(b[0]<=a[0] for a,b in zip(rows,rows[1:])):
        raise ValueError("Require ascending section heights")
    def point(z,angle):
        x,y,w,d,rotation=sample(rows,z)
        if min(w,d)<=0:
            raise ValueError("Collapsed or reversed cross section")
        u,v=w*sin(angle),-d*cos(angle)
        p=(x+u*cos(rotation)-v*sin(rotation),y+v*cos(rotation)+u*sin(rotation),z)
        return sculpt(p,angle) if sculpt else p
    return rings(name,levels(rows,detail),segments,point,paint)


class Humanoid:
    def __init__(self, skin):
        self.skin=skin
        self.anchors={}
        self.parts={}

    def add(self, obj, chain):
        # Associate each mesh with its own ordered anatomical landmarks.
        obj["anatomy"]=list(chain)
        self.parts[obj.name]=obj
        for name,point in chain.items():
            if name in self.anchors and tuple(point)!=self.anchors[name]:
                raise ValueError("Conflicting joint position "+name)
            self.anchors[name]=tuple(point)
        return obj

    def torso(self):
        sections=[
            (-9.23,.62,-.53,.88),(-8.88,1.48,-.93,1.23),(-8.27,1.83,-1.07,1.37),
            (-7.53,1.91,-1.08,1.33),(-6.65,1.69,-1.02,1.08),(-6.05,1.58,-.965,1.04),
            (-5.1,1.72,-1.035,1.12),(-4.39,1.93,-1.12,1.24),(-3.41,2.28,-1.19,1.37),
            (-2.72,2.54,-1.29,1.398),(-2.16,2.73,-1.205,1.378),
            (-1.63,2.83,-1.076,1.389),(-1.28,2.66,-.92,1.33),(-.99,2.31,-.76,1.28),
            (-.79,1.72,-.626,1.1),(-.48,.931,-.55,.94),(-.23,.771,-.522,.87),
            (.27,.709,-.53,.82),(.88,.727,-.541,.79)]
        def sculpt(p,a):
            x,y,z=p
            # Pectoral planes, sternal channel and subtle abdominal relief
            # are part of the torso mesh, never separate intersecting spheres.
            def bump(u,v,w,h):
                return exp(-((abs(x)-u)/w)**2-((z-v)/h)**2)
            chest=.302*bump(1.307,-2.51,1.13,.777)-.077*bump(.01,-2.32,.13,.86)
            chest-=.075*bump(1.105,-3.31,.87,.109)
            abdomen=sum(.088*bump(.584,b,.489,.415) for b in (-3.82,-4.68,-5.54))
            abdomen+=.079*bump(1.37,-4.86,.29,1.07)-.066*bump(0,-4.784,.097,1.33)
            abdomen-=.072*bump(0,-5.99,.087,.112)
            return x,y-max(0,cos(a))*(chest+abdomen)+.124*bump(1.23,-2.13,.83,1)*max(0,-cos(a)),z
        rows=[(z,0,(f+b)/2,w,(b-f)/2,0) for z,w,f,b in sections]
        return self.add(loft("Body.torso",rows,self.skin,segments=112,detail=14,sculpt=sculpt),
                        {"pelvis":(0,.14,-8.25),"lumbar":(0,.13,-6.1),"chest":(0,.2,-3.9),
                         "thorax":(0,.14,-1.65),"neck":(0,.18,-.48),"skull":(0,.19,.81)})

    def arm(self, sign):
        side=".L" if sign==1 else ".R"
        # One surface spans deltoid, elbow, forearm, wrist and palm.
        src=[(-10.44,5.422,-.562,.431,.104,.555),(-10.292,5.39,-.573,.566,.198,.57),
             (-9.97,5.32,-.526,.598,.234,.59),(-9.64,5.246,-.446,.558,.279,.633),
             (-9.32,5.16,-.409,.469,.298,.696),(-9.05,5.075,-.364,.371,.302,.779),
             (-8.897,5.02,-.337,.381,.33,.747),(-8.58,4.916,-.262,.407,.364,.676),
             (-7.79,4.694,-.074,.48,.461,.56),(-6.86,4.423,.079,.617,.59,.407),
             (-6.336,4.258,.137,.652,.643,.34),(-5.93,4.102,.178,.608,.638,.256),
             (-5.65,4.005,.252,.501,.562,.172),(-5.48,3.93,.227,.49,.545,.131),
             (-5.181,3.821,.171,.517,.569,.093),(-4.411,3.573,.117,.631,.725,.073),
             (-3.758,3.376,.112,.7,.791,.055),(-3.085,3.18,.088,.723,.755,.026),
             (-2.43,2.995,.107,.877,.91,0),(-1.939,2.836,.11,.895,.943,0),
             (-1.541,2.728,.132,.774,.873,0),(-1.205,2.562,.161,.542,.604,0),
             (-1.064,2.44,.167,.153,.227,0)]
        rows=[(z,sign*x,y,w,d,sign*r) for z,x,y,w,d,r in src]
        self.add(loft("Body.arm"+side,rows,self.skin,segments=44,detail=9),
                 {"shoulder"+side:(sign*2.674,.11,-1.97),"elbow"+side:(sign*4,.24,-5.59),
                  "wrist"+side:(sign*5.06,-.353,-9.02),"palm"+side:(sign*5.32,-.52,-9.98)})
        self.hand(sign,side)

    def hand(self,sign,side):
        def local(u,v,z):
            return Vector((sign*(5.32+.846*u-.533*v),-.53+.533*u+.846*v,z))
        for i,(label,length,rad,splay) in enumerate([
                ("index",1.205,.139,-.104),("middle",1.34,.145,-.018),
                ("ring",1.227,.131,.077),("little",.972,.113,.16)]):
            offset=[-.412,-.131,.148,.398][i]
            start=-10.316+[.014,0,.017,.084][i]
            def digit(t):
                return local(offset+(.195+splay)*t,-.061-.125*t+.241*t*t,start-length*t)
            self.finger(label+side, digit, rad, ("MCP","PIP","DIP","tip"), (0,.448,.738,1))
        # Opposition places the thumb outside the row of four fingers. It
        # has a CMC, MCP and one IP joint, not a copied fifth finger.
        def thumb(t):
            return local(-.259-.527*t-.075*sin(t*pi),-.07-.34*t,-9.502-.98*t)
        self.finger("thumb"+side,thumb,.184,("CMC","MCP","IP","tip"),(0,.408,.714,1))

    def finger(self,name,fn,radius,labels,fractions):
        controls=[(-.139,.72),(0,1.05),(.187,.963),(.39,.876),(.446,.919),
                  (.515,.847),(.683,.751),(.741,.796),(.814,.742),(.913,.695),
                  (.959,.558),(.989,.331),(1,.079)]
        rows=[(z,x,y,radius*r,radius*r*.937,0) for t,r in reversed(controls)
              for x,y,z in [fn(t)]]
        self.add(loft("Digit."+name,rows,self.skin,segments=16,detail=12),
                 {name+"."+key:fn(t) for key,t in zip(labels,fractions)})

    def leg(self,sign):
        side=".L" if sign==1 else ".R"
        src=[(-19.978,1.41,.013,.318,.389),(-19.52,1.414,.111,.389,.41),
             (-19.292,1.408,.156,.411,.419),(-18.904,1.403,.195,.355,.429),
             (-18.33,1.401,.214,.394,.453),(-16.67,1.351,.284,.638,.686),
             (-15.909,1.306,.23,.728,.761),(-15.202,1.271,.085,.664,.689),
             (-14.71,1.239,-.061,.546,.591),(-14.308,1.207,-.134,.61,.661),
             (-14.029,1.19,-.115,.645,.709),(-13.692,1.181,-.091,.639,.699),
             (-12.847,1.141,-.081,.766,.837),(-11.202,1.064,-.002,.959,1.059),
             (-9.731,.981,.074,1.026,1.081),(-8.65,.915,.134,.972,1.051),
             (-8.14,.891,.16,.706,.771)]
        self.add(loft("Body.leg"+side,[(z,sign*x,y,w,d,0) for z,x,y,w,d in src],
                      self.skin,segments=44),
                 {"hip"+side:(sign*.929,.145,-8.36),"knee"+side:(sign*1.207,-.112,-14.212),
                  "ankle"+side:(sign*1.41,.117,-19.498)})
        # Foot sections advance along the sole from heel to metatarsals.
        profiles=[(-.672,.066,-20.273,-19.962),(-.539,.316,-20.447,-19.68),
                  (-.19,.437,-20.48,-19.38),(.263,.411,-20.474,-19.33),
                  (.803,.431,-20.39,-19.74),(1.352,.563,-20.478,-19.965),
                  (1.795,.565,-20.49,-20.08),(1.967,.394,-20.433,-20.153)]
        def point(t,a):
            w,base,top=sample(profiles,t)
            return (sign*(1.411+t*.104)+w*sin(a),-t,(top+base)/2-(top-base)*cos(a)/2)
        self.add(rings("Body.foot"+side,levels(profiles,12),32,point,self.skin),
                 {"ball"+side:(sign*1.581,-1.638,-20.244)})
        for i,(u,r,l) in enumerate([(-.39,.154,.739),(-.119,.112,.739),
                                     (.101,.104,.643),(.299,.092,.526),(.473,.079,.389)]):
            def toe(t,a):
                radius=r*sqrt(max(.005,1-(t*2-1)**2))
                return sign*(1.595+u+.089*t)+radius*sin(a),-1.696-l*t,-20.316-radius*cos(a)
            label="Toe."+str(i+1)+side
            self.add(rings(label,[j/16 for j in range(17)],16,toe,self.skin),
                     {label+".base":toe(.11,0),label+".tip":toe(1,0)})

    def build(self):
        self.torso()
        for sign in (1,-1):
            self.arm(sign)
            self.leg(sign)
        return self
