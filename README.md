# Rail Baron: Train Empire

A mobile-first 3D idle/tycoon railway game built with plain HTML, CSS, JavaScript, and Three.js r160 (`https://cdnjs.cloudflare.com/ajax/libs/three.js/0.160.0/three.min.js`). Zero build step, zero npm dependencies — ready to deploy straight to GitHub Pages.

## Features
- **Realistic train movement**: Long multi-station loops (no tiny merry-go-round), smooth eased acceleration and braking, slower on curves and faster on straights, 2–3 second station stops with visible cargo loading/unloading, floating `+$` popups, wagon sway on turns, and quality-tiered steam/diesel smoke particles.
- **2 Worlds**: **Red Mesa** (desert canyon) and **Nova Metroplex** (electric city), each with its own rail loop, scenery, bridges, and expandable plots.
- **Fleet & Economy**: 6 locomotives (`steam`, `freight`, `diesel`, `electric`, `bullet`, `nova`), 3 wagon types (`flat`, `box`, `tank`), speed/capacity/income upgrades, station levels (`LV n`), train paint liveries, and expandable "Under Construction" plots.
- **Retention & Systems**: 7-day Daily Login Reward, Story Chapters 1 & 2 (shown once), Offline Earnings ("Welcome back"), placeholder ×2 Rewarded Ad timer (`AD_FAKE_SEC = 3`), Settings modal (sound, graphics quality tiers 0/1/2, follow-train camera, reset progress), and 5-second `localStorage` autosave.
- **Camera & Performance**: Isometric-style camera with drag-to-pan, mouse wheel and two-finger pinch zoom, smooth easing, optional Follow Train toggle, auto-detected mobile quality tier, and live FPS meter.
- **PWA / Offline Ready**: Service worker (`railbaron-v2`) caches the app shell, pinned Three.js r160 bundle, GLB models, and texture atlases.

## Project Structure
- `index.html` — Complete game engine, GLB 2.0 loader (`flipY = false`), UI, and `window.TrainGame` API
- `sw.js` — Service worker (`railbaron-v2`)
- `manifest.json` — Web app manifest
- `make_icons.py` — Generates `icon.png`, `icon-192.png`, and `icon-512.png`
- `test_game.py` — Playwright mobile verification suite (port 8931, 420×860)
- `assets/` — 17 `.glb` models, `Textures/` atlases, and `assets/README.md` mapping
- `.nojekyll` — Disables Jekyll processing on GitHub Pages

## Local Run & Testing
```bash
python make_icons.py
python test_game.py
```
(Or serve locally with `python -m http.server 8931` and open `http://localhost:8931/`.)

## Deploy to GitHub Pages
1. Push all files in this repository to GitHub on the `main` branch.
2. Open your repository **Settings → Pages**.
3. Under **Build and deployment → Source**, choose **Deploy from a branch**.
4. Select branch **`main`** and folder **`/ (root)`**, then click **Save**.
5. No build step is needed — `.nojekyll` ensures static assets and `/assets/Textures/` are served directly.
