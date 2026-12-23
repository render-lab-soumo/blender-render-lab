# Vangani Pass 7 — Official Locked 3D Short Production Standard

> **Baseline Commit:** `26784fe` (Pass 7, Run `#14`, `51117212110` — approved by Soumodeep on 2026-12-23 as the standard for all scenes).  
> **Rejected Experiment:** Pass 8 (`eddadf7`, Run `#15`, `51128390345`) — reverted in `5ca24cf`. Never repeat its mistakes.

## 1. Non-Negotiable Visual Rules (Hard Bans)
- **NO lighting washout:** Never lift `exposure` above `0.0`, never raise `gamma` above `1.0`, and never push `HDRI` strength/sun energy until dusk shadows turn grey-beige. Keep Pass 7 moody golden-hour contrast (`DuskSun=4.9`, `TrainBeam=28000`, `HeadlightCore=34.0`).
- **NO flat HUD boxes / pills / 3D lasers:** Do not paste bordered UI tags (`UDAYAN EXPRESS`, `46 FT` pills) or glowing ground `T`-lasers on photoreal dusk shots. Let composition, scale, lighting, and clean narration captions tell the story.
- **NO boxy / Lego / cartoon humans:** All humans must be real rigged MPFB2 characters from `assets/family_ready.blend` (`Kid_rig`, `Mom_rig`, duplicated `Mayur_rig`), framed wide / back / 3/4 silhouette (zero uncanny close-up faces).
- **NO stiff T-pose / over-rotated arm nudges:** Keep arm rotations grounded and believable. Re-ground exact post-pose `min.z` on every character before render.
- **NO unparented moving props:** Every added locomotive detail (`WAP-7`, `30421`, `CR`, wipers, horns, hazard chevrons, reflector rims) MUST be parented to `WAP7_Udayan` while at `y=18.5` before relocating the train for other shots.
- **NO shared-texture bleed:** Always `.copy()` both material and image datablocks before `numpy` pixel recoloring so `Kid`, `Mom`, and `Mayur` keep independent clothes textures.

## 2. Locked Render & Post-Grade Recipe
- **Engine:** Blender `5.2.6` Cycles CPU + `OPENIMAGEDENOISE` (`RGB_ALBEDO`, `FAST`), `use_compositing = False` (no headless EGL crash).
- **Resolution & Quality:** `720×1280` vertical, `AgX - Punchy`, `s=44–48`, `adaptive_threshold=0.025–0.026`, `max_bounces=6`, `diffuse_bounces=2`, `glossy_bounces=2`, `transmission_bounces=2`, `transparent_max_bounces=6`, `sample_clamp_indirect=5.0`.
- **1K PBR Safety Cap:** Scale packed 2K non-HDR images to `1024px` max inside Docker worker to prevent RAM spikes.
- **Halation Bloom (Pillow/NumPy):** Targeted warm glow only on pixels `lum > 228` above sleepers (`y < 820`, `tint=[1.08, 0.86, 0.58]`, `tight_r9*0.42 + wide_r28*0.24`).
- **FFmpeg Cinema Grade:**
  ```
  eq=contrast=1.08:brightness=0.01:saturation=1.10,colorbalance=rs=-0.02:gs=0.00:bs=0.03:rh=0.04:gh=0.01:bh=-0.02,unsharp=3:3:0.35:3:3:0.0,vignette=PI/6.5,noise=alls=2.5:allf=t+u
  ```
- **Caption Style:** Bold white `DejaVuSans-Bold` `44px` sentence-case (`2–4` words), centered at `y = 76%`, soft dark blurred drop shadow, **zero box/outline**.
- **QA Outputs (Mandatory):** Always produce full-res `720×1280` + `360×640` mobile-feed check + multi-shot contact sheet and visually inspect every frame before locking or starting video renders.

## 3. World & Character Kit (`vangani_pass7_shot.py`)
- **Base baked `.blend`:** `s3://shorts-studio-jobs-797077871917/vangani_shot1_hero/vangani_shot1_hero.blend`
- **Human rigs:** `assets/family_ready.blend` (`Kid_rig` `1.18m` slate-blue tee + jeans; `Mom_rig` `1.58m` maroon saree/kurta + white/red-tip cane anchored to `wrist.R`; `Mayur_rig` `1.74m` duplicated from `Mom_rig` with short dark male hair cap + hi-vis orange safety vest + twin shader-wrapped silver reflective bands).
- **Environment:** Maharashtra stucco chawls + shutters + grills + balconies + laundry + Sintex tanks + Dish TV + compound wall + hanging cables + botanical 3-tier `Cocos nucifera` palms (crown collar + `Translucent BSDF` backlight) + curved broadleaf rosette trees + 180 grass clumps + 900 micro-pebbles + weathered platform wall + weep-hole flanges + cable tray + matte safety yellow/black hazard coping (`(0.62,0.36,0.01), Rough=0.86`) + `PF 2 | VANGANI` board + PA horn + `"2"` pillar stencil + `5:14 PM` 60-tick clock + 3-aspect zebra MACL signal + ladder + crimson `WAP-7 30421`.

## 4. Shot List (2 Seconds to Impact — Vangani 17 April 2021)
| Shot | Caption | Loco Nose `Y` | Focus |
|---:|---|---:|---|
| 1 | `straight onto the track` | `18.5` | Locked Pass 7 hero hook (boy on track, approaching `WAP-7`) |
| 2 | `Vangani station, 2021` | `30.0` | Wide Platform 2 establishing (Mayur + blind mother + boy + train) |
| 3 | `his blind mother can't see` | `22.5` | Tight ledge tension (mother + cane on edge, boy below in gravel) |
| 4 | `sprints toward the train` | `15.8` | Adrenaline low-angle chase behind sprinting Mayur toward train |
| 5 | `lifts him up the ledge` | `10.6` | Climax hoist (Mayur grounded on ballast lifting boy onto coping) |
| 6 | `two seconds before impact` | `0.2` | Payoff (train blasting past empty edge, all 3 safe on Platform 2) |
