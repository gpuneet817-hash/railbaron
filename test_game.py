"""Automated Playwright verification suite for Rail Baron: Train Empire."""
from __future__ import annotations

import functools
import http.server
import json
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
PORT = 8931
URL = f"http://127.0.0.1:{PORT}/"
THREE_URL = "https://cdnjs.cloudflare.com/ajax/libs/three.js/0.160.0/three.min.js"
FALLBACK_SLOTS = {"station_desert", "station_city", "house", "horse"}
EXPECTED_GLBS = [
    "locomotive_steam", "locomotive_freight", "locomotive_diesel",
    "locomotive_electric", "locomotive_bullet", "locomotive_nova",
    "wagon_flat", "wagon_box", "wagon_tank",
    "tree", "pine_tree", "bridge", "rock", "cactus", "fence", "street_lamp", "car",
]

passed = 0
failed = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS: {name}" + (f" ({detail})" if detail else ""))
    else:
        failed += 1
        print(f"FAIL: {name}" + (f" — {detail}" if detail else ""))


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        pass


class ThreadedServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_server() -> ThreadedServer:
    handler = functools.partial(QuietHandler, directory=str(ROOT))
    httpd = ThreadedServer(("127.0.0.1", PORT), handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd


def run_static_checks() -> None:
    # 1. Three.js pinned URL HTTP 200
    try:
        req = urllib.request.Request(THREE_URL, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            status = resp.status
            acao = resp.headers.get("Access-Control-Allow-Origin", "")
        check("three.js pinned URL returns HTTP 200", status == 200, f"status={status}, ACAO={acao!r}")
    except Exception as e:
        check("three.js pinned URL returns HTTP 200", False, str(e))

    # 2. Manifest validity
    manifest_path = ROOT / "manifest.json"
    try:
        m = json.loads(manifest_path.read_text(encoding="utf-8"))
        icon_sizes = {ic.get("sizes") for ic in m.get("icons", [])}
        ok = (
            str(m.get("name", "")).startswith("Rail Baron")
            and m.get("display") == "standalone"
            and "192x192" in icon_sizes
            and "512x512" in icon_sizes
        )
        check("manifest.json valid", ok, f"name={m.get('name')!r}, sizes={sorted(icon_sizes)}")
    except Exception as e:
        check("manifest.json valid", False, str(e))

    # 3. Icons & .nojekyll & assets/README.md
    for fn in ("icon.png", "icon-192.png", "icon-512.png", ".nojekyll"):
        check(f"{fn} exists", (ROOT / fn).exists())
    readme_assets = ASSETS / "README.md"
    check("assets/README.md exists", readme_assets.exists() and readme_assets.stat().st_size > 40)

    # 4. Exactly 17 .glb files in /assets/
    glbs = sorted(p.stem for p in ASSETS.glob("*.glb"))
    check("exactly 17 .glb files in /assets/", glbs == sorted(EXPECTED_GLBS), f"found={len(glbs)}: {glbs}")

    # 5. sw.js syntax via node --check (if node available)
    sw_path = ROOT / "sw.js"
    node_bin = shutil.which("node")
    if node_bin:
        res = subprocess.run([node_bin, "--check", str(sw_path)], capture_output=True, text=True)
        check("sw.js syntax valid (node --check)", res.returncode == 0, res.stderr.strip())
    else:
        print("INFO: node not found on PATH; will verify sw.js syntax via Chromium V8 parser")


def run_browser_checks() -> None:
    page_errors: list[str] = []
    console_errors: list[str] = []

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader",
                    "--ignore-gpu-blocklist",
                ],
            )
        except Exception:
            browser = p.chromium.launch(
                channel="chrome",
                headless=True,
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader",
                    "--ignore-gpu-blocklist",
                ],
            )
        context = browser.new_context(
            viewport={"width": 420, "height": 860},
            has_touch=True,
            is_mobile=True,
            device_scale_factor=1,
        )
        page = context.new_page()
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on("console", lambda msg: (
            console_errors.append(msg.text)
            if msg.type == "error" and "Failed to load resource" not in msg.text
            else None
        ))

        # Check sw.js syntax in Chromium V8 if node wasn't available
        if not shutil.which("node"):
            sw_code = (ROOT / "sw.js").read_text(encoding="utf-8")
            ok_sw, err_sw = page.evaluate(
                """(code) => {
                    try { new Function(code); return [true, '']; }
                    catch (e) { return [false, String(e)]; }
                }""",
                sw_code,
            )
            check("sw.js syntax valid (V8 parser fallback; node missing)", ok_sw, err_sw)

        page.goto(URL, wait_until="domcontentloaded", timeout=30000)

        # Loading screen hides & 3D scene ready
        page.wait_for_function(
            """() => {
                const ls = document.getElementById('loading-screen');
                return window.TrainGame && window.TrainGame.r3d && window.TrainGame.r3d.scene
                    && ls && getComputedStyle(ls).display === 'none';
            }""",
            timeout=25000,
        )
        check("loading screen hides & 3D scene ready", True)

        # 21 model slots registered, 13 eager GLBs + 4 lazy World-2 GLBs + 4 box fallbacks
        model_info = page.evaluate(
            """() => {
                const m = TrainGame.r3d.models;
                const keys = Object.keys(m);
                const fallbacks = keys.filter(k => m[k].isFallback).sort();
                const eagerGlbs = keys.filter(k => !m[k].isFallback && m[k].loaded).sort();
                const lazyGlbs = keys.filter(k => m[k].lazy && !m[k].loaded).sort();
                return { total: keys.length, fallbacks, eagerGlbs, lazyGlbs, routeLen: TrainGame.r3d.routeLength, stCount: TrainGame.r3d.stations.length };
            }"""
        )
        check("21 model slots registered", model_info["total"] == 21, f"total={model_info['total']}")
        check("13 eager GLB models loaded on World 1 boot", len(model_info["eagerGlbs"]) == 13, f"loaded={len(model_info['eagerGlbs'])}")
        check("4 World 2 GLBs lazy-deferred on boot",
              model_info["lazyGlbs"] == ["locomotive_bullet", "locomotive_electric", "locomotive_nova", "pine_tree"],
              f"lazy={model_info['lazyGlbs']}")
        check("4 box fallbacks registered", set(model_info["fallbacks"]) == FALLBACK_SLOTS, f"fallbacks={model_info['fallbacks']}")
        check("route has >= 2 stations & long path", model_info["stCount"] >= 2 and model_info["routeLen"] > 80,
              f"stations={model_info['stCount']}, len={model_info['routeLen']:.1f}")

        # Audio must stay locked before first user tap (mobile autoplay rule)
        pre_audio = page.evaluate("() => TrainGame.audio")
        check("audio locked before first user gesture",
              (not pre_audio["unlocked"]) and pre_audio["ctxState"] == "uncreated",
              f"pre={pre_audio}")

        # Daily popup appears on fresh profile & claim works -> Story Ch 1 opens -> Skip works
        daily_open = page.locator("#modal-daily.open").is_visible()
        check("daily popup appears on fresh profile", daily_open)
        cash_before_daily = page.evaluate("() => TrainGame.state.cash")
        page.click("#btn-daily-claim")
        page.wait_for_timeout(450)
        cash_after_daily = page.evaluate("() => TrainGame.state.cash")
        check("daily reward claim credits cash", cash_after_daily > cash_before_daily,
              f"{cash_before_daily} -> {cash_after_daily}")

        post_audio = page.evaluate("() => TrainGame.audio")
        check("audio unlocks after first user tap", post_audio["unlocked"] and post_audio["musicPlaying"],
              f"post={post_audio}")

        story1_open = page.locator("#modal-story.open").is_visible()
        check("story chapter 1 opens after daily claim", story1_open)
        page.click("#btn-story-skip")
        page.wait_for_timeout(380)
        check("story chapter 1 can be skipped", not page.locator("#modal-story.open").is_visible()
              and page.evaluate("() => !!TrainGame.state.storySeen[1]"))

        # First-time tutorial opens once after Story Ch 1, can advance & skip, persists seen flag
        tut_open = page.locator("#tutorial-hint.open").is_visible()
        check("tutorial opens after story chapter 1", tut_open)
        page.click("#btn-tut-next")
        page.wait_for_timeout(120)
        step_txt = page.locator("#tut-step").text_content()
        check("tutorial advances hint step", "2 of 5" in (step_txt or ""), f"step={step_txt!r}")
        page.click("#btn-tut-skip")
        page.wait_for_timeout(150)
        check("tutorial can be skipped and saved as seen",
              (not page.locator("#tutorial-hint.open").is_visible())
              and page.evaluate("() => TrainGame.state.tutorialSeen === true")
              and (not page.evaluate("() => TrainGame.tutorial()")))

        # Compact K/M/B/T formatting check
        fmt_ok = page.evaluate("""() => ({
            k: TrainGame.fmtCash(1250),
            m: TrainGame.fmtCash(2500000),
            b: TrainGame.fmtCash(3200000000),
            t: TrainGame.fmtCash(4500000000000)
        })""")
        check("compact K/M/B/T cash formatting works",
              fmt_ok["k"].endswith("K") and fmt_ok["m"].endswith("M") and fmt_ok["b"].endswith("B") and fmt_ok["t"].endswith("T"),
              f"fmt={fmt_ok}")

        # Story chapter 2 hook works
        ch2_res = page.evaluate("() => TrainGame.story(2)")
        page.wait_for_timeout(150)
        check("story chapter 2 hook works", ch2_res and page.locator("#modal-story.open").is_visible())
        page.click("#btn-story-skip")
        page.wait_for_timeout(150)

        # Grant test cash to exercise shop, upgrades, paint, world unlock
        page.evaluate("() => { TrainGame.state.cash = 5000; }")

        # Buy locomotive + upgrade
        page.click('.dock-btn[data-sheet="shop"]')
        page.wait_for_timeout(200)
        cash_pre_buy = page.evaluate("() => TrainGame.state.cash")
        page.click('button[data-loco="freight"]')
        page.wait_for_timeout(150)
        bought_ok = page.evaluate("() => TrainGame.state.ownedLocos.includes('freight') && !!TrainGame.state.achievements.loco_2")
        check("buying train works", bought_ok)

        page.click('.dock-btn[data-sheet="upgrades"]')
        page.wait_for_timeout(150)
        page.click('button[data-upg="speed"]')
        page.wait_for_timeout(150)
        check("buying upgrade works", page.evaluate("() => TrainGame.state.upgrades.speed >= 1"))

        # Paint can be applied
        page.click('.dock-btn[data-sheet="paint"]')
        page.wait_for_timeout(150)
        page.click('button[data-paint="ocean"]')
        page.wait_for_timeout(150)
        check("paint can be applied", page.evaluate("() => TrainGame.state.paint === 'ocean'"))
        page.click("#sheet-close")
        page.wait_for_timeout(150)

        # Fake ad x2 boost
        page.click("#btn-x2")
        page.wait_for_timeout(300)
        ad_visible = page.locator("#modal-ad.open").is_visible()
        page.wait_for_function("() => Date.now() < TrainGame.state.adBoostUntil", timeout=7000)
        check("x2 activates after fake ad", ad_visible and page.evaluate("() => Date.now() < TrainGame.state.adBoostUntil"))

        # Offline earnings popup & claim
        cash_pre_off = page.evaluate("() => TrainGame.state.cash")
        off_amt = page.evaluate("() => TrainGame.offline(600)")
        page.wait_for_timeout(200)
        off_vis = page.locator("#modal-offline.open").is_visible()
        page.click("#btn-offline-claim")
        page.wait_for_timeout(150)
        cash_post_off = page.evaluate("() => TrainGame.state.cash")
        check("offline earnings popup appears and credits cash", off_vis and off_amt > 0 and cash_post_off >= cash_pre_off + off_amt,
              f"off={off_amt}, {cash_pre_off} -> {cash_post_off}")

        # Settings modal opens + Sound Effects, Music toggle, Volume slider, Hooks & Visibility pause
        page.click("#btn-settings")
        page.wait_for_timeout(150)
        check("settings modal opens", page.locator("#modal-settings.open").is_visible())

        # Verify all 7 procedural SFX hooks exist
        hooks_ok = page.evaluate("""() => ['onWhistle','onChuff','onCash','onBuild','onClick','onPurchase','onLevelUp']
            .every(k => window.TrainAudioHooks && typeof window.TrainAudioHooks[k] === 'function')""")
        check("all 7 TrainAudioHooks implemented", hooks_ok)

        # Toggle Sound Effects Off -> On
        page.click("#btn-toggle-sound")
        page.wait_for_timeout(100)
        s_off = page.evaluate("() => ({ flag: TrainGame.state.settings.sound, txt: document.getElementById('btn-toggle-sound').textContent })")
        page.evaluate("() => TrainAudioHooks.onWhistle('steam')")
        page.wait_for_timeout(60)
        blocked_when_muted = page.evaluate("() => TrainGame.audio.activeVoices") == 0
        page.click("#btn-toggle-sound")
        page.wait_for_timeout(100)
        s_on = page.evaluate("() => ({ flag: TrainGame.state.settings.sound, txt: document.getElementById('btn-toggle-sound').textContent })")
        check("sound effects toggle works & gates SFX",
              (not s_off["flag"]) and s_off["txt"] == "Off" and blocked_when_muted and s_on["flag"] and s_on["txt"] == "On",
              f"off={s_off}, blocked={blocked_when_muted}, on={s_on}")

        # Toggle Background Music Off -> On
        page.click("#btn-toggle-music")
        page.wait_for_timeout(100)
        m_off = page.evaluate("() => ({ flag: TrainGame.state.settings.music, playing: TrainGame.audio.musicPlaying, txt: document.getElementById('btn-toggle-music').textContent })")
        page.click("#btn-toggle-music")
        page.wait_for_timeout(100)
        m_on = page.evaluate("() => ({ flag: TrainGame.state.settings.music, playing: TrainGame.audio.musicPlaying, txt: document.getElementById('btn-toggle-music').textContent })")
        check("music toggle stops and restarts loop",
              (not m_off["flag"]) and (not m_off["playing"]) and m_off["txt"] == "Off" and m_on["flag"] and m_on["playing"] and m_on["txt"] == "On",
              f"off={m_off}, on={m_on}")

        # Music volume slider
        page.evaluate("""() => {
            const sl = document.getElementById('input-music-vol');
            sl.value = '60';
            sl.dispatchEvent(new Event('input', { bubbles: true }));
        }""")
        page.wait_for_timeout(80)
        vol_info = page.evaluate("() => ({ v: TrainGame.state.settings.musicVolume, lbl: document.getElementById('music-vol-label').textContent })")
        check("music volume slider updates state and label",
              abs(vol_info["v"] - 0.6) < 0.01 and vol_info["lbl"] == "60%",
              f"vol={vol_info}")

        # Voice cap & tab visibility pause
        vis_paused = page.evaluate("""() => {
            Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' });
            document.dispatchEvent(new Event('visibilitychange'));
            const hiddenSnap = { paused: TrainGame.audio.pausedByVisibility, playing: TrainGame.audio.musicPlaying };
            Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'visible' });
            document.dispatchEvent(new Event('visibilitychange'));
            const visSnap = { paused: TrainGame.audio.pausedByVisibility, playing: TrainGame.audio.musicPlaying };
            return { hiddenSnap, visSnap };
        }""")
        check("audio pauses when tab is hidden",
              vis_paused["hiddenSnap"]["paused"] and (not vis_paused["hiddenSnap"]["playing"]) and (not vis_paused["visSnap"]["paused"]),
              f"vis={vis_paused}")

        # Haptics toggle
        page.click("#btn-toggle-haptics")
        page.wait_for_timeout(80)
        h_off = page.evaluate("() => ({ flag: TrainGame.state.settings.haptics, txt: document.getElementById('btn-toggle-haptics').textContent })")
        page.click("#btn-toggle-haptics")
        page.wait_for_timeout(80)
        h_on = page.evaluate("() => ({ flag: TrainGame.state.settings.haptics, txt: document.getElementById('btn-toggle-haptics').textContent })")
        check("haptics toggle works",
              (not h_off["flag"]) and h_off["txt"] == "Off" and h_on["flag"] and h_on["txt"] == "On",
              f"off={h_off}, on={h_on}")

        # Day/Night cycle toggle
        page.click("#btn-toggle-daynight")
        page.wait_for_timeout(80)
        dn_off = page.evaluate("() => ({ flag: TrainGame.state.settings.dayNight, txt: document.getElementById('btn-toggle-daynight').textContent, nf: TrainGame.atmosphere.nightFactor })")
        page.click("#btn-toggle-daynight")
        page.wait_for_timeout(80)
        dn_on = page.evaluate("() => ({ flag: TrainGame.state.settings.dayNight, txt: document.getElementById('btn-toggle-daynight').textContent, lamps: TrainGame.atmosphere.lampsCount })")
        check("day/night cycle toggle works",
              (not dn_off["flag"]) and dn_off["txt"] == "Off" and dn_on["flag"] and dn_on["txt"] == "On" and dn_on["lamps"] > 0,
              f"off={dn_off}, on={dn_on}")

        page.click("#btn-settings-close")
        page.wait_for_timeout(150)

        # World switch rebuilds rail loop & lazy-loads remaining 4 World 2 GLBs
        route_before = page.evaluate("() => TrainGame.r3d.routeLength")
        page.click('.dock-btn[data-sheet="map"]')
        page.wait_for_timeout(150)
        page.click('button[data-world="city"]')
        page.wait_for_function(
            "() => Object.values(TrainGame.r3d.models).filter(m => !m.isFallback && m.loaded).length === 17",
            timeout=10000,
        )
        after_world = page.evaluate("() => ({ world: TrainGame.state.world, len: TrainGame.r3d.routeLength, loadedGlbs: Object.values(TrainGame.r3d.models).filter(m => !m.isFallback && m.loaded).length })")
        check("world switch rebuilds rail loop & lazy-loads World 2 GLBs",
              after_world["world"] == "city" and after_world["len"] != route_before and after_world["loadedGlbs"] == 17,
              f"len {route_before:.1f} -> {after_world['len']:.1f}, glbs={after_world['loadedGlbs']}")

        # Empire Hub: Achievements, Daily Quests, Stats, and Prestige (Empire Rebirth)
        page.click("#btn-empire")
        page.wait_for_timeout(180)
        q_info = page.evaluate("() => ({ achCnt: TrainGame.progression.achievementsCount, quests: TrainGame.state.dailyQuests.quests.length, upgDone: TrainGame.state.dailyQuests.quests.some(q => q.id === 'dq_upg_1' && q.progress >= q.target) })")
        check("achievements catalog has 15-20 goals", 15 <= q_info["achCnt"] <= 20, f"count={q_info['achCnt']}")
        check("daily quests show 3 quests and track upgrade", q_info["quests"] == 3 and q_info["upgDone"], f"q={q_info}")

        # Claim the completed 'Buy 1 upgrade' daily quest
        gems_pre_q = page.evaluate("() => TrainGame.state.gems")
        page.click('button[data-quest="dq_upg_1"]')
        page.wait_for_timeout(150)
        q_claimed = page.evaluate("() => ({ gems: TrainGame.state.gems, claimed: TrainGame.state.dailyQuests.quests.find(q => q.id === 'dq_upg_1').claimed })")
        check("daily quest claim rewards gems and marks claimed", q_claimed["claimed"] and q_claimed["gems"] > gems_pre_q,
              f"gems {gems_pre_q} -> {q_claimed['gems']}")

        # Achievements unlocked from buying train/upgrade/city
        ach_unlocked = page.evaluate("() => Object.keys(TrainGame.state.achievements)")
        check("achievements auto-unlock and reward",
              "loco_2" in ach_unlocked and "upgrade_1" in ach_unlocked and "world_city" in ach_unlocked,
              f"unlocked={ach_unlocked}")

        # Stats tab renders key metrics
        page.click('button[data-etab="stats"]')
        page.wait_for_timeout(150)
        stats_txt = page.locator("#sheet-body").inner_text().upper()
        check("stats screen shows cash, deliveries, playtime, trains",
              all(k in stats_txt for k in ("TOTAL CASH EARNED", "DELIVERIES", "PLAYTIME", "TRAINS OWNED")),
              "stats rendered")

        # Rebirth tab: locked below milestone, works above milestone with confirm popup
        page.click('button[data-etab="rebirth"]')
        page.wait_for_timeout(120)
        page.evaluate("() => { TrainGame.state.runLifetimeCash = 50000; TrainGame.state.lifetimeCash = Math.max(TrainGame.state.lifetimeCash, 50000); }")
        page.click('button[data-etab="rebirth"]')
        page.wait_for_timeout(120)
        page.click("#btn-open-prestige")
        page.wait_for_timeout(150)
        prestige_modal_open = page.locator("#modal-prestige.open").is_visible()
        gems_before_rb = page.evaluate("() => TrainGame.state.gems")
        page.click("#btn-prestige-confirm")
        page.wait_for_timeout(250)
        rb_state = page.evaluate("() => ({ pts: TrainGame.state.prestige.points, rebirths: TrainGame.state.prestige.rebirths, cash: TrainGame.state.cash, locos: TrainGame.state.ownedLocos.length, world: TrainGame.state.world, gems: TrainGame.state.gems, ach: !!TrainGame.state.achievements.prestige_1 })")
        check("empire rebirth confirmation resets run and grants Empire Points",
              prestige_modal_open and rb_state["pts"] > 0 and rb_state["rebirths"] == 1
              and rb_state["cash"] == 120 and rb_state["locos"] == 1 and rb_state["world"] == "desert"
              and rb_state["gems"] >= gems_before_rb and rb_state["ach"],
              f"rb={rb_state}")
        page.click("#sheet-close")
        page.wait_for_timeout(150)

        # Drag pan, wheel zoom, pinch zoom, FPS meter
        t0 = page.evaluate("() => ({ x: TrainGame.r3d.camTarget.x, z: TrainGame.r3d.camTarget.z, zoom: TrainGame.r3d.camZoom })")
        page.mouse.move(210, 420)
        page.mouse.down()
        page.mouse.move(90, 310, steps=8)
        page.mouse.up()
        page.wait_for_timeout(300)
        t1 = page.evaluate("() => ({ x: TrainGame.r3d.camTarget.x, z: TrainGame.r3d.camTarget.z })")
        moved = abs(t1["x"] - t0["x"]) + abs(t1["z"] - t0["z"])
        check("drag pans camera", moved > 1.0, f"delta={moved:.2f}")

        page.mouse.move(210, 420)
        page.mouse.wheel(0, 360)
        page.wait_for_timeout(350)
        z_wheel = page.evaluate("() => TrainGame.r3d.camZoom")
        check("wheel zoom works", abs(z_wheel - t0["zoom"]) > 0.03, f"{t0['zoom']:.3f} -> {z_wheel:.3f}")

        page.evaluate(
            """() => {
                const c = document.getElementById('game-canvas');
                const mk = (id, x, y) => new Touch({ identifier: id, target: c, clientX: x, clientY: y, pageX: x, pageY: y });
                c.dispatchEvent(new TouchEvent('touchstart', { bubbles: true, touches: [mk(1, 150, 420), mk(2, 270, 420)] }));
                c.dispatchEvent(new TouchEvent('touchmove', { bubbles: true, touches: [mk(1, 90, 420), mk(2, 330, 420)] }));
                c.dispatchEvent(new TouchEvent('touchend', { bubbles: true, touches: [] }));
            }"""
        )
        page.wait_for_timeout(400)
        z_pinch = page.evaluate("() => TrainGame.r3d.camZoom")
        check("pinch zoom works", abs(z_pinch - z_wheel) > 0.03, f"{z_wheel:.3f} -> {z_pinch:.3f}")

        page.wait_for_function("() => TrainGame.r3d.fps > 0", timeout=5000)
        fps_val = page.evaluate("() => TrainGame.r3d.fps")
        check("FPS meter runs", fps_val > 0, f"fps={fps_val}")

        # Device pixel ratio caps per quality tier & render pause on hidden tab
        dpr_caps = page.evaluate("""() => {
            const orig = window.devicePixelRatio;
            Object.defineProperty(window, 'devicePixelRatio', { configurable: true, value: 3 });
            const out = {};
            for (const t of [0, 1, 2]) {
                TrainGame.r3d.setQuality(t);
                out[t] = TrainGame.r3d.pixelRatio;
            }
            Object.defineProperty(window, 'devicePixelRatio', { configurable: true, value: orig });
            TrainGame.r3d.setQuality(1);
            return out;
        }""")
        check("devicePixelRatio capped per quality tier (1.0 / 1.5 / 2.0)",
              dpr_caps["0"] == 1 and dpr_caps["1"] == 1.5 and dpr_caps["2"] == 2,
              f"caps={dpr_caps}")

        paused_render = page.evaluate("""() => new Promise(res => {
            Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
            const before = TrainGame.r3d.renderFrameCount;
            setTimeout(() => {
                const after = TrainGame.r3d.renderFrameCount;
                Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
                res({ before, after });
            }, 350);
        })""")
        check("render loop pauses when tab is hidden",
              paused_render["after"] == paused_render["before"],
              f"frames={paused_render}")

        # 360x640 compact viewport overlap check + update toast check
        page.set_viewport_size({"width": 360, "height": 640})
        page.wait_for_timeout(200)
        layout_ok = page.evaluate("""() => {
            const top = document.getElementById('hud-top').getBoundingClientRect();
            const sub = document.getElementById('hud-sub').getBoundingClientRect();
            const dock = document.getElementById('dock').getBoundingClientRect();
            return { gapTopSub: sub.top - top.bottom, gapSubDock: dock.top - sub.bottom, dockFits: dock.right <= 360 && dock.bottom <= 640 };
        }""")
        check("360x640 HUD and dock have no overlap",
              layout_ok["gapTopSub"] >= 0 and layout_ok["gapSubDock"] > 200 and layout_ok["dockFits"],
              f"layout={layout_ok}")
        page.set_viewport_size({"width": 420, "height": 860})
        page.wait_for_timeout(150)

        upd_vis = page.evaluate("""() => {
            TrainGame.showUpdateToast();
            const el = document.getElementById('update-toast');
            const ok = el.classList.contains('show') && el.textContent.toLowerCase().includes('new version');
            el.classList.remove('show');
            return ok;
        }""")
        check("SW update toast displays cleanly", upd_vis)

        # Save & reload persistence (cash and story state)
        saved_cash = page.evaluate("() => { TrainGame.r3d.save(); return Math.floor(TrainGame.state.cash); }")
        # Wait for SW to be fully ready & cache populated BEFORE going offline later
        sw_cached = page.evaluate(
            """async () => {
                if (!('serviceWorker' in navigator)) return false;
                const reg = await navigator.serviceWorker.ready;
                if (!reg || !reg.active) return false;
                const keys = await caches.keys();
                if (!keys.includes('railbaron-v3')) return false;
                const cache = await caches.open('railbaron-v3');
                const entries = await cache.keys();
                return entries.length >= 16;
            }"""
        )
        check("service worker railbaron-v3 cache populated", sw_cached)

        page.reload(wait_until="domcontentloaded", timeout=25000)
        page.wait_for_function(
            "() => window.TrainGame && getComputedStyle(document.getElementById('loading-screen')).display === 'none'",
            timeout=25000,
        )
        reloaded = page.evaluate("() => ({ cash: Math.floor(TrainGame.state.cash), ch1: !!TrainGame.state.storySeen[1], ch2: !!TrainGame.state.storySeen[2], tut: !!TrainGame.state.tutorialSeen, tutVis: document.getElementById('tutorial-hint').classList.contains('open') })")
        check("cash and story state survive reload",
              reloaded["cash"] >= saved_cash and reloaded["ch1"] and reloaded["ch2"],
              f"saved={saved_cash}, reloaded={reloaded}")
        check("tutorial does not replay after reload",
              reloaded["tut"] and (not reloaded["tutVis"]),
              f"tut={reloaded}")

        # Offline boot from service worker cache
        context.set_offline(True)
        page.reload(wait_until="domcontentloaded", timeout=25000)
        page.wait_for_function(
            """() => window.THREE && window.TrainGame && window.TrainGame.r3d
                && getComputedStyle(document.getElementById('loading-screen')).display === 'none'""",
            timeout=25000,
        )
        off_info = page.evaluate("() => ({ total: Object.keys(TrainGame.r3d.models).length, glbs: Object.values(TrainGame.r3d.models).filter(m => !m.isFallback && m.loaded).length })")
        check("game boots offline from service worker cache",
              off_info["total"] == 21 and off_info["glbs"] >= 13, f"offline={off_info}")
        context.set_offline(False)

        # WebGL unavailable fallback error screen check
        gl_page = browser.new_page(viewport={"width": 360, "height": 640})
        gl_errs = []
        gl_page.on("pageerror", lambda err: gl_errs.append(str(err)))
        gl_page.add_init_script("HTMLCanvasElement.prototype.getContext = function() { return null; };")
        gl_page.goto(URL, wait_until="load", timeout=20000)
        gl_page.wait_for_selector("#webgl-error.open", state="visible", timeout=5000)
        gl_ok = gl_page.evaluate("""() => ({
            errOpen: document.getElementById('webgl-error').classList.contains('open'),
            loadHidden: getComputedStyle(document.getElementById('loading-screen')).display === 'none',
            webglFlag: !!(window.TrainGame && window.TrainGame.webglError)
        })""")
        gl_page.close()
        check("WebGL unavailable shows friendly error screen",
              gl_ok["errOpen"] and gl_ok["loadHidden"] and gl_ok["webglFlag"] and len(gl_errs) == 0,
              f"gl={gl_ok}, errs={gl_errs}")

        # Backwards-compatible v1 -> v2 save migration check (load via same-origin static page so beforeunload doesn't overwrite)
        mig_page = context.new_page()
        mig_page.on("pageerror", lambda err: page_errors.append(str(err)))
        mig_page.goto(URL + "manifest.json", wait_until="domcontentloaded", timeout=15000)
        mig_page.evaluate("""() => {
            const legacyV1 = {
                version: 1,
                cash: 7777,
                lifetimeCash: 12345,
                world: 'desert',
                ownedLocos: ['steam', 'diesel'],
                activeLoco: 'diesel',
                wagons: { flat: 2, box: 1, tank: 0 },
                upgrades: { speed: 2, capacity: 1, income: 0 },
                storySeen: { 1: true },
                daily: { day: 3, lastClaimDate: '2026-12-19' },
                settings: { sound: false, quality: 1 },
                stats: { deliveries: 14 },
                lastSave: Date.now()
            };
            localStorage.setItem('railbaron_save_v1', JSON.stringify(legacyV1));
        }""")
        mig_page.goto(URL, wait_until="domcontentloaded", timeout=25000)
        mig_page.wait_for_function(
            "() => window.TrainGame && getComputedStyle(document.getElementById('loading-screen')).display === 'none'",
            timeout=25000,
        )
        mig = mig_page.evaluate("""() => ({
            ver: TrainGame.state.version,
            cash: TrainGame.state.cash,
            locos: TrainGame.state.ownedLocos,
            deliv: TrainGame.state.stats.deliveries,
            playtime: typeof TrainGame.state.stats.playtimeSec,
            gems: TrainGame.state.gems,
            pts: TrainGame.state.prestige.points,
            music: TrainGame.state.settings.music,
            haptics: TrainGame.state.settings.haptics,
            sound: TrainGame.state.settings.sound,
            quests: TrainGame.state.dailyQuests.quests.length
        })""")
        mig_page.close()
        check("v1 save migrates cleanly to v2 preserving old progress",
              mig["ver"] == 2 and mig["cash"] >= 7777 and mig["locos"] == ["steam", "diesel"]
              and mig["deliv"] >= 14 and mig["playtime"] == "number" and mig["gems"] >= 0
              and mig["pts"] == 0 and mig["music"] is True and mig["haptics"] is True
              and mig["sound"] is False and mig["quests"] == 3,
              f"mig={mig}")

        # Optional screenshot directory via env var (keeps project workspace clean)
        import os
        shot_dir = os.environ.get("RAILBARON_SHOT_DIR")
        if shot_dir:
            sd = Path(shot_dir)
            sd.mkdir(parents=True, exist_ok=True)
            # Clear modal if any, capture city + desert close-ups
            page.evaluate("() => { document.querySelectorAll('.modal-wrap.open').forEach(m => m.classList.remove('open')); }")
            page.evaluate("() => { TrainGame.r3d.switchWorld('desert'); TrainGame.r3d.setFollow(true); }")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(sd / "desert_follow.png"))
            page.evaluate("() => { TrainGame.r3d.setFollow(false); TrainGame.r3d.switchWorld('city'); }")
            page.wait_for_timeout(1000)
            page.screenshot(path=str(sd / "city_overview.png"))

        browser.close()

    check("no page errors", len(page_errors) == 0, "; ".join(page_errors))
    check("no unexpected console errors", len(console_errors) == 0, "; ".join(console_errors))


def main() -> int:
    httpd = start_server()
    try:
        run_static_checks()
        run_browser_checks()
    finally:
        httpd.shutdown()
    print(f"\nSUMMARY: {passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
