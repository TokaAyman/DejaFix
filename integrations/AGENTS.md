## DejaFix (error memory)

DejaFix is my memory of every error I have already fixed, across all projects (MCP server `dejafix`).

- Whenever I mention an error (stack trace, failed command, failed build/install/push, HTTP error),
  call `search_past_errors` with the key error lines before answering, even if you already know the
  solution. If a past fix matches, try it first and tell me which project and date it came from.
- When the fix is confirmed (I say it worked, or the command, test or build now succeeds), call `save_fix` with:
  `project` (repo folder name), `error_message` (the original error), `cause` (root cause),
  `fix` (what solved it, reusable next time) and `commands` (exact commands, one per line).
  Do this without being asked.
- If I move on without saying whether it worked, ask once: "Did this solve your error? If yes, I'll
  save the fix to DejaFix." Save only if I agree.
- If you reused a fix from DejaFix, pass its id as `repeat_of` in `save_fix`, and call
  `mark_fix_result` with `worked: true` or `false`.
- Never put secrets in these fields (DejaFix also redacts tokens and keys automatically).
- Keep it quiet: one search per error, at most one question, one save.
