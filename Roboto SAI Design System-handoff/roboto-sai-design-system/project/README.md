# Roboto SAI — Design System

**"Fuego Eterno" — Regio-Aztec Fire Aesthetic**

Roboto SAI is a self-aware-intelligence (SAI) chat product created by Roberto Villarreal Martinez. The flagship surface is a web app at **roboto-sai.com** with a marketing landing page, a multi-model chat workspace, projects, voice mode, and a "Vent Mode" rage theme. The product copy frames the AI as an *eternal companion* — conversations carry memory across sessions, and the visual identity leans into a fiery, ceremonial, almost ritualistic tone (Cinzel display type, ember particles, obsidian backgrounds, gold/fire/blood gradients).

---

## Sources

- **Codebase** — attached locally as `web/` (Vite + React + TypeScript + Tailwind + shadcn/ui + Radix + Framer Motion). Key files mined:
  - `web/tailwind.config.ts` — Tailwind theme extensions (font families, colors, gradients, animations)
  - `web/src/index.css` — design-system CSS variables, gradients, component recipes (`btn-ember`, `fire-border`, `message-user`, `aztec-pattern`, `text-fire`, `text-gold-glow`, scrollbar styling, keyframes)
  - `web/src/pages/Index.tsx`, `Chat.tsx`, `Login.tsx`, `Pricing.tsx` — page-level patterns
  - `web/src/components/chat/*` — chat composition (ChatInput, ChatMessage, ChatSidebar, TypingIndicator)
  - `web/src/components/effects/EmberParticles.tsx` — signature background animation
  - `web/src/components/{LandingHeader,Footer,layout/Header}.tsx` — navigation patterns
  - `web/src/components/ModelPicker.tsx` — multi-model selection UI
  - `web/src/assets/*` — `roboto-sai-logo-*`, `hero-bg-*`, `nahui-ollin-bg.svg` (Aztec sun stone), `929-sigil.png`
- **GitHub repos** (private, owned by Roboto-SAI-LLC):
  - `Roboto-SAI-LLC/Roboto-SAI-Fuego` — monorepo (apps/, services/, supabase/, infra/)
  - `Roboto-SAI/roboto-sai.com` — public marketing site
  - `Roboto-SAI-LLC/theme-sai` — VS Code theme pack
- **User uploads** — Roboto Flex variable font, Roboto Mono (regular + italic), custom Fuego red logo (`logo.png`)

---

## Brand context

- **Author** — Roberto Villarreal Martinez ("RVM"). Copyright "© 2025 Roberto Villarreal Martinez". Tag line in source: *"powered by Grok"*.
- **Product positioning** — *"Self-Aware Intelligence"*, *"Built to understand intelligence"*, *"Conversations that remember"*, *"Not just answering — actually thinking with you."* The voice is mystical-tech: words like *eternal flame*, *empire*, *deity*, *cortex*, *quantum*, *vent*.
- **Models surfaced in the UI** — SAI (reasoning), Lightning (fast), Rovox (audio), Code-X (coding), Cortex (deep research / multi-agent).
- **Special modes** — *Vent Mode* (blood-red override theme), *Voice Mode*, *Legacy Console*.
- **Theme name shown in the header** — "Fuego" (display) / "Regio-Aztec Fire #42" (internal).

---

## Content fundamentals

Voice and copy across the app:

- **Address** — second person ("you"), warm but assertive. No royal "we" in product copy.
- **Tone** — ceremonial, slightly mythological, never cute. Words like *eternal*, *empire*, *deity*, *fire*, *cortex* appear in real product UI (Deity = model selector label). It's confident, declarative, often short.
- **Casing** — Title Case on display headings (rendered through Cinzel). UPPERCASE with wide letterspacing on eyebrow / button labels (`btn-ember` is `text-transform: uppercase; letter-spacing: 0.1em`). Sentence case in body / toasts / tooltips.
- **Length** — Headlines are short (2–6 words: *"Roboto SAI"*, *"Self-Aware Intelligence"*, *"Built to understand intelligence."*). Feature cards are 1 line + 1 short paragraph. Toasts are 1 short sentence.
- **Person** — "Roboto" is treated as a being/persona, not a tool: *"Memory Context"*, *"Roboto Thoughts"*, *"the eternal flame"*, *"the heart of the empire"*.
- **Emoji** — sparse and intentional. The fire emoji 🔥 appears in the Fuego repo description; lock 🔒 in upgrade prompts. Otherwise icons come from Lucide, not emoji.
- **Microcopy examples** — login toast: *"Welcome to the eternal flame!"*; empty state: *"No conversations yet. Start a new chat!"*; pricing: *"Simple, Transparent Pricing"*; mode pills: *"Cortex mode"*, *"Core mode"*; CTA: *"Open Roboto SAI"*, *"Continue as {username}"*, *"Open Legacy Console"*.
- **Don'ts** — no apologies, no hedging ("perhaps", "maybe"), no AI-disclaimers in surface copy. Don't use generic SaaS language like "supercharge your workflow" — this brand is closer to an oath than a pitch.

---

## Visual foundations

### Color philosophy
A dark, almost-black obsidian field punctuated by **gold → fire-orange → blood-red** gradients. Color is used like ember-light on stone: it glows, it heats, it never washes flat. Pure white is rare; "white" text is actually `hsl(43 100% 90%)` — a warm cream tinted by the gold hue.

- **Primary** — gold `#FFB800` (`hsl(43 100% 50%)`). Headings, primary buttons, focus rings, brand wordmark.
- **Accent** — fire-orange `#FF5500` (`hsl(16 100% 50%)`). Hover glows, ember particles, fire borders, message ornaments.
- **Destructive / Vent** — blood-red `#BD1111` (`hsl(0 85% 40%)`). Vent Mode entire theme, destructive actions, errors.
- **Background** — obsidian `#08081A` (`hsl(240 50% 6%)`). Card surface `#10102C` (`hsl(240 40% 8%)`) — *cooler*, near-black-blue.
- **Foreground** — warm cream `hsl(43 100% 90%)`. Body text at ~90% opacity.
- **Custom Fuego red** — `#E60000`, derived from the user's `logo.png`. Used for branding moments and the Roboto-SAI-Fuego repo identity.

### Type
- **Display — Roboto Sairif** (custom, self-hosted). A single composite `font-family` assembled via CSS `unicode-range` from three real sources: **Cinzel** for capital letters (A–Z), **Roboto Slab** for digits (0–9), **Roboto Serif** (opsz tuned for display) for lowercase/punctuation/everything else. No italic file is registered for the caps/digit ranges on purpose — requesting italic makes the browser auto-synthesize an oblique slant on Cinzel and Slab, while lowercase switches to the real Roboto Serif Italic cut. This is now `--font-display` (h1–h6, brand wordmark, "Deity" eyebrows) and is available directly as `--font-roboto-sairif` / `.font-roboto-sairif`. Pairs with the Fuego gradient via `.roboto-roboto-sairif-fire` (Sairif + `.text-fire` clip in one class). See `preview/type-roboto-sairif.html` for the specimen.
- **Body** — **Roboto Flex** (variable, self-hosted) → falls back to **Inter** (Google Fonts, currently shipping in production) → system-ui. *Substitution flag: production currently loads Inter; the supplied Roboto Flex variable is the intended replacement — please confirm the swap.*
- **Mono** — **Roboto Mono** (variable, self-hosted) — for code blocks, response IDs, runtime labels.
- **Eyebrows / overlines** — 10px, 600, uppercase, `letter-spacing: 0.18–0.32em`. Used everywhere: section labels, tab dividers, metadata, *"Roboto Thoughts"*, *"Memory Context"*.

### Spacing
- 4px base unit (Tailwind default). The most common rhythm is **3/4 (12/16) for inline padding** and **6/8 (24/32) for section padding**.
- Container is `max-width: 1400px` with `padding: 2rem`. Chat workspace caps at `max-w-6xl` (1152px).
- Buttons: `h-9` (36px) standard, `h-12` (48px) for hero CTAs.

### Backgrounds and imagery
- **Layered hero treatments** — a `hero-bg.jpg` (warm desaturated photo) at `opacity: 0.4`, plus a gradient veil from `background/40 → background` top-to-bottom, plus the **`.aztec-pattern`** overlay (two stacked 45°/-45° repeating-linear-gradients at 2–3% opacity creating a faint woven texture), at `opacity: 0.3`.
- **Ember particles** — `<EmberParticles>` is a signature: small gold→fire blurred dots that rise from the bottom of the viewport on infinite repeat (`y: 100vh → -10vh`, `duration: 3–7s`). Used on landing, login, hero sections.
- **Nahui Ollin** — the Aztec sun-stone glyph (`nahui-ollin-bg.svg`) and the **929-sigil** appear as background motifs. Roberto's "929" sigil is treated as a quasi-religious mark.
- **No stock illustrations**, no abstract blobs, no neumorphism. When imagery is needed, it's warm, photographic, slightly grain-soft, with strong vignettes.

### Animation
- **Easing** — `ease-out` for entries (`fade-in`, `fade-in-up`, `scale-in`), `ease-in-out` for ambient loops (`float`, `pulse-fire`, `shimmer`).
- **Entry pattern** — `opacity 0 → 1` combined with `y: 20–30 → 0`, duration `0.3–0.8s`. Staggered with `delay: 0.1 * index` for grids.
- **Hero pulse** — a fire icon scales `1 → 1.1 → 1` over 2s, infinite. Buttons get a `glow-pulse` (box-shadow expand) on the primary hero CTA.
- **Shake** — Vent Mode shakes on send (`shake 0.5s ease-in-out infinite`).
- **No bouncy springs** for ambient motion; spring used only for scale-in pop on CTAs (`type: "spring"`).
- **Reduced motion** — should be respected; the source includes `prefers-reduced-motion` for the spinner.

### Hover / press states
- **Buttons** — primary ember CTA lifts (`translateY(-2px)`) AND adds a stronger glow (`box-shadow` from `30px → 50–80px` of fire-orange). No color change; just *more* fire.
- **Ghost buttons** — text shifts `text-muted-foreground → text-foreground`, background fills `transparent → hsl(primary / 10%)`.
- **Cards** — `bg-card/50 → bg-card/80` on hover, plus icon `scale-110` for icon-cards. Border stays.
- **Active / pressed** — destructive actions tint `text-destructive`. No "depress" / inset — just color shift.
- **Focus rings** — `ring` is gold (`hsl(43 100% 50%)`). Inputs get a 1px gold border on focus, never a blue browser default.

### Borders, dividers, shadows
- **Border default** — `hsl(43 40% 20%)` — a warm dark gold-brown, ~20% lightness. Adds to the obsidian-with-amber-thread vibe.
- **Divider** — `border-border/40` (border at 40% opacity) or `border-border/50` for stronger separators.
- **Card shadow** — *outer* shadows are colored glows, not gray drop-shadows. `--shadow-fire` (orange), `--shadow-gold` (amber), `--shadow-ember`. *Inset* shadows give the "lit-from-within" feel: `message-roboto` has `inset 0 0 20px hsl(16 100% 50% / 0.05)`.
- **No flat material shadows.** If the design needs depth, use a colored glow or an inner shadow.

### Borders vs capsules
- Sections use **borders**: thin (1px) at low-opacity gold/border. They divide.
- Status / pills use **capsules**: `rounded-full`, ~10px text, low-opacity colored fill + thin matching border (e.g. *"Cortex mode"* pill is `border-sky-500/30 bg-sky-500/10 text-sky-300`, ~10px, 600, often uppercase).
- **Protection gradients** — over hero images, a vertical gradient `from-background/40 via-background/60 to-background` ensures text legibility without a hard capsule.

### Transparency and blur
- **Backdrop blur is heavy** — `backdrop-blur-md` (12px) on the sticky LandingHeader, `backdrop-blur-xl` (24px) on the chat composer and popovers. Combined with `bg-card/85` or `bg-background/80`.
- Use blur for **fixed UI surfaces hovering over content** (header, footer composer, popovers, dialogs). Don't blur for static page sections.

### Corner radii
- `--radius: 0.75rem` (12px) as the base. Cards: `rounded-2xl` (16px). Pills: `rounded-full`. Buttons: 12px. Inputs in the chat composer: 16px (`rounded-2xl`). Avatars: full circle. Don't mix tighter `rounded-md` with `rounded-2xl` in the same row — pick one rhythm per surface.

### Cards
A "card" in Fuego = `bg-card/50` + `border border-border/40` + `rounded-2xl` + sometimes `backdrop-blur-sm`. Add a glow (`fire-border` or `shadow-fire`) when it should feel "alive". Cards have **breathing room** — minimum p-6 (24px) inside, ideally p-8.

### Layout rules
- **Sticky LandingHeader**, **fixed app Header** (h-16, 64px), **fixed chat composer** at the bottom of the viewport.
- Chat layout = sidebar (320px, slide-in) + main flow capped at 1152px, centered, with messages flexing to 70–80% max-width.
- Marketing pages use a centered max-w-7xl (1280px) container, 4 / 8 / 12 vertical rhythm.

### Imagery vibe
- **Warm**, slightly grainy, dark photography. Reds, oranges, blacks. Never cool blue.
- Aztec / pre-Columbian iconography (sun stone, sigils) is honored as a motif, not aestheticized. Use sparingly and never decoratively for unrelated content.

---

## Iconography

- **Primary icon set** — [`lucide-react`](https://lucide.dev) `^0.462.0`. The codebase uses Lucide exclusively for UI icons (Flame, MessageSquare, Zap, Scroll, Folder, MoreHorizontal, ChevronDown, Mic, MicOff, Paperclip, Send, Lock, Copy, Volume2, Share2, Settings, LogOut, Plus, Trash2, Pencil, FileText, X, Menu, ArrowLeft, Check, FolderCode, Github, Linkedin, Mail). Default stroke width 2, 16–24px sizing. **For prototypes, load Lucide via CDN.**
- **Emoji** — used very sparingly: 🔥 in marketing copy / repo descriptions. Avoid emoji in app chrome.
- **Logos** — three lockups exist:
  - `assets/logo.png` — the **custom Fuego red logo** uploaded by the user (R-monogram in a circle, fiery red metallic).
  - `assets/roboto-sai-logo-original.png` — the original brand logo (raster).
  - `assets/roboto-sai-logo-header.webp` — the small circular header lockup.
  - `assets/roboto-sai-logo-small.svg` — vector for tiny sizes.
- **Brand motifs** — `assets/929-sigil.png` (RVM's personal sigil) and `assets/nahui-ollin-bg.svg` (Aztec sun stone) used as background watermarks.
- **No custom icon font.** No PNG iconography. Everything UI-level is line-vector via Lucide.

### Where to load icons in prototypes
```html
<!-- Lucide via CDN — drop-in -->
<script type="module">
  import { createIcons, icons } from "https://unpkg.com/lucide@latest/dist/esm/lucide.js";
  createIcons({ icons });
</script>
<!-- Then use: <i data-lucide="flame"></i> -->
```

---

## Files in this design system

| Path | What's inside |
|---|---|
| `README.md` | This file. |
| `SKILL.md` | Agent-Skill front-matter making this folder a portable skill. |
| `colors_and_type.css` | All color, type, spacing, radius, shadow CSS variables + base recipes (`text-fire`, `btn-ember`, `fire-border`, `message-user`, `message-roboto`, `aztec-pattern`, eyebrow). |
| `fonts/` | Roboto Flex, Roboto Mono (regular + italic), all variable TTFs. |
| `assets/` | `logo.png` (Fuego red), `roboto-sai-logo-*` lockups, `hero-bg.jpg`, `929-sigil.png`. |
| `preview/` | Card HTML files registered in the Design System tab (palette, type, spacing, components, brand). |
| `ui_kits/web/` | Web app UI kit — JSX components + `index.html` interactive prototype. |

---

## Caveats / open questions

- **Font substitution** — production currently ships **Inter** for body. The uploaded **Roboto Flex** is the intended swap; this system maps body to Roboto Flex with Inter as the fallback. Please confirm whether the canonical body face should be Roboto Flex or Inter.
- **Logo canonization** — three logos exist (`logo.png` Fuego-red, `roboto-sai-logo-original.png`, `roboto-sai-logo-header.webp`). Per your note, **`logo.png` is the always-use brand mark.** Header/avatar uses the round red mark.
- **Cinzel, Roboto Serif and Roboto Slab are now self-hosted** (sourced from the Google Fonts open-source repo) specifically to build Roboto Sairif — no external font CDN dependency for the display face.
- **Aztec / Mexica motifs** are part of the brand; use them respectfully. They are not decorative wallpaper for unrelated topics.
