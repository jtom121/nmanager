import os,sys
from PIL import Image
out=sys.argv[1]; t=0
for f in sorted(os.listdir('o')):
    im=Image.open('o/'+f).resize((960,1216)).crop((88,100,888,1156)).resize((320,422),Image.LANCZOS); p=f"{out}/{'trophy' if f[0]=='T' else 'collectible'}-{f[2:-4]}.webp"; im.save(p,'WEBP',quality=82,method=6); t+=os.path.getsize(p)
print(t//1024,'KB')
