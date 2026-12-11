## DejaFix (error memory)

DejaFix is my memory of every error I have already fixed, across all projects (MCP server `dejafix`).

- Before debugging any error (stack trace, failed command, failed build/install/push, HTTP error),
  call `search_past_errors` with the key error lines. If a past fix matches, try it first and tell
  me which project and date it came from.
- After an error is confirmed fixed (the command, test or build now succeeds), call `save_fix` with:
  `project` (repo folder name), `error_message` (the original error), `cause` (root cause),
  `fix` (what solved it, reusable next time) and `commands` (exact commands, one per line).
  Do this without being asked.
- If you reused a fix from DejaFix, call `mark_fix_result` with `worked: true` or `false`.
- Never put secrets in these fields (DejaFix also redacts tokens and keys automatically).
- Keep it quiet: one search before debugging, one save after fixing.
