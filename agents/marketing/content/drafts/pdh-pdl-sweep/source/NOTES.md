# pdh-pdl-sweep (draft 1, 2026-12-08)
Example short: PDH/PDL sweep, TP1 = EQ, TP2 = other level. Dutch, 75 s, 1080x1920.
Style guide: agents/marketing/trading-short-style-guide.md
The finished draft video is one level up: `../pdh-pdl-sweep_draft.mp4`.

Rebuild: `python3 -I build/make_voice.py` (voice + timing) then `node build/build.mjs` (index.html),
then check, snapshot and render with the HyperFrames launcher (see the hyperframes skill), output to `../pdh-pdl-sweep_draft.mp4`.
Work inside this `source/` folder.
Edit the words in build/script.json, the chart in build/build.mjs.

Known limits of this draft
- Voice is the free macOS voice Xander (placeholder, not the page voice). English terms are spelled out phonetically for it.
- Caption timing is spread evenly inside each sentence, not word-exact.
- The chart is an illustration with made-up candles, not real data.
- The strategy is not tested and is not TradeAim's strategy. The video makes no results claim.
- Disclaimer wording and post text are not decided.
