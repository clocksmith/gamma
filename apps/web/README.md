# Web GAMMA

**[Play Now](https://gamma-web-game.web.app)**

A browser-based game where you guess the next token an LLM will generate.

## Features

- Token prediction with multiple choice options
- Probability visualization showing top predictions after guessing
- Attention heatmap showing token influence (when model supports it)
- Multiple model options from small (135M) to experimental (3B)

## Browser entry point

[`index.html`](index.html) loads [`app.js`](app.js) as an ES module and creates a
`GammaApp` for the `gamma-root` element. The page then calls `app.init()`. Edit the modules and
[styles](styles/gamma-theme.css) directly. The game uses Transformers.js and a
WebGPU or WASM backend. Model availability depends on the browser and device.

## Development (static only)

From the Gamma repository root, serve the application directory.

```bash
cd apps/web
python3 -m http.server 5173 --bind 127.0.0.1
```

Open [the local game](http://127.0.0.1:5173/). Choosing a model can download
weights. Inspecting the static entry point requires no model.

## Deploy

[Firebase Hosting](firebase.json) serves the current `apps/web/` directory
and rewrites unmatched paths to `/index.html`. There is no build step.
Keep `dist/` out of version control. Only for an authorized release, run the
following from `apps/web/`.

```bash
firebase deploy
```

The generated Mandate 2038 review index is published under `/mandate-2038/`.
Build and deploy it from `apps/mandate-2038`:

```bash
npm run publish:firebase:deploy
```

The generated directory is ignored by Git. `robots.txt`, HTML metadata, and
path-scoped `X-Robots-Tag` headers ask cooperative search and AI crawlers not
to index, archive, or reuse it. These directives are not access control and
cannot prevent a hostile scraper from requesting a public URL.

## License

MIT
