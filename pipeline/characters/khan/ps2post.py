import sys, numpy as np
from PIL import Image, ImageFilter
B=np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]])/16-0.5
def ps2(path, out, scale=3, levels=32):
    im=Image.open(path).convert('RGB')
    a=np.asarray(im).astype(float)/255
    a=np.clip((a-0.02)*1.08,0,1)                 # crush blacks a bit
    g=a.mean(2,keepdims=True); a=g+(a-g)*0.82    # muted colors
    h,w,_=a.shape; t=np.tile(B,(h//4+1,w//4+1))[:h,:w,None]
    a=np.floor(a*(levels-1)+0.5+t*0.9)/(levels-1) # 5-bit ordered dither
    im=Image.fromarray((np.clip(a,0,1)*255).astype(np.uint8))
    im=im.resize((w*scale,h*scale),Image.NEAREST).filter(ImageFilter.GaussianBlur(0.6))  # soft CRT/bilinear feel
    im.save(out)
for p in sys.argv[1:]: ps2(p, p.replace('raw_','ps2_'))
