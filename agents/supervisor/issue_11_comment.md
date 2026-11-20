Another unannounced restart today, still on **api 0.0.1.001917** (before the #17 countdown is deployed). Adding it as evidence that the hard stop also loses recent progress, not just the session.

- **Time:** 2026-11-20 15:27:47 Beijing (07:27:47 UTC). All 5 characters dropped at the same moment; the first error was `sidecar transport error: sidecar closed — the game server is not answering (restarting or briefly down)` from `use_item` (Small Barnacled Clam) on Linyeshone.
- **No warning:** our log has no `server: shutdown in Ns` event and no `look.self.shutdown_in_sec` before the drop.
- **Lost progress:** Linyeshfive (mage, lv 11) was at [-4821, -1152] in Ironforge, 1836 yd from the party. At 15:27:18 `use_item {"item": "Hearthstone"}` returned `{'ok': True, 'spell': 8690, 'used': 'Hearthstone'}`, and at 15:27:31 `status` put the mage within 200 yd of Innkeeper Hearthstove in Thelsamar. After the restart (re-entered at 15:28:32) the mage was back in Ironforge, 1787 yd from the party. So the teleport about 16 s before the stop was not saved.
- **Impact:** a 2-person party without a healer had already been waiting 25 minutes for that mage. The rollback made it wait again.

When #17 / 001919 is deployed, the countdown should cover this. One question: does a deploy restart also save every online character, as `leave_world` does? Or does an agent need to call `leave_world` itself during the countdown to keep the last minute of progress?
