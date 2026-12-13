from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

from .contracts import VARIABLES


def plot_png(result):
    variable=VARIABLES[result["filters"]["variable"]]
    im=Image.new("RGB",(1080,700),"#ffffff")
    d=ImageDraw.Draw(im)
    large=ImageFont.load_default(size=28)
    normal=ImageFont.load_default(size=18)
    def label(x,y,text,big=False):
        d.text((x,y),text,fill="#172d3b",font=large if big else normal)
    label(48,30,f"FloatChat | {variable['name']}",True)
    label(48,70,"SYNTHETIC FIXTURE" if result["snapshot"]["fixture"] else result["snapshot"]["revision"])
    groups=result["groups"]
    values=[b["median"] for g in groups for b in g["bins"] if b["median"] is not None]
    unit=result["units"][0] if len(result["units"])==1 else ""
    if not values or len(result["units"])!=1:
        label(48,128,"No unit-compatible data to chart.")
    else:
        low,high=min(values),max(values)
        if low==high:
            low,high=low-1,high+1
        z0,z1=(result["filters"][key] for key in ("depth_min","depth_max"))
        xt=lambda x:150+(x-low)/(high-low)*850
        yt=lambda y:165+(y-z0)/(z1-z0)*420
        colors=["#007a69","#bd581b"]
        label(150,116,f"{variable['name']} ({unit})")
        label(30,132,"Depth (m)")
        for i in range(6):
            y=z0+(z1-z0)*i/5
            yy=yt(y)
            d.line((150,yy,1000,yy),fill="#dfe9ec")
            label(53,yy-10,f"{y:g}")
            x=low+(high-low)*i/5
            xx=xt(x)
            d.line((xx,165,xx,585),fill="#edf1f3")
            label(xx-16,598,f"{x:.2f}")
        for i,g in enumerate(groups):
            c=colors[i]
            previous=None
            for b in g["bins"]:
                p=(xt(b["median"]),yt((b["min"]+b["max"])/2))
                if previous and b["bin"]==previous[0]+1 and not (b["sparse"] or previous[2]):
                    d.line((previous[1],p),fill=c,width=3)
                d.ellipse((p[0]-4,p[1]-4,p[0]+4,p[1]+4),fill="#ffffff" if b["sparse"] else c,outline=c,width=2)
                previous=(b["bin"],p,b["sparse"])
            y=634+i*26
            d.line((146,y+8,169,y+8),fill=c,width=4)
            label(180,y,f"{g['label']} | {g['profiles']} profiles, {g['floats']} floats")
    io=BytesIO()
    im.save(io,"PNG")
    return io.getvalue()
