import base64,json,os,sys
from playwright.sync_api import sync_playwright as P
A=json.load(open('art.json')); os.makedirs('o',exist_ok=True); only=sys.argv[1:]
with P() as p:
    b=p.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']); g=b.new_page(); g.on('pageerror',lambda e:print(e)); g.goto('file://'+os.getcwd()+'/i.html'); g.wait_for_function('window.ready'); g.evaluate("document.fonts.load('italic 800 40px Num','0123456789')")
    for s in 'TC':
        for k in A[s]:
            if only and k not in only: continue
            try: open(f'o/{s}_{k}.png','wb').write(base64.b64decode(g.evaluate('a=>draw(...a)',[s,k]).split(',')[1]))
            except Exception as e: print(s,k,str(e)[:200])
