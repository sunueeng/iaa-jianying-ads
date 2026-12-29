"""RGB frame effects in final display coordinates. Frame numbers are zero based."""
from PIL import Image, ImageFilter, ImageDraw, ImageChops
import math
from functools import lru_cache

def ease(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)

def center(e,f):
    path=e.get('path')
    if not path:return e['x'],e['y']
    if f<=path[0][0]:return tuple(path[0][1:])
    for (t,x,y),(b,r,s) in zip(path,path[1:]):
        if f<=b:
            k=(f-t)/(b-t)
            return round(x+k*(r-x)),round(y+k*(s-y))
    return tuple(path[-1][1:])

@lru_cache(maxsize=24)
def feather_mask(width,height,a,b,w,h,f):
    import numpy as np
    yy,xx=np.ogrid[:height,:width]
    dx=np.maximum(0,np.maximum(a-xx,xx-(a+w-1)))
    dy=np.maximum(0,np.maximum(b-yy,yy-(b+h-1)))
    k=np.minimum(np.hypot(dx,dy)/f,1)
    return Image.fromarray(np.rint(255*(1-k*k*(3-2*k))).astype(np.uint8))

def fill_core(im,x,y,right,bottom):
    # Prefer the cleaner neighbour when text is next to a moving object.
    import numpy as np
    if y==0 and bottom==im.height:raise ValueError('没有可用于遮挡的上下背景，请换镜头')
    def sample(y0,y1):
        v=np.asarray(im.crop((x,y0,right,y1)),dtype=np.float32)
        line=np.median(v,axis=0)
        variation=np.mean(v.std(axis=0))+np.mean(line.std(axis=0))
        return line,variation
    top=sample(max(0,y-7),y) if y else None
    bot=sample(bottom,min(bottom+7,im.height)) if bottom<im.height else None
    a,va=top or bot
    b,vb=bot or top
    if va>vb*2+8:a=b
    if vb>va*2+8:b=a
    strip=Image.fromarray(np.stack([a,b]).astype('uint8'))
    im.paste(strip.resize((right-x,bottom-y),Image.Resampling.BILINEAR),(x,y))

def clean(im,x,y,w,h,feather):
    """Cover entire logo from adjacent pixels before blurring. No original at the core."""
    f=max(8,int(feather))
    if x<0 or y<0 or x+w>im.width or y+h>im.height or min(w,h)<1:
        raise ValueError('mask outside image')
    box=max(0,x-2*f),max(0,y-2*f),min(im.width,x+w+2*f),min(im.height,y+h+2*f)
    a,b=x-box[0],y-box[1]
    fill_core(im,x,y,x+w,y+h)
    patch=im.crop(box)
    patch=patch.filter(ImageFilter.GaussianBlur(max(3,min(w,h)*.16)))
    # Opaque core throughout. Fade outward with zero slope at both boundaries.
    mask=feather_mask(patch.width,patch.height,a,b,w,h,f)
    im.paste(patch,box[:2],mask)
    return im

def focus(im,points,amount):
    mask=Image.new('L',im.size)
    out=im.copy()
    for x,y,r,u,mag in points:
        z=1+(mag-1)*u
        radius=round(r*z)
        w=int(radius*1.45)
        lens=im.transform((2*w,2*w),Image.Transform.AFFINE,(1/z,0,x-w/z,0,1/z,y-w/z),Image.Resampling.BICUBIC)
        feather=Image.new('L',lens.size)
        ImageDraw.Draw(feather).ellipse((w-radius,w-radius,w+radius,w+radius),fill=round(255*u))
        feather=feather.filter(ImageFilter.GaussianBlur(max(3,radius*.09)))
        out.paste(lens,(x-w,y-w),feather)
        temp=Image.new('L',im.size)
        temp.paste(feather,(x-w,y-w))
        mask=ImageChops.lighter(mask,temp)
    dim=out.point([round(v*(1-amount*max(p[3] for p in points))) for v in range(256)]*3)
    out=Image.composite(out,dim,mask)
    g=ImageDraw.Draw(out,'RGBA')
    for x,y,r,u,mag in points:
        r=round(r*(1+(mag-1)*u))
        gold=(255,220,46,int(255*u));ink=(19,22,41,int(229*u))
        for j in range(4):
            for width,color in ((10,ink),(5,gold)):
                g.arc((x-r,y-r,x+r,y+r),j*90+15,j*90+75,fill=color,width=width)
        ty=y-r-10 if y-r>80 else y+r+10
        sy=1 if ty<y else -1
        g.polygon([(x+dx,ty-sy*dy) for dx,dy in [(0,0),(-24,24),(-10,24),(-10,47),(10,47),(10,24),(24,24)]],gold,ink,4)
    return out

def apply(im,f,events):
    markers=[];amount=0
    # Merge contacting cores before sampling background. No masked pixels are sampled.
    boxes=[]
    for e in events:
        if e['kind']!='mask' or not e['start']<=f<e['end']:continue
        x,y=center(e,f)
        right,bottom,r=x+e['w'],y+e['h'],e.get('feather',52)
        j=0
        while j<len(boxes):
            l,t,rr,bb,fr=boxes[j]
            if x>rr or y>bb or right<l or bottom<t:
                j+=1
                continue
            x,y,right,bottom,r=min(x,l),min(y,t),max(right,rr),max(bottom,bb),max(r,fr)
            boxes.pop(j);j=0
        boxes.append((x,y,right,bottom,r))
    if len(boxes)>1:
        for x,y,right,bottom,_ in boxes:fill_core(im,x,y,right,bottom)
    for x,y,right,bottom,r in boxes:
        im=clean(im,x,y,right-x,bottom-y,r)
    for e in events:
        a,b=e['start'],e['end']
        if e['kind']=='mask' or not a<=f<b:continue
        x,y=center(e,f);kind=e['kind']
        t=(f-a)/max(1,b-a-1)
        u=ease(min((f-a+1)/6,(b-f)/6))
        if kind=='focus':
            markers.append((x,y,e['r'],u,e.get('mag',1.32)))
            amount=max(amount,e.get('opacity',.51))
        elif kind=='push':
            z=1+(e.get('mag',1.16)-1)*math.sin(math.pi*t)**2
            left=x*(1-1/z);top=y*(1-1/z)
            im=im.resize(im.size,Image.Resampling.BICUBIC,(left,top,left+im.width/z,top+im.height/z))
        elif kind=='impact':
            g=ImageDraw.Draw(im,'RGBA')
            for j in range(12):
                theta=j*math.pi/6
                r=e.get('r',68)+120*t
                def point(d,delta=0):
                    return x+math.cos(theta+delta)*d,y+math.sin(theta+delta)*d
                g.polygon([point(r,-.035),point(r+80*(1-t)),point(r,.035)],(255,220 if j%2 else 252,120,int(230*(1-t))))
        elif kind=='trace':
            g=ImageDraw.Draw(im,'RGBA')
            for n in range(max(a,f-12),f):
                v=1-(f-n)/14
                g.line([center(e,n),center(e,n+1)],fill=(255,234,91,int(235*u*v)),width=round(9*v)+1)
            g.ellipse((x-8,y-8,x+8,y+8),fill=(255,250,215,int(251*u)))
        elif kind=='pulse':
            g=ImageDraw.Draw(im,'RGBA')
            for offset in [0,.28]:
                k=t-offset
                if k>=0:
                    r=e.get('r',60)*(1+k*.93)
                    g.ellipse((x-r,y-r,x+r,y+r),outline=(255,232,96,int(225*(1-k))),width=5)
        elif kind=='speedlines':
            g=ImageDraw.Draw(im,'RGBA')
            for j in range(22):
                theta=math.pi*j/11
                def edge(r):return x+math.cos(theta)*r,y+math.sin(theta)*r
                radius=min(im.size)*(.38+.12*(j%3)/2-.12*t)
                g.line([edge(radius),edge(radius+65+60*(j%2))],fill=(246,251,255,int(164*u)),width=3+j%3)
        elif kind=='route':
            # Draw the observed path progressively. Never extrapolate past the player.
            g=ImageDraw.Draw(im,'RGBA')
            pts=[center(e,i) for i in range(a,f+1)]
            if len(pts)>1:
                g.line(pts,fill=(9,33,55,int(224*u)),width=15,joint='curve')
                g.line(pts,fill=(68,250,230,int(246*u)),width=8,joint='curve')
            for px,py in pts[::8]:
                g.ellipse((px-5,py-5,px+5,py+5),fill=(255,255,230,int(228*u)))
            g.ellipse((x-10,y-10,x+10,y+10),fill=(255,222,60,int(255*u)),outline=(18,29,45,int(255*u)),width=3)
        elif kind=='sweep':
            g=ImageDraw.Draw(im,'RGBA')
            r=e.get('r',105)
            yy=y-r+2*r*ease(t)
            for side in (-1,1):
                for edge_y in (y-r,y+r):
                    g.line((x+side*r,edge_y,x+side*(r-24),edge_y),fill=(8,43,51,int(238*u)),width=8)
                    g.line((x+side*r,edge_y,x+side*(r-24),edge_y),fill=(93,255,208,int(255*u)),width=4)
            g.line((x-r,yy,x+r,yy),fill=(5,32,48,int(232*u)),width=10)
            for j in range(14):
                g.line((x-r,yy-j*2,x+r,yy-j*2),fill=(80,250,230,int(65*u*(1-j/14))),width=2)
            g.line((x-r,yy,x+r,yy),fill=(217,255,248,int(255*u)),width=4)
            for xx in [x-r,x+r]:
                g.line((xx,y-r,xx,y+r),fill=(64,241,235,int(135*u)),width=3)
        elif kind=='recoil':
            # A single damped kick with overscan; no frozen frames.
            strength=min(1,max(0,e.get('strength',.7)))
            kick=strength*math.sin(math.pi*min(1,t*3))*math.exp(-t*2)
            z=1+.065*strength*math.sin(math.pi*t)**2+.033*kick
            dx=(im.width-im.width/z)/2;dy=(im.height-im.height/z)/2
            l=dx*(1+.48*kick);top=dy*(1-.68*kick)
            im=im.resize(im.size,Image.Resampling.BICUBIC,(l,top,l+im.width/z,top+im.height/z))
        elif kind=='sparks':
            g=ImageDraw.Draw(im,'RGBA')
            r=e.get('r',145)
            for i in range(17):
                angle=i*2.39996
                d=r*(.23+.8*ease(t))*(.7+.36*math.sin(i*19)**2)
                px=x+math.cos(angle)*d;py=y+math.sin(angle)*d+r*.38*t*t
                size=(8+i%8)*math.sin(math.pi*t)**.45
                poly=[(px+size*(1 if j%2==0 else .27)*math.cos(j*math.pi/4),py+size*(1 if j%2==0 else .27)*math.sin(j*math.pi/4)) for j in range(8)]
                g.polygon(poly,outline=(124,58,14,int(225*(1-t))),width=2,fill=(255,213 if i%2 else 251,73 if i%2 else 225,int(248*math.sin(math.pi*t)**.35)))
        elif kind=='bracket':
            g=ImageDraw.Draw(im,'RGBA')
            r=round(e['r']*(1+.25*(1-u)))
            for dx in [-1,1]:
                for dy in [-1,1]:
                    g.line([(x+dx*r*.54,y+dy*r),(x+dx*r,y+dy*r),(x+dx*r,y+dy*r*.54)],fill=(255,233,61,int(245*u)),width=7)
        else:raise ValueError(kind)
    return focus(im,markers,amount) if markers else im

