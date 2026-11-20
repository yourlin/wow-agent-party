Another outage today, still on **api 0.0.1.001917**, this time with a new error text that points at resource exhaustion in the sidecar rather than a restart.

- **Time:** 2026-11-20 16:18:11 – 16:21:57 Beijing (08:18–08:22 UTC), about 4 minutes. All 5 characters affected.
- **First errors:**
  - 16:18:11 Linyeshtwo: `HTTPError 502: 'Bad Gateway'`
  - 16:18:19 Linyeshone, `use_item` (Small Barnacled Clam): `sidecar transport error: Too many open files (os error 24) — the game server is not answering (restarting or briefly down)`
  - 16:18:32 Linyeshone, same call: `sidecar transport error: Resource temporarily unavailable (os error 11) — ...`
- **After that:** `status` returned "not in world" for every character; we called `enter_world` every ~13 s until 16:21:57. During the earlier 15:27–15:38 outage `status` also came back with `level_num: null` and `hp_pct: null` for a while before "not in world".
- **No warning:** no `server: shutdown in Ns` event before the drop.
- **Why this may differ from a restart:** `os error 24` (EMFILE) and `os error 11` (EAGAIN) suggest the sidecar ran out of file descriptors / sockets. If it leaks one fd per request or per world stream, it would explain outages every few hours under steady load.

Request: could you check the sidecar's open fd count over time (e.g. `ls /proc/<pid>/fd | wc -l`) and its `ulimit -n`? Our 5 agents make roughly 110 MCP calls per minute each.
