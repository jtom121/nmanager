The 3D trophies and collectibles in frontend/src/trophies are pictures made
from these files. The game doesn't use anything in here.

art.json   every design as SVG ("T" trophies, "C" collectibles)
cfg.json   how each part becomes 3D: L turned on a lathe, O the same but open
           on top, P fully round, C carved (round edges, flat face), F flat (with a depth), D painted on what's
           behind it, X left out (see sculpt() in main.js)
main.js    the models, materials and lighting (three.js)
The race cars are one model, stockCar() in main.js; CARS says where they go.

npm install three@0.170 esbuild@0.24 delaunator
npx esbuild main.js --bundle --outfile=b.js
cp ../../frontend/src/fonts/InterTight-ExtraBoldItalic.woff2 num.woff2   (car numbers)
python3 render.py [names]      pictures into o/ (needs Playwright)
python3 export.py ../../frontend/src/trophies
