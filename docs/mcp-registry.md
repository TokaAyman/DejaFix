# Publishing DejaFix to the official MCP Registry

The [MCP Registry](https://registry.modelcontextprotocol.io) is the official catalogue of public MCP
servers (in preview). DejaFix is listed as a **remote-only** server: no package to install, clients
connect to `https://dejafix.onrender.com/mcp`. The listing file is [`server.json`](../server.json) in the
repo root (name `io.github.TokaAyman/dejafix`, version `0.2.0`, description ≤ 100 characters).

The registry only verifies the **namespace**: logging in with GitHub as `TokaAyman` grants
`io.github.TokaAyman/*`. It does not verify the remote URL, which must simply be public.

## Steps (Windows PowerShell, ~5 minutes)

1. Download the publisher into the repo folder:
   ```powershell
   cd D:\documents\DejaFix
   $arch = if ([System.Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -eq "Arm64") { "arm64" } else { "amd64" }; Invoke-WebRequest -Uri "https://github.com/modelcontextprotocol/registry/releases/latest/download/mcp-publisher_windows_$arch.tar.gz" -OutFile "mcp-publisher.tar.gz"; tar xf mcp-publisher.tar.gz mcp-publisher.exe; rm mcp-publisher.tar.gz
   ```
   (`mcp-publisher.exe` is not committed: delete it afterwards or leave it untracked.)
2. Check the file: `.\mcp-publisher.exe validate` (should report no errors).
3. Log in: `.\mcp-publisher.exe login github`. It prints a code; open https://github.com/login/device,
   enter the code, approve as **TokaAyman**. Expect "Successfully logged in".
4. Publish: `.\mcp-publisher.exe publish`. Expect `✓ Server io.github.TokaAyman/dejafix version 0.2.0`.
5. Check the listing:
   ```powershell
   curl.exe "https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.TokaAyman/dejafix"
   ```

macOS/Linux: `brew install mcp-publisher`, then `mcp-publisher validate`, `login github`, `publish`.

## Updating later

Bump the version in `dejafix/__init__.py`, `pyproject.toml` and `server.json` (a test keeps them in
sync), push, then run `mcp-publisher publish` again.

## If something fails

- **Name / namespace error:** the name must start with `io.github.<your GitHub login>/`. If the registry
  insists on lowercase, change `name` to `io.github.tokaayman/dejafix` in `server.json` and in
  `dejafix/discovery.py` (`SERVER_NAME`), then re-run.
- **Description too long:** must be ≤ 100 characters (it is 94).
