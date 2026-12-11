"""Realistic demo history: 5 projects over the last ~4 months.

Repeats are written with *different* raw text each time (repo names, paths, ports,
timestamps) so the demo also proves the fingerprinting works on real variation.
No real secrets anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .store import Store


@dataclass(frozen=True)
class Entry:
    days_ago: float
    project: str
    error: str
    cause: str
    fix: str
    commands: str | None = None
    tags: str = ""
    client: str = "claude-code"
    worked: bool | None = None


SSH_FIX = ("The SSH key was not loaded into ssh-agent (or not added to GitLab). Load the key, make sure "
           "the public key is in GitLab > Preferences > SSH Keys, then test the connection.")
SSH_CMDS = ('eval "$(ssh-agent -s)"\nssh-add ~/.ssh/id_ed25519\nssh -T git@gitlab.com')

REMOTE_FIX = ("The remote URL pointed at the wrong namespace / repo name (GitLab says 'not found' instead "
              "of 403 for private repos). Copy the clone URL from the GitLab project page and reset origin.")
REMOTE_CMDS = "git remote -v\ngit remote set-url origin git@gitlab.com:<group>/<repo>.git\ngit push -u origin main"

REJECT_FIX = "The remote had commits I did not have locally. Rebase on top of the remote branch, then push."
REJECT_CMDS = "git pull --rebase origin main\ngit push origin main"

PROTECTED_FIX = ("'main' is a protected branch on GitLab and I was only Developer. Push to a feature branch "
                 "and open a merge request (or ask a Maintainer to allow push in Settings > Repository > "
                 "Protected branches).")
PROTECTED_CMDS = "git switch -c fix/<topic>\ngit push -u origin fix/<topic>"

CORS_FIX = ("The API did not allow the Vite dev origin. Add CORS middleware with the exact frontend origin "
            "(scheme + host + port), not '*', when credentials are used.")
CORS_CMDS = ("app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:5173'], "
             "allow_credentials=True, allow_methods=['*'], allow_headers=['*'])")

PORT_FIX = "Another container (an old compose stack) still held the port. Find it and stop it, or remap the port."
PORT_CMDS = "docker ps --filter publish=<port>\ndocker stop <container>\n# or change ports: '5433:5432'"

VENV_FIX = "Packages were installed globally but the script ran with the venv Python (or vice versa). Activate the venv and reinstall."
VENV_CMDS = ".venv\\Scripts\\activate\npip install -r requirements.txt"

PS_FIX = "PowerShell execution policy blocks Activate.ps1. Allow local scripts for the current user only."
PS_CMDS = "Set-ExecutionPolicy -Scope CurrentUser RemoteSigned"

ENV_FIX = "The .env file was never created on this machine. Copy .env.example and fill the value; load it with python-dotenv."
ENV_CMDS = "cp .env.example .env"

NPM_FIX = "A dependency pinned an older React peer range. Install with legacy peer deps, then upgrade the offending package."
NPM_CMDS = "npm install --legacy-peer-deps\nnpm ls react"

ENTRIES: list[Entry] = [
    # --- The GitLab saga: same setup errors, different projects, months apart ---------------
    Entry(118, "shop-api", "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository.\n\nPlease make sure you have the correct access rights\nand the repository exists.",
          "New laptop: SSH key existed but was not added to ssh-agent or to GitLab.", SSH_FIX, SSH_CMDS, "gitlab,ssh", worked=True),
    Entry(117.8, "shop-api", "remote: The project you were looking for could not be found or you don't have permission to view it.\nfatal: repository 'https://gitlab.com/samdev/shop-api.git/' not found",
          "Typo in the GitLab namespace in the remote URL.", REMOTE_FIX, REMOTE_CMDS, "gitlab,remote"),
    Entry(117.5, "shop-api", "To gitlab.com:samdev/shop-api.git\n ! [rejected]        main -> main (fetch first)\nerror: failed to push some refs to 'gitlab.com:samdev/shop-api.git'\nhint: Updates were rejected because the remote contains work that you do not have locally.",
          "GitLab created the repo with a README commit, so local main was behind.", REJECT_FIX, REJECT_CMDS, "gitlab,push"),
    Entry(116, "shop-api", "remote: GitLab: You are not allowed to push code to protected branches on this project.\nTo gitlab.com:team-x/shop-api.git\n ! [remote rejected] main -> main (pre-receive hook declined)",
          "main is protected; my role was Developer.", PROTECTED_FIX, PROTECTED_CMDS, "gitlab,permissions"),

    Entry(64, "ml-notebook", "git@gitlab.com: Permission denied (publickey).\r\nfatal: Could not read from remote repository.\r\n\r\nPlease make sure you have the correct access rights and the repository exists.",
          "Fresh WSL install, ssh-agent not running.", SSH_FIX, SSH_CMDS, "gitlab,ssh,wsl", client="cursor", worked=True),
    Entry(63.9, "ml-notebook", "remote: The project you were looking for could not be found or you don't have permission to view it.\nfatal: repository 'https://gitlab.com/sam-rivera/ml-notebook.git/' not found",
          "Remote used the old username after I renamed my GitLab account.", REMOTE_FIX, REMOTE_CMDS, "gitlab,remote", client="cursor"),
    Entry(63.7, "ml-notebook", "To gitlab.com:sam-rivera/ml-notebook.git\n ! [rejected]        main -> main (fetch first)\nerror: failed to push some refs to 'gitlab.com:sam-rivera/ml-notebook.git'\nhint: Updates were rejected because the remote contains work that you do not have locally.",
          "Initialised repo on GitLab with a license file.", REJECT_FIX, REJECT_CMDS, "gitlab,push", client="cursor"),

    Entry(9, "chat-bot", "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository.\nPlease make sure you have the correct access rights\nand the repository exists.",
          "Work machine uses a different key file (id_rsa_work).", SSH_FIX, SSH_CMDS + "\n# ~/.ssh/config: IdentityFile ~/.ssh/id_rsa_work", "gitlab,ssh", worked=True),
    Entry(8.9, "chat-bot", "remote: GitLab: You are not allowed to push code to protected branches on this project.\nTo gitlab.com:acme/chat-bot.git\n ! [remote rejected] main -> main (pre-receive hook declined)\nerror: failed to push some refs to 'gitlab.com:acme/chat-bot.git'",
          "Company repo protects main; must use merge requests.", PROTECTED_FIX, PROTECTED_CMDS, "gitlab,permissions"),
    Entry(8.8, "chat-bot", "To gitlab.com:acme/chat-bot.git\n ! [rejected]        main -> main (fetch first)\nerror: failed to push some refs to 'gitlab.com:acme/chat-bot.git'\nhint: Updates were rejected because the remote contains work that you do not have locally.",
          "Teammate pushed while I was working.", REJECT_FIX, REJECT_CMDS, "gitlab,push", client="antigravity"),
    Entry(2, "portfolio-site", "git@gitlab.com: Permission denied (publickey).\nfatal: Could not read from remote repository.",
          "Cloned with SSH on a machine that only had HTTPS credentials.", SSH_FIX, SSH_CMDS, "gitlab,ssh", client="claude-desktop"),
    Entry(1.9, "portfolio-site", "remote: GitLab: You are not allowed to push code to protected branches on this project.\nTo gitlab.com:samdev/portfolio-site.git\n ! [remote rejected] main -> main (pre-receive hook declined)",
          "Forgot main is protected by default on new GitLab projects.", PROTECTED_FIX, PROTECTED_CMDS, "gitlab"),

    # --- Python / venv ---------------------------------------------------------------------
    Entry(115, "shop-api", "Traceback (most recent call last):\n  File \"C:\\Users\\sam\\code\\shop-api\\app\\main.py\", line 3, in <module>\n    from dotenv import load_dotenv\nModuleNotFoundError: No module named 'dotenv'",
          "Ran uvicorn with the system Python instead of the venv.", VENV_FIX, VENV_CMDS, "python,venv", worked=True),
    Entry(60, "ml-notebook", "Traceback (most recent call last):\n  File \"/home/sam/ml-notebook/train.py\", line 11, in <module>\n    from dotenv import load_dotenv\nModuleNotFoundError: No module named 'dotenv'",
          "Jupyter kernel pointed at the global interpreter.", VENV_FIX, VENV_CMDS + "\npython -m ipykernel install --user --name ml-notebook", "python,venv,jupyter", client="cursor"),
    Entry(20, "infra-scripts", "Traceback (most recent call last):\n  File \"D:\\work\\infra-scripts\\deploy.py\", line 2, in <module>\n    from dotenv import load_dotenv\nModuleNotFoundError: No module named 'dotenv'",
          "New terminal tab, venv not activated.", VENV_FIX, VENV_CMDS, "python,venv"),
    Entry(114.5, "shop-api", "File C:\\Users\\sam\\code\\shop-api\\.venv\\Scripts\\Activate.ps1 cannot be loaded because running scripts is disabled on this system. For more information, see about_Execution_Policies at https:/go.microsoft.com/fwlink/?LinkID=135170.",
          "Windows default execution policy is Restricted.", PS_FIX, PS_CMDS, "windows,powershell,venv", worked=True),
    Entry(19.5, "infra-scripts", "File D:\\work\\infra-scripts\\.venv\\Scripts\\Activate.ps1 cannot be loaded because running scripts is disabled on this system. For more information, see about_Execution_Policies at https:/go.microsoft.com/fwlink/?LinkID=135170.",
          "Same Windows execution policy on the new PC.", PS_FIX, PS_CMDS, "windows,powershell"),
    Entry(58, "ml-notebook", "ERROR: Cannot install pandas==2.2.3 and numpy==2.1.0 because these package versions have conflicting dependencies.\nERROR: ResolutionImpossible: for help visit https://pip.pypa.io/en/latest/topics/dependency-resolution/",
          "Pinned numpy outside the range the pandas wheel supports.", "Unpin numpy and let pip choose a compatible version, then freeze again.",
          "pip install pandas==2.2.3 numpy\npip freeze > requirements.txt", "pip,numpy", client="cursor", worked=True),
    Entry(57, "ml-notebook", "pip._vendor.urllib3.exceptions.SSLError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1006)",
          "University network proxy re-signs TLS traffic.", "Point pip at the proxy CA bundle instead of disabling verification.",
          "pip config set global.cert C:\\certs\\campus-ca.pem", "pip,ssl,proxy"),

    # --- Web / CORS --------------------------------------------------------------------------
    Entry(112, "shop-api", "Access to fetch at 'http://localhost:8000/api/products' from origin 'http://localhost:5173' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present on the requested resource.",
          "FastAPI had no CORS middleware.", CORS_FIX, CORS_CMDS, "cors,fastapi,vite", worked=True),
    Entry(40, "portfolio-site", "Access to fetch at 'http://127.0.0.1:3001/contact' from origin 'http://localhost:5173' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present on the requested resource.",
          "Express contact endpoint missing cors().", CORS_FIX.replace("Add CORS middleware", "Add the cors() middleware"),
          "npm install cors\napp.use(cors({ origin: 'http://localhost:5173' }))", "cors,express", client="claude-desktop"),
    Entry(6, "chat-bot", "Access to fetch at 'http://localhost:8080/v1/chat' from origin 'http://localhost:5174' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present on the requested resource.",
          "Vite picked port 5174 because 5173 was busy, so the allow-list did not match.", CORS_FIX, CORS_CMDS.replace("5173", "5173', 'http://localhost:5174"), "cors,vite"),

    # --- Docker / ports ----------------------------------------------------------------------
    Entry(100, "shop-api", "Error response from daemon: driver failed programming external connectivity on endpoint shop-db (3f2a9c1b7d4e): Bind for 0.0.0.0:5432 failed: port is already allocated",
          "Old postgres container from another project still running.", PORT_FIX, PORT_CMDS, "docker,postgres", worked=True),
    Entry(33, "infra-scripts", "Error response from daemon: driver failed programming external connectivity on endpoint infra-redis (9b81ce02aa17): Bind for 0.0.0.0:6379 failed: port is already allocated",
          "Local redis service on Windows held 6379.", PORT_FIX, PORT_CMDS, "docker,redis", client="antigravity"),
    Entry(4, "chat-bot", "Error response from daemon: driver failed programming external connectivity on endpoint chatbot-api (51ad7e9f0c3b): Bind for 0.0.0.0:8080 failed: port is already allocated",
          "Previous `docker compose up` was never stopped.", PORT_FIX, "docker compose down\ndocker compose up -d", "docker"),
    Entry(31, "infra-scripts", "ERROR: failed to solve: failed to compute cache key: failed to calculate checksum of ref 7x1q: \"/requirements.txt\": not found",
          "Docker build context was the repo root but the Dockerfile lives in /docker.", "Run the build from the repo root and pass -f, or fix the COPY path relative to the context.",
          "docker build -f docker/Dockerfile .", "docker,build"),

    # --- Config / env ------------------------------------------------------------------------
    Entry(110, "shop-api", "Traceback (most recent call last):\n  File \"/app/app/db.py\", line 8, in <module>\n    DATABASE_URL = os.environ[\"DATABASE_URL\"]\nKeyError: 'DATABASE_URL'",
          "No .env file on the new machine.", ENV_FIX, ENV_CMDS, "env,config", worked=True),
    Entry(15, "chat-bot", "Traceback (most recent call last):\n  File \"/srv/chat-bot/bot/config.py\", line 14, in <module>\n    DATABASE_URL = os.environ[\"DATABASE_URL\"]\nKeyError: 'DATABASE_URL'",
          "Render service had no env var configured.", "Set DATABASE_URL in the hosting dashboard's environment settings (never commit it).",
          None, "env,deploy", client="claude-code"),

    # --- JS / build --------------------------------------------------------------------------
    Entry(45, "portfolio-site", "npm ERR! code ERESOLVE\nnpm ERR! ERESOLVE unable to resolve dependency tree\nnpm ERR! Found: react@19.0.0\nnpm ERR! Could not resolve dependency:\nnpm ERR! peer react@\"^18.0.0\" from react-helmet-async@2.0.4",
          "react-helmet-async had not declared React 19 support.", NPM_FIX, NPM_CMDS, "npm,react", client="claude-desktop", worked=True),
    Entry(12, "chat-bot", "npm ERR! code ERESOLVE\nnpm ERR! ERESOLVE unable to resolve dependency tree\nnpm ERR! Found: react@19.1.0\nnpm ERR! Could not resolve dependency:\nnpm ERR! peer react@\"^18.2.0\" from @chatscope/chat-ui-kit-react@2.0.3",
          "UI kit pinned React 18 peer range.", NPM_FIX, NPM_CMDS, "npm,react"),
    Entry(44, "portfolio-site", "[vite]: Rollup failed to resolve import \"@/components/Hero\" from \"src/App.tsx\".\nThis is most likely unintended because it can break your application at runtime.",
          "The '@' alias was in tsconfig but not in vite.config.ts.", "Add the same alias to vite.config.ts resolve.alias.",
          "resolve: { alias: { '@': path.resolve(__dirname, 'src') } }", "vite,typescript", client="claude-desktop"),
    Entry(25, "infra-scripts", "fatal: refusing to merge unrelated histories",
          "Local repo and the new GitLab repo had separate initial commits.", "Merge once with --allow-unrelated-histories, then push.",
          "git pull origin main --allow-unrelated-histories", "git"),
    Entry(3, "chat-bot", "TypeError: Cannot read properties of undefined (reading 'map')\n    at MessageList (src/components/MessageList.tsx:18:22)",
          "API returned {data: {...}} but the component expected an array before the fetch resolved.",
          "Default the state to [] and render a loading state until the response arrives.", "const [messages, setMessages] = useState<Message[]>([])", "react,runtime"),
    Entry(0.3, "dejafix", "'\"D:documentsDejaFix.venvScriptsdejafix-mcp.exe\"' is not recognized as an internal or external command, operable program or batch file.",
          "Backslashes in the Windows path were eaten as escape characters before the command ran.",
          "Use forward slashes in the path (Windows accepts them): D:/documents/DejaFix/.venv/Scripts/dejafix-mcp.exe",
          "npx @modelcontextprotocol/inspector D:/documents/DejaFix/.venv/Scripts/dejafix-mcp.exe", "windows,paths,mcp", worked=True),
    Entry(0.2, "dejafix", "'claude' is not recognized as an internal or external command,\noperable program or batch file.",
          "Claude Code CLI is installed in ~/.local/bin, which was not on PATH.",
          "Call it by full path or add C:\\Users\\<you>\\.local\\bin to the user PATH.",
          "C:\\Users\\<you>\\.local\\bin\\claude.exe mcp add dejafix --scope user -- <path-to>/dejafix-mcp.exe", "windows,path,claude-code"),
]


# Measured time-to-fix (minutes) for some entries, keyed by days_ago: the first fix is slow, reuse
# through DejaFix is fast. Entries without a value stay unmeasured (the 15-minute assumption applies).
MINUTES: dict[float, float] = {
    118: 45, 64: 4, 9: 3, 2: 2,        # SSH publickey: 45 min the first time, then minutes
    116: 20, 8.9: 3, 1.9: 2,           # protected branch
    112: 35, 40: 5, 6: 4,              # CORS
    100: 25, 33: 3, 4: 2,              # docker port already allocated
    117.5: 10, 63.7: 2, 8.8: 2,        # push rejected (fetch first)
}


def seed(store: Store, reset: bool = False, now: datetime | None = None) -> int:
    """Insert the demo history. Returns the number of occurrences written."""
    if reset:
        store.reset()
    now = now or datetime.now(timezone.utc)
    ordered = sorted(ENTRIES, key=lambda e: -e.days_ago)  # oldest first so repeats count up
    ids: dict[int, bool | None] = {}
    for i, e in enumerate(ordered):
        jitter = timedelta(minutes=(i * 53) % 150)  # varied times of day, always in the past
        when = (now - timedelta(days=e.days_ago) - jitter).strftime("%Y-%m-%dT%H:%M:%SZ")
        r = store.save_fix(project=e.project, error_message=e.error, cause=e.cause, fix=e.fix,
                           commands=e.commands, tags=e.tags, tool_context=e.client, seen_at=when,
                           minutes_spent=MINUTES.get(e.days_ago))
        if e.worked is not None:
            ids[r.id] = e.worked
    for fix_id, worked in ids.items():
        store.mark_fix_result(fix_id, worked)
    return len(ordered)
