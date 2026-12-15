SKILLFORGE - INSTALLABLE APP
============================

Files: index.html, manifest.json, sw.js, icon-192.png, icon-512.png
(An installable web app must be served over https:// - opening index.html
directly from a folder still works as a normal web page, but "Install" will not appear.)

FASTEST FREE WAY TO PUT IT ONLINE (2 minutes)
1. Go to https://app.netlify.com/drop  (free, no coding needed)
2. Drag the whole SkillForge-App folder onto the page.
3. Netlify gives you a link like https://something.netlify.app

Other free options: GitHub Pages, Cloudflare Pages, Vercel.

INSTALL IT
- Android (Chrome): open the link > menu (3 dots) > "Install app" / "Add to Home screen"
- iPhone (Safari): open the link > Share > "Add to Home Screen"
- Windows/Mac/Linux (Chrome or Edge): open the link > click the install icon at the
  right end of the address bar > Install

Open it once while online so the Python engine is cached. After that it opens offline.
Your data is stored on the device you use (localStorage).
