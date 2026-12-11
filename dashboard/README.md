# DejaFix dashboard

React + Vite + TypeScript + Tailwind v4. No chart library: charts are hand-built HTML/SVG
(colour pair validated for colour-blind safety and contrast in both themes).

```bash
npm install
npm run dev     # http://localhost:5173, proxies /api to the Python server on :8000
npm run build   # outputs to ../dejafix/static, served by FastAPI at /
```
