"""Original editorial cover with a real captured dashboard after QA (1600×900)."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
im=Image.new("RGB",(1600,900),"#070B19");d=ImageDraw.Draw(im)
bg,panel,edge,green,cyan,white,muted="#070B19","#111A31","#2C3F64","#A78BFA","#22D3EE","#EAF2FF","#A9BBD9"
def font(n,b=False):
    p=Path("/usr/share/fonts/truetype/dejavu")/("DejaVuSans-Bold.ttf" if b else "DejaVuSans.ttf")
    return ImageFont.truetype(str(p),n) if p.exists() else ImageFont.load_default(size=n)
def t(x,y,s,n,c=white,b=False):d.text((x,y),s,font=font(n,b),fill=c)
def chamfer(box,cut,fill,outline,width=2):
    x,y,X,Y=box;poly=[(x+cut,y),(X-cut,y),(X,y+cut),(X,Y-cut),(X-cut,Y),(x+cut,Y),(x,Y-cut),(x,y+cut)]
    d.polygon(poly,fill=fill);d.line(poly+[poly[0]],fill=outline,width=width,joint="curve")
for x in range(0,1600,50):d.line((x,0,x,900),fill="#111A31")
for y in range(0,900,50):d.line((0,y,1600,y),fill="#111A31")
chamfer((48,44,1552,856),22,bg,edge)
chamfer((86,80,146,142),10,panel,green)
d.line([(119,88),(104,112),(117,112),(106,135),(133,105),(119,105),(127,88)],fill=cyan,width=4)
t(166,82,"FUTURE INTELLIGENCE",26,green,True);t(166,118,"ELECTRIC AURORA  /  V1.1",15,muted,True)
d.line((86,161,1515,161),fill=edge,width=2)
t(86,216,"BRAZIL",85,white,True);t(86,315,"ENERGY",85,white,True);t(86,414,"INTELLIGENCE",60,green,True)
t(90,513,"Centro de inteligência elétrica",25,white,True)
t(90,557,"Carga, geração, sazonalidade e fluxos",19,muted)
t(90,590,"Dados reais ONS • período 2023–2025",19,muted)
chamfer((90,646,562,691),10,panel,green,1)
t(106,657,"HISTÓRICO OFICIAL  |  EXPERIMENTOS",16,cyan,True)
t(90,739,"HEWERSON FRANCELINO",23,white,True)
t(90,775,"Estudante de Data Science • IA como apoio",17,muted)
scr=Image.open(ROOT/"assets/qa-desktop.png").convert("RGB");scr.thumbnail((800,480),Image.Resampling.LANCZOS)
x,y=701,236;chamfer((x-12,y-12,x+812,y+scr.height+12),12,panel,edge,2)
im.paste(scr,(x+(800-scr.width)//2,y))
t(701,190,"VISÃO EXECUTIVA  /  DASHBOARD VALIDADO",18,cyan,True)
t(701,y+scr.height+30,"4 subsistemas  |  1.096 dias  |  SIN",20,white,True)
t(701,y+scr.height+62,"Fonte oficial ONS; não é monitoramento em tempo real.",15,muted)
d.line((86,814,1514,814),fill=edge,width=1)
t(86,825,"BRAZIL ENERGY INTELLIGENCE",14,muted,True);t(1270,825,"V1.1 • EDUCACIONAL",14,muted,True)
im.save(ROOT/"assets/cover.png",optimize=True)
