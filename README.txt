================================================================
 NManager — Cup Series League Sim (Browser Edition)
 README
================================================================

NManager runs entirely in your web browser -- on a phone, tablet or
computer. The whole game (including its Python simulation engine,
via Pyodide) downloads the first time you open it, and from then on
it starts and plays with no internet connection.

The game lives at a web address you publish yourself on GitHub Pages
(free). The steps are below under PUBLISHING THE GAME ON GITHUB PAGES.
Once it's published, everyone just opens the link.


PLAYING
----------------------------------------------------------------

1. Open the game's link (https://YOUR-USERNAME.github.io/nmanager/).
   The first visit downloads the game (about 15 MB) -- a loading
   screen shows while that happens. After that it opens in a few
   seconds, online or not.

2. iPhone / iPad: in Safari, tap the Share button, then
   "Add to Home Screen". Open the game from that icon from then on:
   it opens full-screen like an app and works offline.
   Android: in Chrome, tap the ⋮ menu, then "Add to Home screen"
   (or "Install app").
   Computer: in Chrome or Edge, the "Install" icon at the right end
   of the address bar does the same; or just bookmark the page.

3. Your league is kept automatically: close the app at any time and
   it reopens right where you left off.


SAVES AND BACKUPS
----------------------------------------------------------------

- Save / Load works as before. Saves are kept in this browser on
  this device (a phone and a computer each have their own).
- EXPORT (next to each save) downloads the save as a file: a backup,
  or a way to move a league to another device. IMPORT SAVE FILE on
  the Save / Load page adds that file as a save on the new device.
- Make an export now and then. Browsers can clear a website's data
  when a device runs very low on storage, and private/incognito
  windows don't keep anything.
- Saves belong to the game's web address. Keep the same address
  (don't rename the GitHub repository or your GitHub username), or
  export your saves first.


UPDATES
----------------------------------------------------------------

When a new version is published, the game downloads it in the
background the next time it's opened with a connection, then shows
"A new version of NManager is ready" -- tap UPDATE NOW. Your league
and saves stay as they are.


PUBLISHING THE GAME ON GITHUB PAGES (first time)
----------------------------------------------------------------

You need: a free GitHub account and the free GitHub Desktop app.
This takes about 15 minutes the first time.

A. Make a GitHub account
   1. Go to https://github.com and click "Sign up". Your username
      becomes part of the game's address, so pick one you like.

B. Install GitHub Desktop
   1. Download it from https://desktop.github.com and install it.
   2. Open it and sign in with your GitHub account.

C. Create the game's repository (the folder GitHub keeps in sync)
   1. In GitHub Desktop: File > New Repository...
   2. Name: nmanager   (lowercase; it's the end of the web address)
   3. Local Path: pick a place you'll remember, e.g. Documents.
   4. Leave "Initialize this repository with a README" unticked,
      Git Ignore: None, License: None.
   5. Click "Create Repository".

D. Put the game's files in it
   1. In GitHub Desktop: Repository > Show in Finder (Mac) /
      Show in Explorer (Windows). This opens the new, empty
      "nmanager" folder.
   2. Unzip the NMAlpha zip. Inside it is a folder named "nmanager".
      Open that folder and copy EVERYTHING inside it into the
      repository folder from step 1.
      Important: there's a hidden folder named ".github" -- it must
      come too (it's what tells GitHub how to publish the game).
        Mac: in Finder press Cmd + Shift + . (period) to show hidden
             files before selecting everything.
        Windows: in File Explorer choose View > Show > Hidden items.
      When you're done, the repository folder should directly
      contain: .github, backend, frontend, README.txt (and a few
      other files) -- not a single "nmanager" folder inside it.
   3. Back in GitHub Desktop, the left side now lists the files.
      Check that ".github/workflows/deploy.yml" is in the list.

E. Upload it to GitHub
   1. Bottom-left of GitHub Desktop, in "Summary" type:
      First version
   2. Click "Commit to main".
   3. Click "Publish repository" (top). UNTICK "Keep this code
      private" -- free GitHub Pages only works for public
      repositories. Click "Publish Repository".

F. Turn on GitHub Pages
   1. In GitHub Desktop: Repository > View on GitHub. Your browser
      opens the repository's page.
   2. Click "Settings" (top of the page; on a phone it may be under
      the ⋯ menu), then "Pages" in the list on the left.
   3. Under "Build and deployment", set "Source" to
      "GitHub Actions".

G. Publish it
   1. Click the "Actions" tab at the top of the repository page.
   2. You'll likely see a run named "First version" with a red X --
      that's expected: it tried to publish before Pages was turned
      on. Click "Publish NManager" on the left, then the
      "Run workflow" button on the right, then the green
      "Run workflow" button.
   3. Wait 2-4 minutes until the run shows a green check mark.
   4. Your game is live at:
          https://YOUR-USERNAME.github.io/nmanager/
      (Settings > Pages also shows the address.)
   5. Open it on your phone and add it to the Home Screen (see
      PLAYING above).


PUBLISHING A NEW VERSION
----------------------------------------------------------------

1. Unzip the new NMAlpha zip.
2. Copy everything inside its "nmanager" folder (hidden .github
   folder included) into your repository folder, replacing the
   files that are there.
3. In GitHub Desktop: type a Summary (e.g. "Version 0.2.3.8.8"),
   click "Commit to main", then "Push origin".
4. GitHub publishes it automatically in 2-4 minutes (the Actions
   tab shows progress). Players see the "new version" banner the
   next time they open the game online.


TROUBLESHOOTING
----------------------------------------------------------------

The game says "The game couldn't start"
  - On the very first visit the device must be online. Check the
    connection and tap TRY AGAIN.
  - Private / incognito windows may block the storage the game
    needs. Use a normal window.

The Actions run failed (red X) after step G
  - Click the failed run to see which step failed.
  - "Get Pages site failed" / "Not Found": Pages isn't set to
    GitHub Actions yet -- redo step F, then run the workflow again.
  - Make sure ".github/workflows/deploy.yml" was uploaded (step D).

The page shows "404 There isn't a GitHub Pages site here"
  - The first publish hasn't finished yet, or failed -- check the
    Actions tab.

My league disappeared
  - Saves are per browser and per device, and tied to the game's
    address. Import an exported save file on the Save / Load page.


FOR DEVELOPERS
----------------------------------------------------------------

- frontend/: the React app. `npm install`, then `npm run build`
  makes frontend/dist -- the complete website. The build runs
  frontend/build-browser.mjs after Vite, which adds Pyodide (Python
  for the browser), the game's Python code (backend/app) and the
  offline-support file.
- backend/app/: the game itself (Python). In the browser,
  backend/app/browser_runtime.py runs main.py's routes without a
  server; frontend/public/engine-worker.js loads it.
- The old launchers ("Play NManager" files, play.py) still run the
  game on a computer: they build the same website and serve it
  locally.
