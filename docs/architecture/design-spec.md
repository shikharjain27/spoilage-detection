# Task: Build "SELL-FIRST" — a premium-motion landing page + a simple vendor dashboard

This file supersedes the earlier `DASHBOARD_SPEC.md`. It keeps that spec's pages
and behaviour, and restyles everything in a premium, motion-rich visual language:
GSAP + ScrollTrigger scrubbed timelines, Lenis smooth scroll, elastic springs,
a real-time Three.js hero object, giant "wheel" carousels, a pinned scroll story
on a cream panel with a curved top edge, rainbow type, and chunky pill buttons.

## 0. Read this first

**Product.** A banana storage monitor for small vegetable vendors/traders. It
watches each batch (photo, weight, room conditions), predicts **days left**, ranks
batches, and tells the vendor **which one to sell first**.

**Two audiences, two levels of motion.**
1. **Landing page (`/`)**: the showpiece for judges and first-time visitors. Gets
   the full cinematic treatment (sections 5 to 8).
2. **Dashboard (`/app.html`)**: used daily by a non-technical vendor, often on a
   cheap phone. Same colours, fonts, pills, cards and springs, but **no
   scroll-jacking, no pinned sections, no smooth-scroll library**. Calm, fast,
   readable (section 9).

**Do not reuse any third-party brand or assets.** The brand here is `SELL-FIRST`
(keep it in a single `BRAND` constant so it can be renamed). All artwork is
produced for this project (section 3).

**Everything below is exact unless marked "freedom".**

---

## 1. Libraries (load in this order)

| Library | URL | Notes |
|---|---|---|
| GSAP 3.12.5 | https://cdn.jsdelivr.net/npm/gsap@3.12.5/dist/gsap.min.js | global `gsap`. Loaded on every page |
| ScrollTrigger 3.12.5 | https://cdn.jsdelivr.net/npm/gsap@3.12.5/dist/ScrollTrigger.min.js | landing page only. `gsap.registerPlugin(ScrollTrigger)` |
| Lenis 1.1.13 | https://cdn.jsdelivr.net/npm/lenis@1.1.13/dist/lenis.min.js | landing page only, non-touch only. UMD global `Lenis`; drive it manually from the GSAP ticker |
| Three.js 0.160.0 | https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js | ES module via import map (`three`, and `three/addons/` → `https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/`) |
| RoomEnvironment | three/addons/environments/RoomEnvironment.js | PMREM environment map |

Load Three only on the landing page and the Simulation Lab (lazy `import()` there).
The landing script is a `type="module"` script; GSAP/ScrollTrigger/Lenis are
plain globals loaded before it.

## 2. Fonts

| Role | Family | Weight | Source |
|---|---|---|---|
| All UI, headlines, intro letters | Inter Tight | 300 (display), 400 (UI), 500 | Google Fonts `https://fonts.googleapis.com/css2?family=Inter+Tight:wght@300;400;500` |
| Wordmark "SELL-FIRST" | Baloo 2 | 800 | `https://fonts.googleapis.com/css2?family=Baloo+2:wght@800` |

`font-display:swap`. The landing intro starts only after `document.fonts.ready`.
For Hindi and Kannada UI text add `Noto Sans Devanagari` and `Noto Sans Kannada`
as fallbacks in the font stack.

## 3. Assets

- **Stage art sheets (landing hero panels).** Four transparent PNGs,
  `/assets/art/stage-0.png` to `stage-3.png`, each 2048×1365 (3:2) with the
  **middle 24 % transparent**: a left cluster and a right cluster. The page
  shows the left half and right half as two separate panels (CSS
  `background-position` crops of the same file, never slice the file).
  Flat, friendly illustration style, thick soft shapes, no text.

  | Stage | Left cluster | Right cluster |
  |---|---|---|
  | 0 Fresh | broad green banana leaves, a small green banana hand, a sprout | cream cloud, smiling pale sun, sage hill, tiny flowers |
  | 1 Ripe | yellow banana bunch on a stalk, leaves | smiling orange sun, white cloud, sky-blue hill |
  | 2 Overripe | spotted bananas, a few tiny fruit flies, peach leaves | low orange sun, striped cloud, terracotta hill |
  | 3 Spoiling | dark brown bananas, wilted leaves | grey-lilac cloud, crescent moon, brown hill |

  **Fallback if raster art can't be generated:** build each half as an inline SVG
  composition from the same shapes (circles, ellipses, leaf paths, rounded hills).
  Keep the same `.art` containers so swapping to PNG later is a one-line change.
- **Dashboard photos.** Batch photos come from `/assets/dataset/...` (day-indexed
  banana images used for the recorded run and simulation) or from the backend.
  Never hot-link external images.
- No external image URLs anywhere. Everything self-contained or in `/assets`.

## 4. Tokens

- Root: ink `#1E2A3A`, cream `#F7FAFF`, gutter `--gut: clamp(16px, 2.1vw, 40px)`.
- Rainbow palette: `--c1 #FD855C`, `--c2 #5B93BA`, `--c3 #E0607A`,
  `--c4 #F4B6CF`, `--c5 #82C4EC`, `--c6 #F6D867`.
- **Ripeness-stage tokens**, set by `body[data-stage="0…3"]` (the equivalent of
  "flavour" tokens):

| data-stage | Stage name | --hero (page tint) | --deep (card band, icons) | Pill colour | Pill shadow |
|---|---|---|---|---|---|
| 0 | Fresh | #DCEBC0 | #3F7D32 | #2F6B2A | #17361A |
| 1 | Ripe | #FBE3A0 | #A96B00 | #1E2A3A | #0E1622 |
| 2 | Overripe | #FBD3B8 | #D4572B | #D4572B | #1E2A3A |
| 3 | Spoiling | #D9B49A | #8A5A44 | #6B4330 | #1E2A3A |

- **Status tokens** (dashboard chips; always colour + icon + word):
  Sell today `#D32F2F` (warning icon), Sell soon `#F9A825` (clock icon),
  Fine `#2E7D32` (check icon). Thresholds as constants:
  <= 2 days = Sell today, 2 to 4 = Sell soon, > 4 = Fine.
- Body: Inter Tight, ink on cream, antialiased, `overflow-x:hidden`.
  Landing starts with body class `locked` (`overflow:hidden`) until the hero
  entrance ends. `history.scrollRestoration='manual'`, `scrollTo(0,0)` on load.
- Dark mode on dashboard pages via `prefers-color-scheme`, same token names.

## 5. Routes

| Route | Page |
|---|---|
| `/` (`index.html`) | Landing (cinematic) |
| `/app.html#/` | Dashboard Home |
| `/app.html#/batch/:id` | Batch detail |
| `/app.html#/batches` | Batches (manage) |
| `/app.html#/alerts` | Alerts |
| `/app.html#/sim` | Simulation Lab (demo mode only) |

Hash routing, no framework required (plain ES modules). Shared files:
`shared/tokens.css`, `shared/motion.js` (spring helpers), `shared/i18n.js`,
`shared/api.js`, `shared/mock.js`.

---

## 6. Landing page: layout (measurements at 1440×900)

### 6.1 Intro overlay `#intro`
- Fixed, z-index 9, cream, flex-centred, overflow hidden.
- Centre text `.rainbow.rainbowDebut`, three lines **"KNOW" / "WHAT TO" /
  "SELL FIRST"** (uppercase), Inter Tight 300,
  `font-size: clamp(58px, 11.6vw, 224px)`, `line-height:.9`,
  `letter-spacing:-.035em`, each line `display:block; white-space:nowrap`.
  Every character is a `span.lettre` (spaces become non-breaking), `inline-block`,
  `transform:scale(.8)`, initially cream-coloured (invisible).
- Side tags `.sideTags`: **"STORE"** (left) and **"SMARTER"** (right), flex row
  `space-between`, absolutely placed at `top:54%`, width `100% − 2×gutter`;
  `font-size: clamp(14px,1.3vw,25px)`, weight 400, uppercase,
  `letter-spacing:.02em`, `padding:0 6vw`, start `visibility:hidden; opacity:0;
  translateY(100%)`.
- Sparkles `.innerEtoiles`: 12 absolute items, `width: clamp(16px,1.6vw,30px)`,
  opacity 0. Indices 0, 3, 6, 9 are four-point stars (SVG path
  `M20 0 C22 14 26 18 40 20 C26 22 22 26 20 40 C18 26 14 22 0 20 C14 18 18 14 20 0Z`,
  viewBox 0 0 40 40, fill ink); the rest are outline bubbles (circle r 18, ink
  stroke 2.4, no fill).

### 6.2 Wipe layer `#wipe`
Fixed full-screen, z-index 10, pointer-events none, holds the 11 flood circles.

### 6.3 Header `.header`
Fixed, z-index 8, pointer-events none (children re-enable). Starts `yPercent:-100`.
- Left: wordmark link "SELL-FIRST", Baloo 2 800,
  `font-size: clamp(30px,3.1vw,60px)`, ink, `left: gutter`,
  `top: clamp(22px,2.4vw,46px)`.
- Right: `right: gutter; top: gutter`, row with 10 px gap of two white pills:
  **"How it works"** (→ `#story`) and **"Open dashboard"** (→ `/app.html`, ink
  background, white text). `border-radius:2em`, `height: clamp(44px,3.3vw,63px)`,
  `padding:0 1.25em`, `font-size: clamp(15px,1.1vw,21px)`, weight 400, hover lifts
  2 px with `transition: transform .3s cubic-bezier(.65,0,.09,1.38)`.

### 6.4 Hero `.homeFond` > `.part1`
- `.homeFond`: background `var(--hero)` with
  `transition: background-color .3s .3s`, `overflow:clip`, holds both sections.
- `.part1`: `height:400vh` (a 300 vh scroll scene).
- **Wheel `.wheel`**: `position:fixed; top:0; left: calc(50% − 320vw);
  width:640vw; height:640vw; border-radius:50%`, z-index 1. Holds 8 `.step`
  children (absolute, inset 0), step i rotated `rotate(45i deg)`, showing stage
  `i % 4`. Each step has `.stepChild` (absolute, `top:0; left:50%;
  translateX(-50%)`, `100vw × 100vh`, flex row of two halves `.half.g` and
  `.half.d`, each `flex:0 0 50%`, full height). `.half.g` origin `0 100%`,
  `.half.d` origin `100% 100%`. Inside each half is `.art` (absolute, inset 0,
  the stage art as `background-image`, `no-repeat`,
  `background-size: max(100vw, 150vh) auto`; left half `0 100%`, right half
  `100% 100%`). For step 0 only, each `.art` is wrapped in `.introG` / `.introD`
  used by the entrance. Only the step at the top of the wheel is visible;
  rotating −45° swings the next stage's panels in from the right in a big arc.
- Idle loop on the active step (`.step.playing`, desktop non-touch):
  left art `swayG` 4.2 s ease-in-out infinite, right art `swayD` 4.6 s; keyframes
  0/100 % `rotate(0) scale(1)`, 50 % `rotate(±1.6deg) scale(1.015)` (left +,
  right −), pivoting on the bottom outer corner.
- **3D holder `.mainCanvas`**: `position:fixed; left:50%; bottom:0; height:100%`,
  flex-centred, z-index 3, pointer-events none, GSAP `xPercent:-50`. Contains the
  square WebGL canvas and an absolute full-size SVG `.bulles` for ping circles
  (no fill, ink stroke 1.6, start opacity 0).
- **Slider navigation `.sliderNav`**: fixed inset 0, z-index 4, pointer-events none.
  - `.arrows`: `right: gutter; top: calc(gutter + clamp(70px,6.6vw,120px))`,
    flex column, gap `clamp(12px,1.1vw,20px)`: `.heroNext` (→) above `.heroPrev`
    (←). Each `.btnRond` is a white circle `clamp(55px,4.96vw,95px)`, icon at
    30 % width, 24×24 stroke arrow (stroke #1E2A3A, width 2.2, round caps; next
    `M4 12h15M13 6l6 6-6 6`, prev `M20 12H5M11 6l-6 6 6 6`). Hover `scale(1.08)`,
    `transform .35s cubic-bezier(.65,0,.09,1.38)`. Starts `xPercent:140`.
  - `.pillWrap`: absolute, `left:50%; bottom: clamp(20px,3.3vh,30px)`,
    `xPercent:-50`, starts `yPercent:260`. Holds `a.btnOmbre` → `#story`:
    `font-size: clamp(17px,1.62vw,31px)`, `line-height:2.4`, nowrap. Inner span:
    stage pill colour, white text, `border:1px solid #0e1622`, `border-radius:2em`,
    `padding:0 1.3em`. A drop "shadow" is an `::after` pill in `var(--sh)`
    offset `translateY(.15em)` behind it (z-index −1); hover pushes the face
    down `.15em` (`transition: transform .1s`). Text starts "Fresh".

### 6.5 Story `.sectionCercle#story`
- `height:100vh; overflow:hidden; position:relative`.
- Cream panel: `::before` absolute, `top: calc(6vw + 30px)`, full width,
  height `calc(100% − 6vw − 30px)`, cream.
- **Arc `.arc`**: SVG at `top:30px`, full width, `height: calc(6vw + 1px)`,
  viewBox `0 0 1440 87`, `preserveAspectRatio="none"`, path
  `M0 87 C 360 -29 1080 -29 1440 87 Z` filled cream. `transform-origin: 0 100%`,
  starts `scaleY(0)`.
- **Ring `.ring`**: absolute, `top:0; left: calc(50% − 320vw)`,
  `640vw × 640vw`, `border-radius:50%`. Six `.cercle` children (absolute, inset 0)
  rotated 0°, 25°, 50°, 75°, 100°, 130°. Each holds one `.etape`: absolute,
  `top:0; left:50%; translateX(-50%)`, `100vw × 100vh`, flex-centred.
  1. `.etapeText` (padding-bottom 22vh): `<h2>` **"Which batch?<br>Sell it first. How do we know?"**
     uppercase, Inter Tight 300, `font-size: clamp(32px,5.62vw,108px)`,
     `line-height:.98`, `letter-spacing:-.02em`, centred; then `<p>`
     **"(no guessing, just photos, weight and air)"**, `margin-top:44px`,
     `font-size: clamp(16px,1.45vw,28px)`, weight 300.
  2.–5. `.etapeBenefice` (padding-bottom 16vh), each with a card `.data`: width
     `max(336px, 23vw)`, centred text. Top band `.haut`: background `var(--deep)`,
     white, uppercase, weight 300, `font-size: clamp(18px,1.62vw,31px)`,
     `line-height:2.8`, `border-radius:.75em`, `transition: background-color .3s`.
     Body `.bas`: white, `aspect-ratio:.95`, `border-radius:.9em`,
     `margin-top:4px`, relative; paragraph `padding: 24px 13% 0`,
     `font-size: clamp(15px,1.15vw,22px)`, `line-height:1.3`, weight 400; icon SVG
     absolute at `left:50%; top:60%`, centred, size `min(12vw, 200px)`, viewBox
     0 0 200 200, drawn in `var(--deep)`.

| # | Band text | Body text | Icon (viewBox 200) | Icon loop (only while in view) |
|---|---|---|---|---|
| 1 | Sees every batch | A camera checks how ripe each batch is, every few hours. | camera body (rounded rect 36,64,128×88, rx 16, filled), lens (circle 100,108 r 26, white fill, inner circle r 12 in deep), top bump `M76 64 l8 -14 h32 l8 14` | lens inner circle `blink` 3 s infinite (scaleY 1 → .15 → 1 at 90 %) |
| 2 | Weighs the loss | Bananas lose weight as they ripen. We track it quietly. | scale: stroked arc dish `M44 120 a56 56 0 0 1 112 0`, base rect (60,128,80×22, rx 8, filled), needle `M100 120 L124 84` stroke 6 round | needle `wig` 3 s infinite (rotate −12° ↔ 12°, pivot at 100,120) |
| 3 | Reads the room | Temperature, humidity and air quality in one glance. | thermometer: stroked rounded stem (86,30,28×100, rx 14) + filled bulb circle (100,146 r 24) + filled inner stem (94,70,12×64) ; two droplets `M150 70 c-10 14 -10 26 0 26 s10 -12 0 -26z` and `M162 104 c-7 10 -7 18 0 18 s7 -8 0 -18z` filled | droplets `bob` 2.4 s infinite, delays 0 / .4 s (50 %: translateY(−8 %)) |
| 4 | Ranks by days left | One answer: sell this batch first. | three vertical bars (x 52, 92, 132; width 28; heights 64, 100, 140; rx 8; bottom aligned at y 160), the tallest in deep, the others at 55 % opacity, a white check on the tallest `M138 90 l10 10 20-24` stroke 6 | bars `rise` 2.6 s infinite staggered .2 s (scaleY .85 ↔ 1, origin bottom) |

  6. `.etapeSpe` (column, `padding-bottom:42vh`): rainbow word **"SELL IT" / "FIRST."**
     Inter Tight 300, `font-size: clamp(54px,10.4vw,200px)`, line-height .9,
     centred, each character coloured in the repeating order c1…c6; plus
     `.allBulles`, an SVG (viewBox 0 0 1400 600, `preserveAspectRatio="none"`)
     placed `left:1vw; top:52%; width:98vw; height:60vh`, starting
     `translate(20%, −50%)`, holding 12 outline circles (no fill, ink stroke 1.5)
     at (cx, cy, r): (120,140,22) (260,420,10) (400,90,14) (540,500,26)
     (700,200,9) (860,460,18) (980,110,12) (1120,380,24) (1260,180,10)
     (1330,520,16) (620,330,7) (200,300,13).

---

## 7. The 3D banana hand (Three.js, built in code, no model file)

Renderer and camera:
- Canvas square, side `size = W ≥ 650 ? clamp(650, 900, W/2) : 0.9·W`;
  `margin = (H − size)/2`.
- `WebGLRenderer({antialias:true, alpha:true})`, pixel ratio `min(devicePixelRatio, 2)`,
  `ACESFilmicToneMapping`, exposure 1, `outputColorSpace = SRGBColorSpace`.
- `PerspectiveCamera(40, 1, 1, 200)`, `z = 84` (70 below 650 px wide, `y = 0.6`).
- `PMREMGenerator.fromScene(new RoomEnvironment(), 0.04).texture` as
  `scene.environment`; `AmbientLight(0xffffff, 0.45)`;
  `DirectionalLight(0xffffff, 0.6)` at (−30, 40, 60).
- Hierarchy: `scene → group (scroll + entrance rotation) → groupMouse (mouse
  follow) → hand (stage spin)`. Render every GSAP tick.

**Geometry (a hand of 4 bananas on a shared crown):**
- Each finger: a `CatmullRomCurve3` crescent in the XY plane, length about 28
  units, through 5 points (curving upward, radius of curvature about 22). The
  four fingers have lengths 28, 30, 30, 27, are offset in Z by −3.2, −1.1, 1.1,
  3.2, and fanned about the Y axis by −9°, −3°, 3°, 9°.
- `TubeGeometry(curve, 64, 2.4, 5, false)`: **5 radial segments** give the five
  ridges of a real banana. Taper each ring along the tube: for ring parameter
  `t` in 0..1, scale the ring's offset from its curve point by
  `0.45 + 0.55 · sin(π·t)^0.7` (thin at the stalk and tip, full in the middle).
- Tip: small dark sphere (r 0.7, `#2B2118`) at `t = 1`.
- Stalk per finger: `CylinderGeometry(0.9, 1.1, 5, 12)` continuing the start
  tangent. Crown: `CylinderGeometry(2.6, 3.0, 3.5, 16)` joining the four
  stalks.
- Whole hand tilted `rotation.z = −0.35`, scale 0.85.

**Ripeness `r` in [0, 3] (one scalar drives everything; implementation freedom
in how):**

| r | Skin base | Speckle | Stalk/crown |
|---|---|---|---|
| 0 (Fresh) | `#86B53C` green | none | `#7FA23A` |
| 1 (Ripe) | `#F3C93A` yellow | none | `#7A8B3A` |
| 2 (Overripe) | `#E9B52C` | about 28 % coverage of small brown dots | `#7A7A2E` |
| 3 (Spoiling) | `#5A3A24` dark brown | about 70 % coverage plus mottled blotches | `#4A3A20` |

Interpolate continuously between the rows. Suggested approach: a 512×512 canvas
speckle texture of about 420 dots (radius 1 to 5 px, `#3B2616`) plus about 40
blotches (radius 8 to 18 px, alpha .5), where each dot's alpha-channel value is a
random "appearance threshold" in 0..1; a `uRipe` uniform (via `onBeforeCompile`
on a `MeshStandardMaterial`, roughness .5, envMapIntensity 1) shows a dot when
its threshold is below `smoothstep(1.2, 3.0, uRipe)`, and mixes the base colour
toward brown by `smoothstep(2.3, 3.0, uRipe) · 0.85`. Tween ripeness with GSAP on
a plain object `{r:0}` and push the uniform every tick.

Stage to ripeness: Fresh 0, Ripe 1, Overripe 2, Spoiling 3.

---

## 8. Landing motion: exact timings

### 8.1 Load intro (after fonts are ready)

| t (s) | What | Values |
|---|---|---|
| 0.80 + 0.07·i | letter i appears (19 letters) | `scale .8 → 1`, 0.6 s, `elastic.out(2, 0.5)`, stagger .07; at the same moment that letter runs the rainbow: colour class changes every 70 ms orange → steel blue → raspberry → pink → sky → yellow → ink (7 steps, ends ink) |
| 1.70 | "STORE" / "SMARTER" tags | `autoAlpha 0 → 1, y 100% → 0`, 1 s, `elastic.out(0.8, 0.35)`, stagger .1 |
| 2.00 + 0.1·k | sparkle k (12) | from a random point (x 10–90 %, y 10–90 %), from `y + 200px`, random rotation ±360°, scale .5 → (1 − random·0.4), opacity 0 → 1, 1.5 s, `elastic.out(0.8, 0.35)` |
| 3.40 | flood wipe | 11 circles in `var(--hero)` (centred on their point, diameter = viewport diagonal × s) at (x, y, s) in viewport fractions: (.5,1.05,1.1) (.15,1,.55) (.85,1.02,.6) (.32,.78,.45) (.7,.8,.5) (.05,.6,.4) (.95,.55,.42) (.5,.5,.9) (.25,.3,.5) (.78,.25,.55) (.5,.05,.7); each `scale 0 → 1`, .55 s, `power3.out`, stagger .035 s |
| 4.30 | hand-off | intro hidden, hero entrance starts, wipe layer fades out .25 s and is removed |

### 8.2 Hero entrance (relative to the hand-off)

| Delay | Element | Animation |
|---|---|---|
| 0.3 | `group.rotation` | from (x .3π, y 2π, z .2π) to 0, 1.1 s, `power2.out` |
| 0.3 | `.mainCanvas` | `y: H → 0`, 1.1 s, `elastic.out(1, 0.75)`; on complete: unlock scroll (remove `locked`, `lenis.start()`) and arm autoplay |
| 0.8 | `.introG`, `.introD` | from `x −100% / +100%`, `rotation −40° / +40°` to 0, 1.2 s, `elastic.out(0.8, 0.75)`, stagger .1; step-0 idle sway begins (desktop, non-touch) |
| 1.1 | `.header` | `yPercent −100 → 0`, .6 s, `elastic.out(1.1, 0.75)` |
| 1.1 | `.arrows` | `xPercent 140 → 0`, .6 s, `elastic.out(1.1, 0.75)` |
| 1.1 | `.pillWrap` | `yPercent 260 → 0`, .6 s, `elastic.out(1.1, 0.75)` |

### 8.3 Mouse follow (non-touch)
On `mousemove`, `gsap.quickTo` (0.6 s, `power3`) on `groupMouse`:
`x = 2(mx/W − .5)`, `y = −4(my/H − .5)`, `rotation.y = (mx/W − .5)/2`,
`rotation.x = (my/H − .5)·π/12`, `rotation.z = (mx/W − .5)/10`.

### 8.4 Stage change `updateStage(dir)` (arrows ±1, autoplay +1)
Lock clicks for 1 s. `currentStage = (currentStage + dir) mod 4`.
- Pill: replace its text with the stage name (an invisible copy for width plus a
  visible absolutely centred copy), set the new colour, then `gsap.from` the
  span's old pixel width and old background colour, .5 s `power4.inOut`; the
  visible label fades in `autoAlpha 0 → 1`, .2 s, delay .2, `power2.in`.
- `body.dataset.stage = i`: page background changes after .3 s over .3 s; card
  bands and icons recolour.
- Banana hand: `rotation.y` 0 → 0.6π·dir (.3 s `power2.in`) then → 2π·dir
  (1.3 s `elastic.out(0.34, 0.26)`), reset to 0 on complete; `position.x`
  0 → −3·dir and back (.5 s yoyo, `power1.inOut`); **ripeness `r` tweens to the
  new stage value over 1.3 s `power2.inOut`**.
- Wheel: `rotationHome −= 45·dir`; kill the old step's fly-off tweens;
  `currentStep += dir`; move the idle sway to the new step; rebuild the scroll
  fly-off for the new step (8.6); wheel timeline → `rotationHome + 30·dir`
  (.4 s `power2.in`) then → `rotationHome` (1.2 s `elastic.out(0.34, 0.26)`).

### 8.5 Autoplay
After the entrance, wait 2 s, then `updateStage(+1)`, then wait 1.6 s (settle) +
2 s, and repeat (a new stage about every 3.6 s: Fresh → Ripe → Overripe →
Spoiling → Fresh…). An arrow click restarts the wait. Skip (and re-arm) while the
tab is hidden, while a switch is running, or once `scrollY > 15 %` of the
viewport height. Off for reduced motion.

### 8.6 Scroll part 1: the tumble (desktop > 600 px)
One timeline, `ScrollTrigger{trigger:.part1, start:'top top', end:'bottom bottom',
scrub:true}`, default ease `power1.inOut`, all at position 0:
- `group.rotation → (x 1.12π, y −π, z −π)`.
- canvas element `y → min(0.58·size + margin, 0.5·H − 0.1·size)` px.
- `group.position.z → 20`, `camera.position.y → 8`.
- Active step fly-off (`ease:none`, same trigger/scrub): left half
  `x −50%, y −80%, rotation −20°`; right half `x 50%, y −80%, rotation 20°`.
- At `scroll > 1·H`: `.pillWrap → yPercent 260` and `.arrows → xPercent 140`
  (.4 s `power4.in`, toggleActions play none reverse none).
- Arc: `scaleY 0 → 1`, `ease:none`, scrub, trigger `.sectionCercle` from
  `top bottom−(0.06·W)` to `top top`.

### 8.7 Scroll part 2: the pinned ring (desktop)
`dist = 1.8·W`.
- Ring: `rotation 0 → −130°`, `power1.inOut`,
  `ScrollTrigger{trigger:.sectionCercle, start:'top top', end:'+='+dist,
  scrub:true, pin:true, anticipatePin:1}`. Headline, then the four cards, then
  "SELL IT FIRST." pass the top of the ring one after another. Card icon loops
  run while the section is active; hero idle sway stops on enter, resumes on
  leave-back.
- Banana hand `rotation.y 0 → 2π`, `power1.inOut`, same range. **Ripeness scrubs
  from 1 (yellow) to 3 (spoiling) across the same range** (`ease:none`), so the
  banana visibly ripens and browns as the story is read. When the final word
  arrives (enter of the last `.etape`), fire the **ping rings**; on leave-back,
  stop them.
- Ping rings (desktop > 768 px): project the crown top (local (0, 6, 0)) to screen
  space; 9 outline circles r 4–14 start there at opacity 0 / scale .3 and rise to
  (x ± 80 px, y − 90…280 px), opacity 1, scale 1, 1.1–2.0 s `power2.out`,
  delays .1 + .08·k, then fade out .35 s. They read as an alert going off.
- `.allBulles` `x → 0` (`power1.out`, scrub) over the last half of the pin
  (start `top −=dist/2`, end `+=dist/2`).

### 8.8 Smooth scroll and header
Lenis on non-touch devices only: `duration 1.4`, `easing t ⇒ min(1, 1.001 − 2^(−10t))`;
`lenis.on('scroll', ScrollTrigger.update)`;
`gsap.ticker.add(t ⇒ lenis.raf(t·1000))`; `gsap.ticker.lagSmoothing(0)`. Stopped
until the entrance ends. Scrolling down hides the wordmark (`.header .gauche y
−100px`, .3 s `power3.in`); scrolling up shows it (.3 s `power3.out`). Nav pills stay.

---

## 9. Dashboard (`/app.html`): same look, calm motion

**Principles.** Answer first, mobile-first, big touch targets (min 48 px), body
16 px+, key numbers 28 px+, one primary button per screen, no jargon (say "Days
left", "Air quality", never MQTT/ohms/ESP32), photo-first, language toggle
(English / Hindi / Kannada) with every string in `i18n`, never colour alone.

**Visual language carried over from the landing:** Baloo 2 wordmark; Inter Tight;
cream background and white rounded cards (radius 16 to 24 px); the chunky
`btnOmbre` pill for the one primary action per screen (stage/accent colour with
the offset "shadow" pill); white pills for secondary actions; stage colour used
as a tint (see below).

**Allowed motion (springs only, all short):**
- Page enter: header `yPercent −100 → 0`, .6 s `elastic.out(1.1, 0.75)`; cards
  `y 24 → 0, autoAlpha 0 → 1`, .6 s `elastic.out(1, 0.75)`, stagger .06.
- Ranking reorder: FLIP, .8 s `elastic.out(0.8, 0.5)`.
- Buttons: hover lift 2 px, `transform .3s cubic-bezier(.65,0,.09,1.38)`;
  press `scale(.97)`.
- Background tint: `body[data-stage]` transitions `.3s .3s` like the landing.
- No Lenis, no ScrollTrigger pinning, no parallax, no autoplay on these pages.
  Respect `prefers-reduced-motion` (no springs, instant state changes).

### Global elements
- **Top bar:** wordmark, language toggle, bell with unread count.
- **Data-source badge (required, always visible):** `Recorded run` | `Live` |
  `Simulation`. Simulation also shows a thin red-outlined banner "Simulation: not
  live data". Never hidden.
- **Navigation:** bottom bar on mobile / left rail on desktop: Home, Batches,
  Alerts, Simulation Lab (demo mode only).
- **"Last updated"** under the top bar; amber "Data is old" if older than 3 hours.

### Home `#/`
- **Sell-First hero card**, tinted with the `--hero` colour of the top-priority
  batch's stage: photo, "Sell first: Batch 2, about 1.5 days left", primary
  **View batch** (`btnOmbre`), secondary **Mark as sold**.
- **Ranked batch list:** rank number, photo, name, days left, status chip, tiny
  weight sparkline; the whole row is tappable.
- **Storage room strip:** temperature, humidity, air quality shown as
  Normal / Rising / High (derived from the gas trend, never a raw number). Shared
  across batches, labelled "Storage room".
- **Latest alerts** (2) with **See all alerts**; **+ Add batch** button.
- Empty state: "No batches yet. Add your first batch."

### Batch detail `#/batch/:id`
- **Page background = `--hero` of this batch's current stage** (the page tints as
  the batch ripens).
- Large latest photo with a photo-history strip; big "1.5 days left"; status chip;
  stage in words (Fresh, Ripe, Overripe, Spoiling); one-line advice.
- Three simple 7-day charts: Weight lost, Days left over time, Storage room
  temperature and humidity, each with a one-line caption.
- Buttons: **Mark as sold**, **Edit batch**, **Back**. Expandable "How we know"
  lists the signals (photo, weight, room conditions) in plain words.

### Batches `#/batches`
Tabs **Active | Sold**. Add-batch form: name, product (Banana, dropdown for later),
weight, start date, tray position (1 to 3), optional starting ripeness. Edit and
delete with confirm.

### Alerts `#/alerts`
Chronological, grouped by day: icon, one sentence, batch photo, time; tap opens
the batch. Filter chips: All | Sell today | Data problems. Types: batch moved up in
urgency, sell today, sensor or camera offline, data is old. Sound/notification
toggle at the top.

### Simulation Lab `#/sim` (demo mode only)
- Red-outlined banner: "Simulation: not live data".
- Controls: play/pause, speed (1x, 10x, 100x), day scrubber (Day 0 to 10).
- **Add virtual batch:** choose a reference banana sample and a start offset in
  days. **Environment sliders:** temperature 15 to 40 C, humidity 30 to 95 %;
  changing them changes how fast batches ripen.
- **Reset** and **Switch to Recorded run**.
- **Desktop only:** the 3D banana hand from section 7 sits beside the controls,
  its ripeness bound to the selected batch's simulated day (`r = clamp(stage
  value)`), springing on change. Hidden on phones.
- Below: the same ranked list and Sell-First card as Home.

### Behaviour rules
Ranking sorted by predicted remaining days, ascending. Recommendation text in
`i18n`, e.g. "Sell {batch} first. About {days} days left." Design every state:
loading skeletons, empty, stale data, sensor fault ("Camera not responding.
Showing last photo"). Poll every 30 s (WebSocket if easy). Accessibility:
semantic HTML, alt text, visible focus, contrast AA or better (white text on
`--deep` bands must pass for large text).

---

## 10. Tablet, mobile, reduced motion

- 601 px and wider uses the desktop landing scene (tablet portrait 768×1024 keeps
  the pinned ring).
- **600 px and below (landing):** `.part1` is `100vh` with `overflow:hidden`;
  wheel, canvas and slider are `position:absolute` inside the hero (no tumble, no
  ring pin, no wheel fly-off). Arrows bottom-right above the pill
  (`bottom: clamp(20px,3.3vh,30px) + 74px`). Nav pills 40 px tall, 14 px text,
  `top:22px`. The story becomes a vertical stack: ring unrotated, each `.etape`
  full width with 16 px side padding (headline `padding:110px 16px 40px`; cards
  `padding:20px 16px`, width 100 % up to 340 px, icon 120 px; finale
  `padding:80px 16px 40px`; `.allBulles` hidden). Each card scrubs from `y 40%`
  with random x ±20 px and rotation ±5° to `y 0%` with new random values
  (`start:'top bottom', end:'bottom 30%'`). Icon loops run while on screen.
- Touch devices: no Lenis, no mouse follow, no idle sway.
- Reload if the window width changes by more than 80 px (canvas sized once).
- **`prefers-reduced-motion: reduce`:** no intro or wipe; header, arrows and pill
  shown in place; canvas at y 0; no sway, loops, autoplay or Lenis; arc fully
  drawn; the banana is still rendered.

---

## 11. Data layer: build against mocks first

`shared/api.js` is a thin wrapper; `shared/mock.js` serves seed data so the real
FastAPI backend can be swapped in later without touching components.

| Endpoint | Returns |
|---|---|
| `GET /api/ranking` | Ordered list: `batch_id`, `name`, `days_left`, `status`, `stage` (0 to 3), `photo_url`, `weight_trend[]` |
| `GET /api/batches/{id}` | Batch detail, photo history, chart series |
| `GET /api/ambient` | `temp_c`, `rh_pct`, `air_quality` (Normal/Rising/High), `ts` |
| `GET /api/alerts` | Alert list |
| `POST /api/batches` | Create batch |
| `POST /api/batches/{id}/sold` | Mark as sold |
| `GET /api/meta` | `mode` (`recorded` / `live` / `simulation`), `last_updated` |
| `POST /api/sim/control` | `{play, speed, day, temp_c, rh_pct}` |
| `POST /api/sim/batches` | Add virtual batch `{reference_id, start_offset}` |

Seed mocks with 3 batches at about 1.5, 3 and 5 days left, at different stages,
so ranking and colours differ on first load.

## 12. Out of scope
Logins, payments, maps, marketplace, other crops, raw sensor tables.

## 13. Acceptance checklist
- Landing intro: 19 letters pop 70 ms apart, each flashing six colours before
  turning ink; "STORE"/"SMARTER" tags and sparkles spring; tinted blobs flood at 3.4 s.
- The banana hand spins in from below with an elastic settle; stage art swings in
  from both sides; header, arrows and pill drop in at 1.1 s.
- The banana follows the mouse; arrows and autoplay switch stages every 3.6 s with
  wheel overshoot, banana colour/speckle change, background fade and pill morph.
- Scrolling: the banana tumbles and settles low, art flies off, the cream dome
  grows, the ring pins and sweeps headline → 4 cards → "SELL IT FIRST." while the
  banana spins once and ripens yellow to brown, with ping rings at the end.
- "Open dashboard" leads to a calm dashboard in the same visual language, with
  the source badge always visible and all 5 pages working on mock data.
- Desktop 1440×900, tablet 768×1024 and mobile 390×844 render with no overlap or
  horizontal scroll and no failed requests.

## 14. Deliverable
A runnable, lightweight static project (plain HTML/CSS/ES modules, no build step
required) with `index.html`, `app.html`, `shared/`, `assets/`, the mock data
layer, an `i18n` file with English plus Hindi and Kannada placeholders, and a
short README explaining how to run it and how to point it at the real backend.