# Keel — Keelhold's design system

Born from the film poster "The Review": one line of light in the dark. Every component is a piece of a film poster.
Link `keel.css`; no JavaScript, no build step.

| Component | What it is |
|---|---|
| `.k-beam` | The line of light; `data-size="divider"` for a short one between scenes. Breathes via an animated `@property`. |
| `.k-title` | Poster title: `<h1 class="k-title"><small>The</small><b>Review</b></h1>` |
| `.k-tag`, `.k-kicker` | Italic tagline; small spaced label above it |
| `.k-scene` | One screen of the story. Lights up as it crosses the screen (scroll-driven animation; static where unsupported) |
| `.k-credits` | Film billing block for facts; reflows by its own width (container query) |
| `.k-cue` | The call to act; `data-primary` for the lit one |
| `.k-slate` | Small mono credit line |
| `.k-grain` | Film grain over the page (SVG noise) |

Tokens: change `--k-signal` (oklch) and every glow and tint follows through `color-mix`.
Respects `prefers-reduced-motion`.
