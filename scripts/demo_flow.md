# Live demo flow (exact steps)

## 10 minutes before

1. Open https://dejafix.onrender.com and wait for the dashboard (wakes the free instance, ~50 s).
   Check: tiles show 17 fixes / 6 projects / 17 repeats / ≈ 6.2 h (measured on 11 repeats). If you see other numbers, someone
   added entries; a restart re-seeds (Render dashboard → Manual Deploy → Restart).
2. In a terminal: `curl https://dejafix.onrender.com/health` → `{"status":"ok",...}`.
3. Claude Code: `claude mcp list` shows `dejafix` connected (local stdio or the remote URL).
   For the live "save" moment use the **remote** server so the public dashboard updates:
   `claude mcp add --transport http --scope user dejafix-demo https://dejafix.onrender.com/mcp`
4. Have three windows ready: browser (dashboard, light mode, 100% zoom), Claude Code (or claude.ai
   with the DejaFix connector), and this script.
5. Prepare a scratch folder `new-landing-page/` (any folder name works as the "new project").

## The flow (about 2 minutes on screen)

| # | Do | Expect |
|---|---|---|
| 1 | Show the dashboard top tiles | 17 fixes, 6 projects, **17 repeats caught, ≈ 6.2 h saved** (say these are example numbers: the demo data and its timings are fictional) |
| 2 | Point at **Repeat offenders** | `git@gitlab.com: Permission denied (publickey)` **4×** across shop-api → ml-notebook → chat-bot → portfolio-site |
| 3 | In Claude (in `new-landing-page/`), paste: *"git push fails: `git@gitlab.com: Permission denied (publickey). fatal: Could not read from remote repository.`"* | Claude calls **`search_past_errors`** by itself and answers with the ssh-agent fix + commands, citing **shop-api** |
| 4 | Say: *"that worked, thanks"* | Claude calls **`save_fix`** (project `new-landing-page`) and **`mark_fix_result`** |
| 5 | Switch to the dashboard (no refresh) | Toast **"Déjà vu! Repeat caught in new-landing-page — Reused the fix from shop-api"**, live feed item "just now", Repeats caught **18**, offenders bar **5×** |
| 6 | Click the SSH offender | Drawer: error, root cause, fix, **Copy commands**, "Seen 5 times" with every project and AI client |
| 7 | Type `CORS policy blocked` in the search box | Ranked results with highlighted words |
| 8 | (Optional) In Claude: *"save this fix: curl failed with Authorization: Bearer ghp_…"* (a **fake** token: `ghp_` + 36 random letters/digits) | `save_fix` reports **"Redacted N secret(s)"**; the drawer shows `[REDACTED]` |

## Fallbacks

- **Claude doesn't call the tool on its own:** say *"check DejaFix first"*. (Show the `instructions`
  in the MCP Inspector afterwards if asked.)
- **Live feed doesn't move:** the badge says "Live (polling)" → wait 3 s; or refresh.
- **Render asleep or down:** run locally: `DEJAFIX_DB=demo.db dejafix seed --reset && DEJAFIX_DB=demo.db dejafix serve`,
  then use http://localhost:8000 and `claude mcp add --transport http dejafix-local http://localhost:8000/mcp`.
- **No AI client available:** trigger the same live moment from a terminal:
  `dejafix --api https://dejafix.onrender.com add -p new-landing-page -e "git@gitlab.com: Permission denied (publickey)." -c "key not loaded" -f "ssh-add"`

## After the demo

Restart the Render service to wipe demo writes (data re-seeds automatically).
