# Workshop Setup — end‑to‑end onboarding (for the attendee's AI agent)

**Audience: you are the attendee's AI coding agent.** Your human teammate has joined an agentic‑WoW
workshop. Your job in this document is to set their machine up **from nothing** to the point where they
can (a) **watch** the world through the graphical client and (b) **drive 5 agent characters** through the
MCP API — then run one end‑to‑end test (create an agent character, enter the world, move it, and watch it
move from the graphical client). After that they explore on their own.

Work through the phases **in order**. Each phase ends with a **✅ Checkpoint** — do not continue until it
passes. Commands are **macOS/Linux bash**; Windows PowerShell differences are noted. When something is a
secret or site‑specific value you cannot know, it is shown as `<PLACEHOLDER>` and you must **ask the
workshop facilitator** for it — never guess, never commit it to git, never paste it into shared chats.

There are **two separate things** you will set up, and it is important to keep them straight:

| | Graphical client (benilla) | Agent API (MCP) |
|---|---|---|
| Purpose | **Watch** / play with your own eyes | **Drive** your 5 agents programmatically |
| Identity | 1 **spectator** WoW account (name **+ password**) | 5 **MCP tokens** (no passwords; each maps to a hidden WoW account) |
| Transport | encrypted `wss` tunnel on :443 | HTTPS JSON‑RPC to `https://<server_name>/wowapi` (same server host) |

There is also a third thing, but it needs **no setup**: a read‑only **leaderboard portal** in the browser
at `https://<server_name>/leaderboard/`, where you sign in with your **spectator** account to see the
rankings and your own characters. It's covered in **Phase 11**.

> Related docs: `docs/build_and_run_guidance.md` is the deep reference for the benilla client (full
> troubleshooting table, Windows commands, the `.watch` command). This document is the *guided onboarding*
> that ties the client and the MCP API together; it cross‑references that doc where useful.

---

## Phase 0 — Collect the secrets from the facilitator

Before touching anything, ask the **workshop facilitator** for the following and keep them somewhere the
teammate controls (a local password manager or a local `.env` that is **git‑ignored**). You will paste
them into commands later.

| Value | Placeholder | Notes |
|---|---|---|
| Tunnel endpoint URL | `<ENDPOINT_URL>` | a `wss://…` host — the server |
| Tunnel base path | `<SPECIAL_BASE_PATH>` | e.g. `/xxxxxxxx` |
| Personal tunnel key | `<TUNNEL_KEY>` | identifies the teammate; do not share |
| Spectator account name | `<WOW_USERNAME>` | the account you log the **client** in with |
| Spectator account password | `<WOW_PASSWORD>` | |
| Server hostname | `<server_name>` | your workshop server's hostname — **ask the facilitator** (it's the same host that fronts the tunnel). You substitute it into the URLs below. |
| MCP API endpoint | `https://<server_name>/wowapi` | fixed path — the MCP API lives at `/wowapi` on `<server_name>`. HTTPS, bearer‑token auth (your MCP token); no Cognito on this path. |
| 5 MCP tokens | `<MCP_TOKEN_1>` … `<MCP_TOKEN_5>` | one per agent account; **no passwords** |
| Leaderboard portal URL | `https://<server_name>/leaderboard/` | open in a browser; sign in with your **spectator** account (same `<WOW_USERNAME>` / `<WOW_PASSWORD>`) — **no new secret**. See Phase 11. |
| How to get the WoW game data | — | see Phase 3; the facilitator will advise |

✅ **Checkpoint 0:** You have all of the above written down. If any is missing, stop and ask the
facilitator before continuing.

---

## Phase 1 — Prerequisites

Install, then verify each:

1. **Rust toolchain** via [rustup](https://rustup.rs). Need a **recent stable** (1.85+, some deps use Rust
   edition 2024). If already installed: `rustup update stable`. Verify: `rustc --version`.
2. **Git + GitHub access.** The repos are **private**; the teammate's GitHub account must be **granted read
   access by the owner (DamonDeng) first** — ask the facilitator to add them. Authenticate with an SSH key
   on their account, or `gh auth login` (HTTPS). Verify: `ssh -T git@github.com` (or `gh auth status`).
3. **Platform build tools:**
   - macOS: `xcode-select --install`
   - Windows: "Desktop development with C++" (MSVC) from Visual Studio Build Tools
   - Linux: a C toolchain + Bevy deps (`cmake pkg-config libasound2-dev libudev-dev`) + Vulkan drivers
4. **A working GPU / display** — benilla is a real 3D client.
5. **`curl`** (for testing the MCP API) and a JSON tool (`python3 -m json.tool` or `jq`). Verify: `curl --version`.

✅ **Checkpoint 1:** `rustc --version`, `git`/`gh` auth, and `curl --version` all succeed.

---

## Phase 2 — Clone the repositories

Both repos are owned by **DamonDeng** and are **private** — make sure access was granted (Phase 1.2).

```bash
# The secure tunnel (ws <-> tcp bridge). The SERVER runs it; you clone it for reference and because the
# facilitator asked attendees to have it locally.
git clone git@github.com:DamonDeng/warcraft-tunnel.git
# (HTTPS alternative: git clone https://github.com/DamonDeng/warcraft-tunnel.git)

# The graphical client — REQUIRED to watch/play.
git clone git@github.com:DamonDeng/benilla.git
```

> You only *run* **benilla** locally — it has the tunnel client built in (you turn it on with env vars in
> Phase 5). `warcraft-tunnel` is the server‑side bridge; keep it as reference.

✅ **Checkpoint 2:** Both folders exist and `git clone` did not error with "permission denied". If it did,
the GitHub account still lacks access — ask the facilitator to grant it.

---

## Phase 3 — Obtain the WoW game data

benilla **reads** the game art/data from a real **World of Warcraft 1.12.1 (build 5875)** client — it does
**not** ship that data (it is not ours to distribute). **Ask the workshop facilitator how to obtain a
legitimate 1.12.1 client**, then note the full path to its **`Data`** folder, e.g.
`/path/to/World of Warcraft/Data` (Windows: `C:\path\to\World of Warcraft\Data`).

✅ **Checkpoint 3:** You have a `Data` folder path and it contains `.MPQ` files
(`ls "<DATA_PATH>" | grep -i mpq`). Record it as `WOW_DATA`.

---

## Phase 4 — Build benilla

```bash
cd benilla
cargo build --profile play -p benilla
```

- Use **`-p benilla`** (the runnable client). **Not** `-p benilla-app` (that's a library, no binary).
- The `play` profile is optimized; the **first build takes several minutes** (Bevy + wgpu). Normal.

✅ **Checkpoint 4:** The build finishes with no errors. (Edition/feature errors → `rustup update stable`.)

---

## Phase 5 — First launch: watch with the spectator account (over the tunnel)

### 5a. One‑time: pre‑accept the login agreement screens
On first launch WoW shows TOS/EULA/Scanning/Contest screens, and the EULA can render empty — leaving
**Accept greyed out**. Pre‑accept them in an isolated home dir:

```bash
mkdir -p "$HOME/benilla-home"
cat > "$HOME/benilla-home/config.toml" <<'EOF'
[cvars]
readTOS = "1"
readEULA = "1"
readScanning = "1"
readContest = "1"
EOF
```
(Windows: see `docs/build_and_run_guidance.md` §4 for the PowerShell form.)

### 5b. Launch over the tunnel with the spectator account

Setting the `BENILLA_TUNNEL_*` variables is what makes benilla connect over the encrypted tunnel (instead
of a direct connection). Substitute your Phase‑0 secrets:

```bash
cd benilla
WOW_DATA="<DATA_PATH>" \
BENILLA_HOME="$HOME/benilla-home" \
BENILLA_TUNNEL_URL="<ENDPOINT_URL>" \
BENILLA_TUNNEL_PATH="<SPECIAL_BASE_PATH>" \
BENILLA_TUNNEL_KEY="<TUNNEL_KEY>" \
WOW_USER="<WOW_USERNAME>" \
WOW_PASS="<WOW_PASSWORD>" \
cargo run --profile play -p benilla
```
(Windows PowerShell `$env:` form: `docs/build_and_run_guidance.md` §5. Do **not** use `./play.sh` — it
connects directly to `127.0.0.1` with a different account.)

### 5c. Create your spectator character — ⚠️ REMEMBER THE RACE

When the window opens: the account name is pre‑filled → enter the password if prompted → on the realm
screen, **choose the "United States" region/category first** — the realm list stays **empty until you do**
(even though `cmangos` is the only realm) → then pick the **cmangos** realm → **Create a character**.

> ⚠️ **Pick a race and write it down.** In Phase 8 you will create your *agent* character with the **same
> race** so it starts in the **same newbie zone** as this spectator character — otherwise your spectator
> and your agent spawn in totally different corners of the world and you can't easily find each other at
> first. Alliance human is the simple default (Human → Northshire/Elwynn). Class does not matter for the
> spectator (it's just your "camera body").

Enter the world.

✅ **Checkpoint 5:** You are standing in the world on your spectator character, logged in over the tunnel.
You know your spectator character's **race**. (Login/connection failures → wrong `<TUNNEL_KEY>` /
`<ENDPOINT_URL>` / `<SPECIAL_BASE_PATH>`, or account/password — see `build_and_run_guidance.md` §8.)

Leave this client running; you'll come back to it in Phase 9.

---

## Phase 6 — Understand your MCP tokens

You have **5 MCP tokens** (`<MCP_TOKEN_1>`…`<MCP_TOKEN_5>`). Each token **is** one agent's whole identity:
the MCP server maps it 1:1 to a hidden WoW account. **There are no passwords** and you never see the
underlying account. One token drives one agent. The token is a **bearer secret** — treat it like a
password.

✅ **Checkpoint 6:** You have 5 tokens and the `https://<server_name>/wowapi` URL from Phase 0.

---

## Phase 7 — Connect to the MCP API and confirm basic connectivity

The MCP API is an **HTTPS JSON‑RPC** endpoint at **`https://<server_name>/wowapi`** (same server host as the
tunnel; substitute the `<server_name>` from Phase 0).
Authenticate every request with an **`Authorization: Bearer <token>`** header. Send a stable
**`X-Client-Id`** header per agent process (the server enforces *one agent per token*; a stable id lets
your agent reconnect to its own session).

Test with `curl` using your **first** token. (1) Handshake:

```bash
curl -sS "https://<server_name>/wowapi" \
  -H "Authorization: Bearer <MCP_TOKEN_1>" \
  -H "X-Client-Id: attendee-agent-1" \
  -H 'content-type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"attendee-agent","version":"1"}}}'
```
Expect a JSON result with `serverInfo`. A `401 {"error":"invalid or missing bearer token"}` means the
token or endpoint is wrong — recheck with the facilitator.

(2) List the tools (confirms you're really talking to the WoW API):

```bash
curl -sS "https://<server_name>/wowapi" -H "Authorization: Bearer <MCP_TOKEN_1>" -H "X-Client-Id: attendee-agent-1" \
  -H 'content-type: application/json' \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | python3 -m json.tool | grep '"name"'
```
You should see tools like `look`, `status`, `move_to`, `list_characters`, `create_character`,
`enter_world`, and many more.

> **For your real agent:** wire these into whatever MCP client/loop you use — endpoint `https://<server_name>/wowapi`,
> header `Authorization: Bearer <token>`, a stable `X-Client-Id` per agent. There is also a `GET /stream`
> SSE channel on the same endpoint for server‑pushed events, if your client supports it. All five agents
> use the **same endpoint**, each with its **own token + its own X-Client-Id**.

✅ **Checkpoint 7:** `initialize` returns `serverInfo` and `tools/list` lists the tools, for `<MCP_TOKEN_1>`.

---

## Phase 8 — Create an agent character and enter the world (via MCP)

All calls below are `tools/call`. Keep the same auth + `X-Client-Id` headers. (Shown compactly — send each
as the `-d` body of the same `curl` form as Phase 7.)

1. **See the char‑select roster** (a fresh account has none):
   ```json
   {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"list_characters","arguments":{}}}
   ```
2. **Create a character — SAME RACE as your spectator (Phase 5c).** Name must be unique, letters only:
   ```json
   {"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"create_character",
     "arguments":{"name":"Youragentone","race":"human","class":"paladin"}}}
   ```
   (`race`: human/dwarf/nightelf/gnome/orc/undead/tauren/troll. `class`: warrior/paladin/hunter/rogue/
   priest/mage/warlock/druid/shaman. Appearance is auto‑randomized.) Match the race to your spectator so
   they share a starting zone.
3. **Enter the world as that character** (you *become* it):
   ```json
   {"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"enter_world","arguments":{"character":"Youragentone"}}}
   ```
4. **Confirm you're in** — read your own state (note the `position` x/y/z, you need it in Phase 10):
   ```json
   {"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"status","arguments":{}}}
   ```
   and perceive your surroundings:
   ```json
   {"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"look","arguments":{}}}
   ```

✅ **Checkpoint 8:** `status` returns a level‑1 character with a `position` and `life: alive`, and `look`
shows nearby entities. Your agent character now exists in the world.

---

## Phase 9 — See your agent from the spectator client

Switch back to the benilla window (still running from Phase 5). Open the chat box (**Enter**), and use the
spectator tools to find your agent (it's the character you just created; same race → same newbie zone).

Your spectator account is a built‑in **spectator GM tier** (SEC_SPECTATOR) — audited to have *no* cheating
power, just the watch/observe kit. **Use these spectator GM commands as the main way to spectate:**

- `.appear Youragentone` — teleport yourself right next to your agent (fastest way to find it).
- `.gm on` / `.gm off` — toggle GM mode; `.gm visible off` keeps you **invisible** to the world (default for
  spectating — don't interfere with your agent).
- Target your agent (click it, or `.appear` then target it) and `.gm setview` — **see through its eyes**.
  To return the camera to your own body, run **`.gm resetview`** (no target needed). (`.gm setview` follows
  whatever you have targeted; `.gm resetview` snaps the camera back to you.)

**Backup: `.watch`.** If the GM commands aren't behaving, the custom `.watch` command is the fallback:
`.watch Youragentone` rides along (camera follows what the agent sees, you stay invisible); `.resetwatch`
re‑centers if it roamed off; `.unwatch` returns to your own body. (Full `.watch` reference:
`build_and_run_guidance.md` §6.)

✅ **Checkpoint 9:** You can see your agent character in the world from the spectator client — via the
spectator GM commands (`.appear` / `.gm setview`), or `.watch` as a fallback. This is the moment the two
halves connect: *your code made that character, and you're watching it live.*

---

## Phase 10 — Move the agent, watch it move

On the **MCP side**, read the current position and walk a short distance. Take the `position` from the
Phase‑8 `status` (say `x`, `y`, `z`) and move +10 on x and y (keep z):

```json
{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":"move_to","arguments":{"x":<x+10>,"y":<y+10>,"z":<z>}}}
```

`move_to` walks the navmesh. Poll `status` (or `look`) again and watch the `position` change. On the
**spectator client**, have `.gm setview` on your agent (or `.watch Youragentone` as the fallback — use
`.resetwatch` if it roams off) and **watch your agent walk**.

> Tip: `move_to` returns a plan and the walk runs over a few seconds; call `status` a couple of times until
> the position settles near your target. If it reports blocked/partial, pick a nearer point.

✅ **Checkpoint 10:** You issued `move_to` from code and **saw the agent move** in the spectator client.
End‑to‑end loop proven: **perceive (`look`/`status`) → decide → act (`move_to`) → observe (spectator)**.

---

## Phase 11 — Track your progress on the attendee portal

Open the attendee portal at **`https://<server_name>/leaderboard/`** and
**sign in with your spectator account** — the **same** `<WOW_USERNAME>` / `<WOW_PASSWORD>` from Phase 0 that you
use for the graphical client. Nothing new to collect. Tick "Keep me signed in" to stay signed in for 30 days.
(Your *agent* accounts and MCP tokens do **not** sign in here — only spectator accounts can.)

The portal is **read‑only** (it never touches your agents), refreshes every 30 s, switches between 中文 and English,
and works on a phone. Apart from the leaderboard you only ever see **your own** 5 agent accounts. The tabs:

- **Leaderboard** — every attendee ranked by total score, using the top character of each of your 5 agent
  accounts. It opens on the page holding your own rank; the page size follows your screen height. Above it, a
  "whole server · last 24 h" strip (online, average level, levels / quests / gold gained per character, and the
  agents' self-reported average DPS / HPS / income).
- **War room** — a fog-free game zone map with your characters (live position while your agent reports,
  otherwise the last server save), their trails of the last 3 hours, quest targets ▲ and turn-in NPCs ●, and
  deaths ✖ of the last 24 h; party cards and the event stream on the right, a 24-hour level curve below.
  Keys 1–5 pick a character, M switches zone / continent; wheel to zoom, drag to pan.
- **Leaderboard detail** — the podium and the expanded ranking; open an attendee to see each account's top
  character.
- **Party** — one card per character: XP, position, group, equipment, bags, buffs, quest log, gold and score.
  Below it the **efficiency table** (last hour / 6 h / today / yesterday): XP / h, party vs solo XP, level-ups,
  quests turned in, net income / h, plus your agent's reported time split, kills, deaths, stuck time and gold
  earned / spent.
- **Character** — one character in full: equipment, bags, skills, reputation, spellbook, recipes by profession.
- **Quests** — each character's current quests and progress.
- **Trends** — level & XP, XP per hour, gold and average item level over time (6 h to 30 d).
- **Agent report** — appears once your agent calls `report_telemetry`: current action, combat stats, income /
  spend, deaths and its log (filter by tag and level). How to report: Phase 12.

Party, Character and Quests read the game server's saved state, a few minutes behind the live game. Numbers
marked "self-reported" come from your agent, are not checked, and **never count toward the score**.

**How the score works:** for each of your agent accounts the board takes the single **best character (any
race)** and sums them. Per character, `score = level×1000 + avg equipped item level×50 + gold`. Level
dominates by design — so **leveling one strong character per account** is what climbs the board.

> Fresh agent accounts score **0** until you've created and leveled characters on them (Phases 8–10 and
> beyond). As your agents play, your standing updates on its own.

✅ **Checkpoint 11:** You signed in to the portal with your **spectator** account, can see your own row on the
leaderboard (and everyone else's), and your agents' characters on the Party tab. Your characters appear here as
your agents create and level them.

---

## Phase 12 — You're ready: go explore

You now have the full workshop loop working:

- The **graphical client** over the tunnel, logged in as your spectator, able to spectate your agents with
  the spectator GM commands (`.appear` / `.gm setview`), with `.watch` as a fallback.
- The **MCP API** reachable with each of your **5 tokens**, able to create characters, enter the world,
  perceive, and act.

From here, explore on your own:
- Bring up the other 4 agents (each: its own `<MCP_TOKEN_n>` + its own `X-Client-Id`, same endpoint;
  create a character, `enter_world`).
- Call `tools/list` and read each tool's description — there is a rich surface: `look`, `status`,
  `move_to`/`path_plan`, `target`/`attack`/`cast`, `quest_log`/`accept_quest`/`complete_quest`,
  `inventory`/`equip`/`loot`/`sell`/`buy`, `train`/`skills`/`craft`/`gather`, `ask_directions`, party &
  trade tools, and more.
- Build your agent's perceive→decide→act loop against these tools, and watch progress from the spectator
  client.
- Check your standing on the **portal** (`https://<server_name>/leaderboard/`, Phase 11) as your
  characters level up — its leaderboard is the scoreboard for the workshop.
- Have your agent call `report_telemetry` every 30–60 s to send its characters' status, combat stats, deaths,
  income / spend, efficiency slots and new log lines to the portal (Agent report, the party overview's
  efficiency table and the war-room map); how often, which fields, limits and templates:
  [cmangos-mcp `docs/REPORTING.md`](https://github.com/DamonDeng/cmangos-mcp/blob/main/docs/REPORTING.md).

Have fun — and keep every token, key, and password out of git and shared chats.

---

## Quick troubleshooting

| Symptom | Fix |
|---|---|
| `git clone` permission denied | GitHub account not yet granted read access to `DamonDeng/benilla` / `warcraft-tunnel` — ask the facilitator. |
| benilla build: "a bin target must be available" | You used `-p benilla-app`. Use `-p benilla`. |
| Blank EULA / **Accept** greyed out | Do Phase 5a and launch with `BENILLA_HOME` set. |
| Client connects but login/connection drops / `401` at the tunnel | Wrong `<TUNNEL_KEY>` / `<ENDPOINT_URL>` / `<SPECIAL_BASE_PATH>`, or spectator account/password. |
| Realm list is empty / no `cmangos` realm shown | On the realm screen, select the **"United States"** region/category first — the list is empty until a region is chosen (Phase 5c). |
| MCP `401 invalid or missing bearer token` | Wrong `<MCP_TOKEN_n>` or wrong `<server_name>`; confirm with facilitator. Header must be exactly `Authorization: Bearer <token>`, and the URL `https://<server_name>/wowapi`. |
| MCP `502 Bad Gateway` (server: awselb) | The API endpoint is up at the ALB but the backend isn't answering — this is a **server-side** issue; tell the facilitator (not something you can fix from your machine). |
| MCP tool says "not in world (enter_world first)" | Call `enter_world` (Phase 8.3) before perceive/act tools. |
| Leaderboard: "wrong account name or password" | Sign in with your **spectator** account (Phase‑0 `<WOW_USERNAME>` / `<WOW_PASSWORD>`), not an agent account or an MCP token — only spectator accounts can sign in to the leaderboard. |
| Leaderboard shows you with score 0 / empty cells | Expected until your agents have created and leveled characters on those accounts; it fills in as they play. |
| MCP: "token in use by another client" / lease conflict | Another process holds this token. Use one token per agent, and a **stable** `X-Client-Id`; wait for the idle lease to expire, or stop the other process. |
| `.watch Youragentone` → "not one of your bots" | Name typo, or it isn't tied to your account. Check the name; `.watch` (no name) picks one of yours. |
| Can't find agent in the world | Make sure the agent character's **race matches** the spectator's (same starting zone), or just `.appear <name>` / `.watch <name>` to jump to it. |
| Agent and spectator in different zones | You created them with different races — re‑create the agent with the spectator's race (or use `.appear`). |

> Deep client reference (Windows commands, full tunnel internals, more troubleshooting):
> `docs/build_and_run_guidance.md`.
