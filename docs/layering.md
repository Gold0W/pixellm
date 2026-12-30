# Layering (overlap / occlusion) in pixel art

Research notes for `pixellm` — why AI agents botch "pixel on top of pixel"
(a person aiming a gun whose gun must sit in front of the body), what pixel
artists actually do, and what the tool should provide.

Checked 2026-12-30. **VERIFIED** = the linked source was opened and the quote
is literal (Saint11 tutorial sheets are GIFs and were transcribed).
**INFERENCE** = synthesis for `pixellm`, not a claim about the source.

---

## 0. TL;DR

- **What it is called:** *layering* / *draw order* / *z-order*; the visual cue
  is *overlap* or *occlusion*; the art-theory names for a clean overlap edge
  are *T-junction* (good) and *tangent* (bad); sprite parts stacked on a body
  are *paper-doll* layers. The user's "lap pixel" = **layering / overlap**.
- **Why AI fails:** a single canvas has **no z-buffer — call order is the
  z-order** (like SVG: later elements occlude earlier ones). Models also have
  weak occlusion perception (VLMs score near chance on layering-order
  questions), plan layouts poorly (they translate given geometry fine but
  compose open layouts badly), think *object-first* ("draw person, draw gun")
  instead of *layer-first*, and do not cut hidden geometry or re-ink the
  overlap boundary.
- **What artists do:** draw **back to front**; **split** any form that is in
  front in one place and behind in another; the **front form owns the overlap
  edge** (its contour runs through, the back form's stops); **cut hidden
  pixels**; separate overlaps by **value first**, then a 1px **internal line**
  in a darker shade of the front form (lighter than the silhouette outline);
  omit the line only at **true contact points**; **draw the object first, the
  gripping fist on top**; avoid **tangents**; keep the prop **out of the torso
  silhouette**; add a 1px **contact shadow** on the back form.
- **The gun stack is interleaved, not "person then gun":**
  far arm → legs → torso → head → near arm sleeve → **gun** (slide crosses
  the chest) → **hand/fingers** (wrap the grip; 1px of grip shows beyond the
  fist). The grip is *behind* the fingers while the slide is *in front of* the
  chest.
- **pixellm v1.3.0 ships the layering toolset** (built from this research):
  `Canvas.paste_over(x, y, rows, line="shade"|"ink"|None, cast=(dx,dy))`
  pastes a front object with the internal edge ring + contact shadow,
  `Layer` + `composite(size, layers, palette, ramps)` compose a back-to-front
  stack where each layer carries its own `line`/`cast`, and
  `overlap_audit(layers, size, palette, ramps)` flags `layer_hidden` (a
  hand drawn before the gun it grips) and `overlap_unseparated` (no line,
  no cast, too little value contrast). DSL: `over X Y [shade|ink|none] [DX DY]`.
  `AGENTS.md` has the layering rules; the skill has `references/layering.md`.
- **Verified in pixellm:** a 32×32 side-view gunner built with the recipe
  below (Figure regions, back-to-front, gun after the arm, hand after the
  gun) reaches `review() → keep`. First attempt with `line="ink"` on every
  region tripped `ink_ratio 0.466 > 0.35`; switching small overlaps to
  `line="shade"` fixed it — the validator itself teaches the rule.

---

## 1. Vocabulary

| Term | Meaning | Source |
|---|---|---|
| Layer stack / draw order | Layers at the bottom of the timeline are drawn first, each later layer is added over top | Aseprite: *"Each frame's image is produced from a stack of one or more layers… Layers at the bottom of the timeline are drawn first, and every subsequent layer is added over top of it."* ([aseprite.org/docs/basics](https://www.aseprite.org/docs/basics/)) |
| Painter's algorithm | Sort by depth, paint farthest first: *"if one object obscures part of another, then the first object is painted after the object that it obscures."* | [Wikipedia](https://en.wikipedia.org/wiki/Painter%27s_algorithm) |
| Z-order | *"an ordering of overlapping two-dimensional objects"* | [Wikipedia](https://en.wikipedia.org/wiki/Z-order) |
| Overlap / occlusion | One shape covers part of another; the brain reads the cover as "in front" | Ejsing: *"an overlap line in his arm… shows us that the part of the arm holding the knife, is in front of the rest of the arm."* ([Muddy Colors, "Overlap"](https://web.archive.org/web/2023/https://muddycolors.com/2011/09/overlap/)) |
| T-junction | The outline of the near form runs on, the far form's outline stops against it | *"a T-Junction looks like a 'T', and implies that one object is placed in front of another object."* ([Visual Language Lab](https://visuallanguagelab.com/2014/08/violating-your-drawings.html)) |
| Tangent | Contours that touch or run parallel without overlapping, flattening depth | Schweizer: *"A tangent is when two or more lines interact in a way that insinuates a relationship between them that the artist did not intend… It can cause the spatial depth that one attempts to cultivate through the use of planes to become flattened."* ([Schweizer](http://curiousoldlibrary.blogspot.com/2011/10/schweizer-guide-to-spotting-tangents.html)) |
| Paper-doll / paperdoll | Interchangeable layered sprite parts on a shared layout | Seliel the Shaper: *"a 'paper doll' style layered sprite system that uses separate sheets for clothes, hair, tools, etc. all with identical layouts so they can be swapped out at runtime."* ([Mana Seed](https://seliel-the-shaper.itch.io/character-base)) |
| Internal vs external outline | Silhouette border vs border between two forms inside the sprite | Saint11 sheet: *"THE OUTLINE BORDER SEPARATES THE SPHERES FROM THE BG. THE INTERNAL BORDER SEPARATES THE SPHERES FROM EACH OTHER. INTERNAL BORDER CAN BE LIGHTER."* ([Outlines.gif](https://saint11.art/img/pixel-tutorials/Outlines.gif)) |
| Cut / mask | Hidden pixels are removed so the front form covers the back one | Pixelsource: *"you'll see the hilt is erased. This is so the hilt will be under the character sprite's hand, but the rest of the sword is displayed over the legs."* ([Pixelsource](http://pixelsource.org/Application.html)) |
| Contact / occlusion shadow | Darkest shadow where two forms meet; says "separate but touching" | *"This shadow is called a contact shadow or an occlusion shadow… it's darker than any other shadow in the scene. Occlusion shadow informs the viewer that the objects, while being very close to each other, are still separate."* ([Zagrobelna](https://monikazagrobelna.com/2019/10/21/digital-drawing-for-beginners-basics-of-digital-shading)) |

---

## 2. Why AI agents get layering wrong

### 2.1 The medium has no z-buffer: call order is the z-order

- A flat canvas or char grid stores only the final composite. In vector
  formats the same is true: *"LLM training typically lacks modeling and
  understanding of the rendering sequence of vector paths, which can lead to
  occlusion between output vector primitives"*
  ([LLM4SVG, CVPR 2025](https://arxiv.org/abs/2412.11102)). *"3D scenes
  require ordering code so that later shapes occlude earlier ones, which is
  harder under SVG's top-to-bottom rendering, hence lower scores"*
  ([Symbolic Graphics Programming](https://arxiv.org/html/2509.05208)).
- Render-in-the-Loop names the failure directly: *"Open-loop models
  frequently mis-order layers, producing 'hidden' geometries that waste
  tokens. By observing the canvas, our model naturally learns to draw
  back-to-front, resolving occlusion ambiguities that text alone cannot
  capture."*
  ([ECCV 2026](https://arxiv.org/html/2604.20730)).
- Pixel-art editors "organize the picture in layers"; the program route
  "persists as a program with its layers intact", while diffusion/conversion
  outputs carry *"no layers or other editable structure"*
  ([PixelBench](https://arxiv.org/html/2611.20628)).

**In pixellm terms:** every draw call (`px`, `rect`, `poly`, `block`,
`paste_region`, `Figure` regions) overwrites what is already there. Whoever
is drawn last wins. If the model draws the gun *before* the arm, the arm eats
it; if it draws the hand *before* the gun, the grip eats the fingers.

### 2.2 Occlusion is a weak spot for the model's own eyes

- **SpatiaLab (ICLR 2026):** "Depth and Occlusion is the hardest category
  overall, accumulating the highest zero-correct counts (72), particularly in
  Layering Order (20 zero) and Transparency Effects (16 zero)". Error
  analysis: models *"treat depth and occlusion as weak, secondary signals…
  flatten layered scenes into 2D appearance maps"*, with *"systematic biases
  toward treating the visually larger or brighter object as foreground"*
  ([arXiv:2602.03916](https://arxiv.org/abs/2602.03916)).
- **O-Bench:** *"many MLLMs achieving an accuracy merely comparable to random
  chance even on the basic occlusion identification task"*; gestalt
  prediction *"deteriorates significantly with increasing occlusion rate"*
  ([arXiv:2508.04059](https://arxiv.org/abs/2508.04059)).
- **Snap spatial benchmark:** *"repeated weaknesses in questions that required
  reasoning about z placement or layered depth in a scene"*; on a UI repair
  task *"5 of 6 models failed that prompt"* with *"wrong z placement"*
  ([eng.snap.com](https://eng.snap.com/spatial_intelligence)).
- **SpatialGenEval:** for Spatial Occlusion *"Scores for subtasks like
  comparison and occlusion are often below 30%, near the random selection
  (20%)"* ([arXiv:2601.20354](https://arxiv.org/abs/2601.20354)).
- Hands and held objects are the canonical case: diffusion hands show
  *"improbable hand poses, irregular hand shapes, incorrect number of
  fingers, and poor hand-object interactions"* (HanDiffuser, CVPR 2024);
  generators *"struggle to model hand interactions due to possible occlusions
  and the anatomic complexity of hands"*
  ([arXiv:2403.10731](https://arxiv.org/html/2403.10731v2)).

**Implication:** "look at the render and fix it" cannot be the only gate —
the critic has the same blind spot. The tool must let the agent *assert*
ordering facts.

### 2.3 Layout is harder than geometry: the grid serialization mismatch

- **Text2Space (COLM 2026):** *"LLMs interpret ASCII representations
  effectively but struggle to produce them from text"* — a "Read-Write
  Asymmetry" ([arXiv:2604.14641](https://arxiv.org/abs/2604.14641)).
- **AM-Bench / Autoregressive Mosaics:** *"All models reliably translate
  specified geometry into code, but their open-ended layout performance
  differs substantially"*. The medium matters: *"replacing procedural code
  with raw SVG improves layout scores across all models"*; the pre-generation
  plan *"reflects only the layout implied by the prompt. During generation,
  models track the evolving geometric state instead of executing an initially
  fixed plan."*
  ([arXiv:2608.30751](https://arxiv.org/html/2608.30751v2)).
- **Pixel Art Bench:** the grid is serialized as text, but *"the task itself
  is inherently 2D… This creates a mismatch between model inductive bias (1D
  sequence) and the task structure (2D layout)"*
  ([Hugging Face](https://huggingface.co/blog/AINovice2005/pixel-art-bench)).
- **PixelBench (pixel-by-pixel):** *"For many models, both visual quality and
  quantitative performance peak at an intermediate resolution, with 64×64
  often performing worse than 32×32"*
  ([arXiv:2611.02540](https://arxiv.org/html/2611.02540v2)).
- **PixelBench (agentic):** agents write/run/view/revise programs; *"several
  canvases can serve as layers and are composited in order by flatten"*.
  Agent vs direct-answer (palette + every row in one response, no tools):
  GPT-6 Astra 82.3 vs 76.5 generation (≤32 px 80.8 vs 81.4; >64 px 69.1 vs
  83.1), DeepSeek V4 Flash 66.9 vs 17.1. Removing image observation drops
  GPT-6 Astra's **editing** score 88.0 → 77.8 (generation barely moves).
  *"More iteration does not go with better artworks."*
  ([arXiv:2611.20628](https://arxiv.org/html/2611.20628)).

**Implication:** the working setup is a *program* (layers, primitives,
re-render) not a one-shot grid — and a plan of the layer order written before
the first draw call.

### 2.4 Object-first thinking instead of layer-first

- The gun-drawing advice names it: *"The root problem is almost always the
  same: hands, weapon, and body are drawn as separate elements, instead of
  one physical system."*
  ([PoseMy.Art](https://posemy.art/blog/drawing-gun-holding-poses)).
- The model thinks "draw a person, then draw a gun" and superposes two
  complete silhouettes. The correct model is a **partial order of layers**
  where a single object is split across layers (grip behind the fingers,
  slide in front of the chest; a sword's hilt under the hand, blade over the
  legs — [Pixelsource](http://pixelsource.org/Application.html)).
- Typical failures seen in pixellm sprites:
  - gun drawn before the arm → the arm covers it;
  - hand drawn before the gun → the grip covers the fingers;
  - back form's outline drawn straight through the front form;
  - no line at the overlap boundary → gun and tunic merge into one blob;
  - line around every part → `ink_ratio` warning, "balloons glued together";
  - hidden part left visible (a strap or far arm poking out of the gun);
  - tangent: gun contour just touches the body contour instead of crossing it;
  - no contact shadow / hand not touching the grip → the gun floats.

### 2.5 No amodal completion of hidden parts

- LayerD decomposes a raster "by iteratively extracting unoccluded foreground
  layers" and notes *"decomposition is ill-posed"*
  ([ICCV 2025](https://openaccess.thecvf.com/content/ICCV2025/html/Suzuki_LayerD_Decomposing_Raster_Graphic_Designs_into_Layers_ICCV_2025_paper.html)).
- The Semantic-SVG agent pipeline explicitly inpaints occluded parts before
  assembling back-to-front, and encodes the rule in its prompt: *"List
  'components' BACK-to-FRONT (painter's order; index 0 deepest)… Occlusion
  decides: if A is partially hidden by B, A comes before B. Whichever
  silhouette has a notch cut into it is BEHIND… Container + contents: the
  container goes FIRST, contents LAST"*
  ([arXiv:2609.14657](https://arxiv.org/html/2609.14657v1)).
- Left alone, the model either leaves a hidden part visible or punches a hole
  in the front form (e.g. using `.` transparent pixels inside a gun block,
  which erases the body behind it instead of keeping it).

### 2.6 Outlines are computed per part, not per overlap

- pixellm's own `auto_ink()` docstring: *"Call ONCE at end, not per part.
  Per-part outlining = balloons-glued-together seams."*
- Pixel art consensus: *"everywhere you add an outline, you're using a pixel,
  adding noise and generally making something feel flatter. So try to keep
  outlines only on the outside of the sprite where possible."*
  ([PixelSnader, Pixel Joint](https://pixeljoint.com/forum/forum_posts.asp?TID=19892))
  and *"Interior lines are expensive. At small sizes prefer value steps to
  interior outlines; black inlines make parts fuse and break the exterior read
  in motion."* ([Pixeli rules 14](https://pixeli.pebbly.space/knowledge/rules/14-readability-and-scale)).
- **Measured in the pixellm demo below:** first pass `line="ink"` on every
  Figure region → `ink_ratio 0.466 > 0.35 (edge 0.242 / core 0.224) — clutter`.
  Switching small overlaps to `line="shade"` removed the warning.

### 2.7 Visual feedback is necessary but not sufficient

- Render-in-the-Loop: *"simply providing visual context to an off-the-shelf
  model is insufficient"*; naive render-and-look loops give *"negligible
  improvement or even degradation"*; they train visual self-feedback and a
  render-and-verify step instead
  ([arXiv:2604.20730](https://arxiv.org/html/2604.20730)).
- PixelBench: seeing the render matters for editing (88.0 → 77.8 without
  it), but more iterations ≠ better art
  ([arXiv:2611.20628](https://arxiv.org/html/2611.20628)).
- Explicit chain-of-thought alone was marginal in Symbolic Graphics
  Programming ([arXiv:2509.05208](https://arxiv.org/html/2509.05208)).

**Implication:** pair the render with deterministic checks (ordering facts,
overlap-boundary separation, ink budget), not just "look at it".

---

## 3. What artists do — the rules

### R1. Draw back to front (painter's algorithm)

- Aseprite: bottom layers first, each later layer added over top
  ([docs](https://www.aseprite.org/docs/basics/)).
- Game tutorial: *"the body needs to be drawn between the 2 arms, we need to
  draw this in 3 phases, first the back arm, then the body, then the front arm
  (which also has the gun)"*
  ([Arend Peter](http://guidetogamemaker.com/docs/12_Platformer_CharacterAnimation/2_Arms.html)).
- Paper-doll default: *"Body, then clothing from the inside out, then held
  items, then hat is a workable default."*
  ([PixelKiln PAPERDOLL.md](https://github.com/gfargo/pixelkiln/blob/main/docs/PAPERDOLL.md))

### R2. Split any form that straddles: order is per pose, not per object

- Pixelsource's sword: *"Frame 14 will be displayed under the sprite, and
  frame 17 will be displayed over the sprite. If you look at frame 17, you'll
  see the hilt is erased. This is so the hilt will be under the character
  sprite's hand, but the rest of the sword is displayed over the legs."*
  ([Pixelsource](http://pixelsource.org/Application.html))
- *"parts of the body that overlap (the right arm and torso…) should be on
  separate layers, and if possible, draw the hidden parts on the lower layer
  as well. Otherwise, you will have to add new parts when adjusting or
  animating."* ([TAM](https://note.com/tamtamgames/n/na0b1852a5e7c?hl=en))
- PixelLab: *"A sword may be behind the torso in one frame and in front of the
  hand in another."* ([paperdolling spike](https://github.com/Shilo/pixellab-pip/blob/main/docs/pixellab/pixellab-paperdolling-research-spike.md))

### R3. The front form owns the overlap edge (T-junction)

- *"Overlaps are T-junctions. The near form's outline runs on; the far form's
  outline stops against it. Never let two outlines cross."*
  ([Pixeli rules 31](https://pixeli.pebbly.space/knowledge/rules/31-anatomy-and-pose))
- *"The easiest solution is simply to make one thing overlap another—to create
  a T-Junctions—so that one thing appears to be in front of another."*
  ([Visual Language Lab](https://visuallanguagelab.com/2014/08/violating-your-drawings.html))
- Ejsing: *"The outline of his body parallels the outline of the tree trunk.
  It is called a tangent line and it ruins our ability to read depth… His
  fix: placing his outline so it overlaps the outline of the tree. As an
  extra bonus I filled in a drop shadow."*
  ([Muddy Colors](https://web.archive.org/web/2023/https://muddycolors.com/2011/09/overlap/))

### R4. Cut hidden pixels

- *"The layers are drawn from back to front in a fixed order, and parts that
  stick out are cut where the body stands in front of them."*
  ([Gridwright](https://gridwright.store/blog/layered-pixel-art-character-creator))
- *"Hidden parts are not there"*; *"On the far side, the item's pixels under
  the figure are left out of the layer, so the body covers it."*
  ([PixelKiln](https://github.com/gfargo/pixelkiln/blob/main/docs/PAPERDOLL.md))
- *"If the blade should pass between an arm and the chest, it has to be cut in
  the drawing."* ([Gridwright](https://gridwright.store/blog/attach-weapon-to-character-hand-godot-4))
- In a flattened char grid (pixellm's output), cutting = the back form's
  pixels under the front mask are overwritten or erased, and its contour stops
  at the front form.

### R5. Separate overlaps by value first, then a 1px internal line

- *"Where one part crosses another (arm over torso, leg over leg), give them
  clearly different light and dark values. An outline alone is not enough: a
  green sleeve on a green tunic reads as straps."*
  ([ObsidianTrove aseprite-mcp guide](https://github.com/ObsidianTrove/aseprite-mcp/blob/main/src/aseprite_mcp/guides/pixel_art.md))
- Internal outline colour: *"Generally you'll use the color of the part that's
  closest to the viewer… If one object is noticeably darker than the other
  though, you may have to use that objects color… This is especially common
  where the object that's darker is underneath the other, and is in shadow."*
  Same-coloured surfaces: *"you can leave the outline out… Second you can use
  whichever is darker."* Internal lines can be lighter and fade:
  *"Some internal lines may end where parts of our objects connect. You can
  fade the line to a lighter color towards the end of it."*
  ([Lospec, Outlines Part 2](https://lospec.com/articles/pixel-art-outlines-part-2-using-color))
- Three-tier line budget (INFERENCE from Saint11 + Lospec + PixelSnader):
  darkest on the outer silhouette; lighter and often partial on internal
  overlap edges; none on creases shading already explains.
- *"I did try adding an outline, but I think the outline prevents them from
  being physically behind a building even when they are partially occluded by
  it."* ([SLiV, Pixel Joint](https://pixeljoint.com/forum/forum_posts.asp?TID=26072))

### R6. Omit the line only at true contact points

- *"Here on this character there is no outline where her hand is touching the
  stick she is holding, or on the bottom of her feet. Not doing this can
  sometimes make the object feel like it is floating and not actually touching
  the ground / other object."*
  ([Lospec, Outlines Part 1](https://lospec.com/articles/pixel-art-outlines))
- But: *"Ironically, the hands are an area that need outlines the most, since
  they are overlapping the torso."*
  ([Friend, Pixel Joint](https://pixeljoint.com/forum/forum_posts.asp?TID=21200))
- **Contact ≠ occlusion:** drop the hard line where the palm meets the grip;
  keep separation where the near form crosses in front of a far form.

### R7. The grip rule: object first, fist on top

- *"A grip is the hand fused to the handle. Draw the fist; let the handle show
  1 px beyond it on each end (guard above, pommel below); one dark line or
  shade step between skin and wood; the weapon crosses the hand and leaves
  the silhouette on a different axis than the forearm."*
  ([Pixeli rules 34](https://pixeli.pebbly.space/knowledge/rules/34-hands-and-feet))
- Workflow step: *"Hands that grip: draw the object first on its own layer,
  then the fist on top, so the handle runs behind the fingers and shows at
  both ends."* (same page)
- *"Held items: dark line between hand and grip, the item crosses the hand in
  front, its mass leaves the silhouette on a different axis than the arm."*
  ([Pixeli rules 73](https://pixeli.pebbly.space/knowledge/rules/73-props-and-items))
- *"An arm in front of the torso keeps its outline (Saint11). Where hand meets
  body, leave a 1 px gap or a clear value step; a hand tangent to the torso
  outline fuses into it."*
  ([Pixeli rules 34](https://pixeli.pebbly.space/knowledge/rules/34-hands-and-feet))

### R8. Tangents: make a real overlap or leave a gap

- *"A tangent (two outlines meeting at a point) reads as one shape; overlap or
  separate."*
  ([Pixeli rules 14](https://pixeli.pebbly.space/knowledge/rules/14-readability-and-scale))
- *"Avoid tangents — parts that just touch each other's edges. Either overlap
  them clearly or separate them."* ([pixemaker](https://pixemaker.com/how-to-make-pixel-art))
- Schweizer's types: long line, parallel, corner, bump-up; fix by angling
  *"at least 45 degrees"* or overlapping
  ([Schweizer](http://curiousoldlibrary.blogspot.com/2011/10/schweizer-guide-to-spotting-tangents.html)).
- Pixel-art parallel tangent: *"Banding is essentially the same thing as a
  parallel tangent"* ([Pixel Parmesan](https://pixelparmesan.com/blog/anti-aliasing-fundamentals-for-pixel-artists)).

### R9. Keep the prop out of the torso silhouette

- *"the same knight holds both in front of his chest. In color, everything is
  there. In black, he's a block with a plume."* Arms, weapons and tools held
  away from the body create background gaps that carry the pose
  ([Neverknights](https://neverknights.de/en/tutorials/silhouette-readability)).
- *"With the arm in front of the body, the arm and blade vanish into the torso
  and 0% of them read. Move the elbow out and the wedge of sky between arm and
  body tells you where the sword is."*
  ([gamedevsuperpowers](https://gamedevsuperpowers.com/lessons/silhouette-readability))
- *"Pistol, one hand: body turned side-on, gun arm straight out at shoulder
  height toward the right, the free hand at the hip or flat on the chest. A
  side-on one-hand pose is the clearest silhouette at small sizes."*
  ([PixelLab weapon-firearms.md](https://github.com/Shilo/pixellab-pip/blob/main/skills/pixellab-pip/references/weapon-firearms.md))

### R10. Held items: one set, ordered per direction

- *"Keep everything held in both hands as one layer"*; *"Layers cut against
  the body they are worn on… only its visible pixels are kept, so the body
  itself hides what is behind it."*
  ([Gridwright](https://gridwright.store/blog/modular-pixel-art-characters-layering))
- Slot list: *"Real systems need slots such as `weapon_back`, `shield_back`,
  `body`, `clothes`, `arms`, `weapon_front`, `shield_front`, `hair_front`,
  `hat`, and `vfx`."*
  ([PixelLab spike](https://github.com/Shilo/pixellab-pip/blob/main/docs/pixellab/pixellab-paperdolling-research-spike.md))
- Per-direction order is normal: Universal LPC sorts by per-item `zPos`
  (body 10, gloves 70, head 100, shield 110, hair 120, weapon front 140,
  weapon behind-body 9; the longsword has `layer_1` z 140 + `layer_2` z 9)
  ([LPC ARCHITECTURE.md](https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/master/ARCHITECTURE.md));
  Flare lists a different order per facing
  ([hero_layers.txt](https://github.com/flareteam/flare-game/blob/master/mods/fantasycore/engine/hero_layers.txt)).

### R11. Contact / occlusion shadow seats the front form

- *"This shadow is called a contact shadow or an occlusion shadow… it's darker
  than any other shadow in the scene. Occlusion shadow informs the viewer that
  the objects, while being very close to each other, are still separate."*
  ([Zagrobelna](https://monikazagrobelna.com/2019/10/21/digital-drawing-for-beginners-basics-of-digital-shading))
- Ejsing: *"As an extra bonus I filled in a drop shadow. The favourite
  follower of overlaps."*
  ([Muddy Colors](https://web.archive.org/web/2023/https://muddycolors.com/2011/09/overlap/))
- Saint11: *"Projected shadow: When one object projects a patch of shadow into
  another. This is usually a very sharp shadow."*
  ([Basic Shading](https://saint11.art/pixel_art_articles/article4))

### R12. Do not over-ink

- *"OUTLINES TAKE A LOT OF SPACE SO IT'S A GOOD IDEA TO AVOID THEM WHEN
  POSSIBLE WHEN WORKING IN VERY LOW-RES."*
  ([Saint11 Outlines.gif](https://saint11.art/img/pixel-tutorials/Outlines.gif))
- *"everywhere you add an outline, you're using a pixel, adding noise and
  generally making something feel flatter."*
  ([PixelSnader](https://pixeljoint.com/forum/forum_posts.asp?TID=19892))
- pixellm enforces this: `ink_ratio > 0.35` warns "clutter. Small details want
  'shade' rings (darker step), not black; ink is for silhouettes."

---

## 4. The answer to the gun example: the layer stack

### Side-view pistol, one hand (verified in pixellm — see §5)

Back to front:

| # | Layer | What it covers | Separation to the layer behind |
|---|---|---|---|
| 1 | far arm (sliver) | behind the torso | hidden; no line needed |
| 2 | back leg, front leg, boots | — | shade / silhouette |
| 3 | torso + belt | — | shade |
| 4 | neck, head, hair | head over neck | shade |
| 5 | near arm sleeve (shoulder → elbow → wrist) | in front of the torso | shade (deep tone of tunic) or 1px ink if the forms need it |
| 6 | **gun**: slide, barrel/muzzle, grip | slide crosses in front of chest + arm; grip sits in the hand | 1px ink or deep shade around the slide where it crosses the chest; contact shadow on the chest under the slide |
| 7 | **hand / fingers** | fingers wrap the grip; 1px of grip shows above/below the fist | 1px dark line (ink or gun deep tone) between skin and gun |
| 8 | face / finger ops | eye, brow, mouth; finger separation line | — |

Why this order: the gun is drawn **after** the body and arm (so the slide
overwrites the tunic where it crosses), and the hand is drawn **after** the
gun (so the fingers overwrite the grip). The gun is *not* one layer relative
to the hand: the grip is behind the fingers, the slide is in front of the
chest.

### Two-handed pistol

> *"Pistol, two hands: the right hand grips high on the handle, the left hand
> wraps over the right fingers from below, both thumbs pointing forward along
> the left side of the frame. At sprite size this reads as one fist cluster at
> the end of two arms."*
> — [PixelLab weapon-firearms.md](https://github.com/Shilo/pixellab-pip/blob/main/skills/pixellab-pip/references/weapon-firearms.md)

Stack: far arm → torso/head → gun → right hand over the grip → left hand over
the right fingers. Both hands are in front of the gun; the left (support) hand
is above the right.

### Long gun (rifle)

> *"the near RIGHT hand holds the pistol grip with the stock pressed into the
> near right shoulder; the far LEFT hand reaches forward under the barrel to
> the forend… Gun line = eye line."*
> — [PixelLab weapon-firearms.md](https://github.com/Shilo/pixellab-pip/blob/main/skills/pixellab-pip/references/weapon-firearms.md)

Stack: far arm (reaching forward) → torso/head → stock tucked behind the
near shoulder/cheek (it may need to be *split*: stock behind the shoulder,
receiver in front) → gun body → near arm → near hand over the grip → far hand
fingers over the forend (the far wrist is behind the gun, the fingers in
front: split that hand).

### What engines actually do (confirms the interleaved order)

- **Terraria:** `WeaponDrawOrder` has three states — `BehindBackArm`,
  `BehindFrontArm` (default), `OverFrontArm`; the `ArmOverItem` layer "Draws
  the player's main arm… when it should appear over the held item."
  ([enum](https://github.com/11NU0/Terraria-1.4.5.8-decomp-recomp/blob/main/_src/Terraria.DataStructures/WeaponDrawOrder.cs),
  [layers](https://github.com/tModLoader/tModLoader/blob/1.4.5/patches/tModLoader/Terraria/DataStructures/PlayerDrawLayers.tML.cs))
- **Starbound:** default render order draws the **front arm over the held
  item's grip**; `setOutsideOfHand` toggles "in front of the arm when held in
  front and behind the arm when held behind"
  ([StarHumanoid.cpp](https://github.com/OpenStarbound/OpenStarbound/blob/main/source/game/StarHumanoid.cpp),
  [activeitem.md](https://github.com/OpenStarbound/OpenStarbound/blob/main/doc/lua/activeitem.md))
- **hitstop (open-source):** "1. Base player body. 2. Equipped armor layers…
  3. Held weapon. 4. Foreground grip pixels… 5. Trails, hit effects"
  ([player-art-direction.md](https://github.com/wrwcmaster/hitstop/blob/main/docs/player-art-direction.md))
- **AnyPortrait (Unity):** the gun sits between the hand's palm mesh and
  finger mesh (`sortingOrder = fingerSortingOrder - 1`)
  ([AnyPortrait](https://rainyrizzle.github.io/en/AdvancedManual/AD_AttachEquipments.html))
- **Slynyrd run-'n-gun:** "I simply removed the arms from each frame, and
  replaced them with arms holding a gun"; "the legs and torso must be cut into
  separate layers."
  ([Pixelblog 60](https://www.slynyrd.com/blog/2026/1/26/side-view-run-n-gun))

---

## 5. Verified in pixellm: the 32×32 gunner

Built with the existing `Figure` construct route (`pixellm/light.py`):
regions in back-to-front order, `line="ink"|"shade"|None` for the overlap
edges, `cast=(1,1)` for the contact shadow, `ops` for face/finger detail.
Script: `%TEMP%\opencode\demo_gunner.py`; render:
`%TEMP%\opencode\gunner_view.png`.

Region order used:

```
far_arm (line=None)
back_leg, front_leg, boot_back, boot_front (shade)
torso, belt (shade)
neck, head, hair (shade / None)
upper_arm, forearm (shade)
gun_slide (shade, cast=(1,1)), gun_muzzle, gun_grip (shade)
hand (shade)          <- drawn AFTER the gun: fingers wrap the grip
ops: face, finger-separation line, slide highlight, stray-tone cleanup
```

Measured by the library:

| Pass | Change | Result |
|---|---|---|
| v1 | `line="ink"` on every overlapping region | `warn ink_ratio 0.466 > 0.35 (edge 0.242 / core 0.224) — clutter`; `review() → fix` |
| v2 | `line="shade"` on small overlaps; gun `steel` ramp base `M`, deep `c`; contact `cast`; hand after gun | ink warning gone; only 5 auto-shading stray pixels left |
| v3 | hand-clean strays via `ops` (`("px", "S", [(13,10)])` etc.); break the t/t diagonal on the torso | **`review() → keep`**, 0 items |

What the render shows (checked at 1×, 4×, silhouette): green tunic torso, dark
steel slide crossing in front of the chest, skin hand wrapping the grip in
front of the gun, sleeve leading to the hand, gun muzzle clear of the body
silhouette. The layering recipe works with the tools pixellm already has —
the agent just has to follow it.

Caveats: the light engine's auto-shading produced a few stray tones that
needed `ops` cleanup (`fix()` did not absorb them — its despeckle rule is
key-relative); the arm sleeve is partially hidden by the gun, which is the
intended overlap.

---

## 6. What this means for pixellm (built in v1.3.0)

### 6.1 What pixellm already has

| Mechanism | Where | What it gives layering |
|---|---|---|
| Sequential draw ops | `Canvas` (`px`, `rect`, `poly`, `block`, `paste_region`…) | painter's algorithm: later calls overwrite earlier pixels |
| `_` keeps, `.` erases | `block()`, `paste_region()`, DSL `block` | transparent gaps in a pasted window; `_` protects the pixel under it (e.g. axe haft behind the head) |
| `auto_ink()` once at end | `Canvas.auto_ink` | silhouette ring only; docstring warns per-part outlining = balloons |
| `selout()` | `Canvas.selout` | lit-side silhouette ink → neighbour deep tone |
| `Figure` / `Region` | `light.py` | regions in list order; `line="ink"` draws the internal ring on earlier regions around a later region; `line="shade"` = deep tone of the lower material; `line_vs` per-region override; `groups` = no line inside one form; `cast=(dx,dy)` contact shadow on earlier regions; `ops` block/px/poly hand edits |
| `assemble_figure` | `recipes.py` | fixed paste order `shield → hair → face → torso → helm → pauldron → greave → boots`; later slots overwrite earlier ones; `_` keeps in windows |
| `PARTS_MOUNT` | `parts.py` | per-window mount/facing/note, e.g. `GRIP_32` "thumb bar runs down the haft side", `SWORD_16` "hand grips the LL over the guard" |
| Validator | `validate.py` | `ink_ratio`, `isolated_pixel`, `banding`, `flat_h`, … |

Docs today: `AGENTS.md` says only "Paste order matters: hair BEFORE face…";
the skill's `construct-64.md` says "Interior lines: `ink` where forms overlap,
deep `shade` for details." No layering section, no held-item example, no
overlap check.

### 6.2 Gaps

1. **No layering section** in `AGENTS.md` / skill references (rules R1–R12
   and the gun stack above are not written down where the agent reads).
2. **No layer-plan step**: the agent starts drawing without writing the
   back-to-front list; the evidence says plan + order data is the fix
   (Semantic-SVG prompt, AM-Bench, PixelBench agent loop).
3. **No `paste_over` / `occlude` helper**: `block()` has no line policy, no
   contact shadow, no cut. Only `Figure` regions have `line`/`cast`.
4. **No overlap QA**: `check()` cannot tell that the hand is under the gun,
   that a back layer shows through a front mask, or that an overlap boundary
   has neither a line nor a value step.
5. **No held-item worked example** in the skill (the gunner demo).
6. **`assemble_figure` has no weapon/arm slots** and no per-direction order.

### 6.3 What was built in v1.3.0 (additive, no breaking change)

**A. Docs**
- `AGENTS.md` section "Layering (overlap / occlusion)": the rules, the gun
  stack, `paste_over` / `Layer` / `composite` / `overlap_audit`, DSL `over`.
- `README.md` section "Layering (overlap / occlusion)".
- Skill `references/layering.md` (rules + layer stack + worked example).

**B. Helper API (shipped)**
```python
# composite a front object over what is already on the canvas
c.paste_over(x, y, rows, *, line="shade", cast=None)
#   rows: like block(), but '.' and '_' are BOTH transparent (the back stays)
#   line: "ink" | "shade" | None - 1px ring painted on the back pixels that
#         touch the pasted mask ("shade" = one ramp step via canvas.ramps,
#         else ink; "ink" = the ink key; None = no ring)
#   cast: (dx, dy) contact shadow - back pixels under the shifted mask
#         darken one ramp step (the ring wins where they overlap)
#   returns {"painted": n, "line": n, "cast": n}

# explicit layer stack (later layers = in front; each carries its own edge)
layers = [Layer("far_arm", rows, x=6, y=12, line=None),
          Layer("torso",   rows, x=8, y=11, line=None),
          Layer("gun",     rows, x=14, y=10, line="ink", cast=(1, 1)),
          Layer("hand",    rows, x=16, y=12, line="ink")]   # AFTER the gun
c = composite((32, 32), layers, HERO_PALETTE, HERO_RAMPS)

# DSL: over X Y [shade|ink|none] [DX DY]  then  > rows
```

**C. Overlap audit (shipped: `overlap_audit(layers, size, palette, ramps)`)**
— structured findings (same dict shape as `issues()`):
- `overlap_unseparated` (warn): a front layer meets a back layer with no
  ink/shade line, no cast, and less than `contrast` (0.22) luminance
  difference — one finding per (front, back) pair with `data["pixels"]`.
- `layer_hidden` (warn): a non-empty layer is completely covered by the
  layers drawn after it — the wrong order (a hand drawn BEFORE the gun).
Both codes are registered in `ISSUE_CODES`.

**D. Worked example**: the 32×32 gunner (`Figure` regions, verified
`review() → keep`) and the reload-pose layer reproduction (bug order
`arm → hand → gun` → `layer_hidden`; fixed `arm → gun → hand` → clean).

**E. Test**: 22 new unit tests (`paste_over`, `composite`, `overlap_audit`,
DSL `over`, the gunner layer recipe) alongside the 161-test regression suite
(183 total, green). The 20-brief overlap benchmark on a live model is still
open — no study measures LLM pixel-art z-order errors specifically.

### 6.4 Why this should work (evidence)

- PixelBench agent loop vs direct-answer: 82.3 vs 76.5 (GPT-6 Astra), 66.9 vs
  17.1 (DeepSeek V4 Flash); direct-answer collapses above 64 px
  ([arXiv:2611.20628](https://arxiv.org/html/2611.20628)).
- Layer-indexed compositing fixes occlusion in generators: VODiff denoises
  bottom-to-top "inspired by the painter's algorithm"
  ([CVPR 2025](https://openaccess.thecvf.com/content/CVPR2025/html/Liang_VODiff_Controlling_Object_Visibility_Order_in_Text-to-Image_Generation_CVPR_2025_paper.html));
  LayerBind's layer index "explicitly defines the occlusion order"
  ([arXiv:2603.05769](https://arxiv.org/abs/2603.05769)).
- Explicit back-to-front order in the prompt: Semantic-SVG pipeline's rule
  "if A is partially hidden by B, A comes before B"
  ([arXiv:2609.14657](https://arxiv.org/html/2609.14657v1)).
- Render-and-verify + back-to-front training: Render-in-the-Loop
  ([arXiv:2604.20730](https://arxiv.org/html/2604.20730)).
- Separate held-item layers with a `layer` draw-order field: PixelLab API
  ("Draw order; higher is on top"; equipment "each item its own layer")
  ([api.pixellab.ai](https://api.pixellab.ai/mcp/docs)).
- Transparent-layer generation exists for diffusion models (LayerDiffuse,
  LayerD, MRT, ART) but is not needed for a deterministic canvas toolkit like
  pixellm — layers are simply separate grids.

---

## 7. Open questions / conflicting claims

- **No direct measurement** of z-order/occlusion error rates for LLM-drawn
  pixel art was found. The nearest evidence is SVG/vector generation
  (LLM4SVG, Symbolic Graphics Programming), VLM occlusion benchmarks
  (SpatiaLab, O-Bench) and PixelBench's agent study (which does not report
  layering errors as a category).
- **No canonical slot order.** LPC uses numeric `zPos` per item; Flare uses a
  different order per facing; Terraria uses three anchors + an `ArmOverItem`
  layer; Starbound draws the front arm over the item by default with an
  `outsideOfHand` toggle. The order is a per-pose, per-style decision.
- **Cut vs keep hidden pixels.** Flattened/cut layers ("hidden parts are not
  there", Gridwright, PixelKiln `trim`) vs keeping hidden pixels in editable
  source layers (TAM, Aseprite stack). pixellm's flat char grid is the cut
  case.
- **Line vs value preference varies by size and style.** Pixeli 14: interior
  lines are expensive at small sizes, prefer value steps; Pixel Joint: hands
  need outlines most because they overlap the torso; Lospec: internal lines
  can be lighter/faded. The validator's `ink_ratio` is the current arbiter.
- **Tangent detection** is artist consensus, not a measured threshold; an
  automatic "overlap without separation" check may produce false positives
  (needs a test against the 167-test corpus).
- **Saint11's tutorial sheets are images**, so quotes from them are
  transcriptions; the FirearmDesign sheet covers gun anatomy, not grip
  layering.

---

## 8. Sources

**Pixel art / drawing technique**
- Aseprite Basics — https://www.aseprite.org/docs/basics/
- Lospec, Pixel Art Outlines — https://lospec.com/articles/pixel-art-outlines
- Lospec, Outlines Part 2 (colour) — https://lospec.com/articles/pixel-art-outlines-part-2-using-color
- Saint11 tutorials index — https://saint11.art/blog/pixel-art-tutorials/ ; Outlines.gif — https://saint11.art/img/pixel-tutorials/Outlines.gif ; Swords.gif — https://saint11.art/img/pixel-tutorials/Swords.gif ; Basic Shading — https://saint11.art/pixel_art_articles/article4
- Derek Yu, Pixel Art Tutorial — https://derekyu.com/makegames/pixelart.html
- Pixel Parmesan, AA fundamentals (tangents/banding) — https://pixelparmesan.com/blog/anti-aliasing-fundamentals-for-pixel-artists
- Schweizer, Guide to Spotting Tangents — http://curiousoldlibrary.blogspot.com/2011/10/schweizer-guide-to-spotting-tangents.html
- Ejsing, "Overlap", Muddy Colors — https://web.archive.org/web/2023/https://muddycolors.com/2011/09/overlap/
- Visual Language Lab (T-junctions) — https://visuallanguagelab.com/2014/08/violating-your-drawings.html
- Zagrobelna, contact/occlusion shadow — https://monikazagrobelna.com/2019/10/21/digital-drawing-for-beginners-basics-of-digital-shading
- Pixeli rules (with-pebbly/aseprite-ai-artist): hands 34, anatomy 31, readability 14, props 73 — https://pixeli.pebbly.space/knowledge/rules/34-hands-and-feet , …/31-anatomy-and-pose , …/14-readability-and-scale , …/73-props-and-items
- Pixel Joint threads — https://pixeljoint.com/forum/forum_posts.asp?TID=19892 , …?TID=21200 , …?TID=26072
- Pixelsource (split sword under/over frames) — http://pixelsource.org/Application.html
- Slynyrd Pixelblog 60 (run 'n gun) — https://www.slynyrd.com/blog/2026/1/26/side-view-run-n-gun
- Gridwright: layered characters — https://gridwright.store/blog/layered-pixel-art-character-creator ; modular layering — https://gridwright.store/blog/modular-pixel-art-characters-layering ; attach weapon — https://gridwright.store/blog/attach-weapon-to-character-hand-godot-4
- Neverknights, silhouette readability — https://neverknights.de/en/tutorials/silhouette-readability
- gamedevsuperpowers, silhouette readability — https://gamedevsuperpowers.com/lessons/silhouette-readability
- PoseMy.Art, gun holding poses — https://posemy.art/blog/drawing-gun-holding-poses
- ObsidianTrove aseprite-mcp pixel art guide — https://github.com/ObsidianTrove/aseprite-mcp/blob/main/src/aseprite_mcp/guides/pixel_art.md
- TAM, layer workflow — https://note.com/tamtamgames/n/na0b1852a5e7c?hl=en
- Arend Peter, GameMaker arms — http://guidetogamemaker.com/docs/12_Platformer_CharacterAnimation/2_Arms.html
- Wikipedia: Painter's algorithm — https://en.wikipedia.org/wiki/Painter%27s_algorithm ; Z-order — https://en.wikipedia.org/wiki/Z-order

**AI / ML**
- SpatiaLab (ICLR 2026) — https://arxiv.org/abs/2602.03916
- O-Bench — https://arxiv.org/abs/2508.04059
- Snap spatial intelligence — https://eng.snap.com/spatial_intelligence
- SpatialGenEval — https://arxiv.org/abs/2601.20354
- Text2Space — https://arxiv.org/abs/2604.14641
- Autoregressive Mosaics / AM-Bench — https://arxiv.org/html/2608.30751v2
- PixelBench (pixel-by-pixel) — https://arxiv.org/html/2611.02540v2
- PixelBench (agentic pixel art) — https://arxiv.org/html/2611.20628
- Pixel Art Bench — https://huggingface.co/blog/AINovice2005/pixel-art-bench
- Render-in-the-Loop — https://arxiv.org/html/2604.20730
- LLM4SVG — https://arxiv.org/abs/2412.11102
- Symbolic Graphics Programming — https://arxiv.org/html/2509.05208
- Semantic SVG / VLM hierarchical parsing — https://arxiv.org/html/2609.14657v1
- VODiff — https://openaccess.thecvf.com/content/CVPR2025/html/Liang_VODiff_Controlling_Object_Visibility_Order_in_Text-to-Image_Generation_CVPR_2025_paper.html
- LaRender — https://arxiv.org/abs/2508.07647
- LayerBind — https://arxiv.org/abs/2603.05769
- DreamLayer — https://openaccess.thecvf.com/content/ICCV2025/html/Huang_DreamLayer_Simultaneous_Multi-Layer_Generation_via_Diffusion_Model_ICCV_2025_paper.html
- LayerDiffuse — https://arxiv.org/abs/2402.17113
- LayerD — https://openaccess.thecvf.com/content/ICCV2025/html/Suzuki_LayerD_Decomposing_Raster_Graphic_Designs_into_Layers_ICCV_2025_paper.html
- HanDiffuser — https://openaccess.thecvf.com/content/CVPR2024/papers/Narasimhaswamy_HanDiffuser_Text-to-Image_Generation_With_Realistic_Hand_Appearances_CVPR_2024_paper.pdf
- "Giving a Hand to Diffusion Models" — https://arxiv.org/html/2403.10731v2
- PixelLab API docs — https://api.pixellab.ai/mcp/docs
- Retro Diffusion Layers — https://retrodiffusion.ai/app/guide
- Scenario layers — https://learn.scenario.com/images/vectors-pixel-art-and-layers

**Engine / production systems**
- PixelLab paperdolling spike — https://github.com/Shilo/pixellab-pip/blob/main/docs/pixellab/pixellab-paperdolling-research-spike.md
- PixelLab weapon-firearms.md — https://github.com/Shilo/pixellab-pip/blob/main/skills/pixellab-pip/references/weapon-firearms.md
- PixelKiln PAPERDOLL.md — https://github.com/gfargo/pixelkiln/blob/main/docs/PAPERDOLL.md
- Universal LPC ARCHITECTURE.md — https://github.com/LiberatedPixelCup/Universal-LPC-Spritesheet-Character-Generator/blob/master/ARCHITECTURE.md
- Flare hero_layers.txt — https://github.com/flareteam/flare-game/blob/master/mods/fantasycore/engine/hero_layers.txt
- Terraria WeaponDrawOrder.cs — https://github.com/11NU0/Terraria-1.4.5.8-decomp-recomp/blob/main/_src/Terraria.DataStructures/WeaponDrawOrder.cs
- tModLoader PlayerDrawLayers — https://github.com/tModLoader/tModLoader/blob/1.4.5/patches/tModLoader/Terraria/DataStructures/PlayerDrawLayers.tML.cs
- Starbound StarHumanoid.cpp — https://github.com/OpenStarbound/OpenStarbound/blob/main/source/game/StarHumanoid.cpp ; activeitem.md — https://github.com/OpenStarbound/OpenStarbound/blob/main/doc/lua/activeitem.md
- hitstop player-art-direction.md — https://github.com/wrwcmaster/hitstop/blob/main/docs/player-art-direction.md
- AnyPortrait equipment attach — https://rainyrizzle.github.io/en/AdvancedManual/AD_AttachEquipments.html
- Aseprite layers docs — https://aseprite.org/docs/layers/ ; Cel API — https://aseprite.org/api/cel ; file format — https://github.com/aseprite/aseprite/blob/main/docs/ase-file-specs.md
- Spine slots — https://en.esotericsoftware.com/spine-slots/
- Unity 2D sorting — https://docs.unity.com/en-us/engine/6000.7/manual/unity2d/sprite/sort-sprites/sort-sprites
- Godot CanvasItem — https://docs.godotengine.org/en/stable/classes/class_canvasitem.html
- GameMaker depth — https://manual.gamemaker.io/monthly/en/GameMaker_Language/GML_Reference/Asset_Management/Instances/Instance_Variables/depth.htm
- Tiled layers — https://doc.mapeditor.org/en/stable/manual/layers/
- PixelDoll weapon holstering research — https://github.com/Shilo/PixelDoll/blob/main/docs/research/2026-12-07-weapon-holstering/research-games-opus.md

**Local verification artifacts**
- `%TEMP%\opencode\demo_gunner.py` — the 32×32 gunner build (Figure regions)
- `%TEMP%\opencode\gunner_view.png`, `gunner_1x.png` — render + 1× + silhouette
- Research notes behind this file: `%TEMP%\opencode\research-layering-artist.md`, `research-layering-ai.md`, `research-layering-engine.md`
