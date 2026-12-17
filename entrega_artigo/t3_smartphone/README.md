# T3: INSPIRE alert on a real smartphone in the affected zone

Status: **done**. Phone: Samsung Galaxy A06, One UI 8, Android 16 (SDK 36). App: Mobile Hub example app built from
`EnQyMo/MHub-package` branch `fix/mobilehub-ip-settings` (see `notas_mhub.md`; the v4 APK of `main` crashes on
"Start Mobile Hub"). Gateway: PC at 192.168.1.107:6200 (wired), phone on Wi-Fi of the same network. Beacon of zone 1001:
a physical ESP32 advertising Service UUID `4a215260-da59-42f6-b273-38fcde738f98`.

Run: `results/run_20261217T191424Z/` (virtual ESP-A/B/C from phase 1, `START_PHASE=1`).

| alert_id | Flow | Phone log (UTC) | ESP-B received_at (UTC) | `alert_notifications` |
|---|---|---|---|---|
| `coexp_1001_738291564` | co_exposure | 19:18:40.253 | 19:18:40.304 | yes |
| `coexp_20261217-1923-7f3a91` | co_exposure | 19:23:41.462 | 19:23:41.088 | yes |
| `alert_739154-20261217T192831` | noise | 19:28:44.573 | 19:28:40.775 | yes |
| `coexp_730491` | co_exposure | 19:28:44.584 | 19:28:43.779 | yes |
| `coexp_1001_7f3a91c4` | co_exposure | in log | 19:33:38.427 | yes |
| `alert_748213` | noise | in log | 19:33:41.530 | yes |

Group membership: Group Definer log (`results/run_20261217T191424Z/docker_group-definer.log`) shows the phone's context
`[4a215260-…]` → `Group ID 1001 added`.

Files:
- `screenshot_alert_coexp_20261217-1923-7f3a91.png`: alert on the phone (native 720×1600, clock 16:25 local = 19:25 UTC).
- `screenshot_out_of_zone_after_alert_20261217193831665.png`: phone out of zone, nothing received (T4).
- `logcat_app_t3_t4.txt`: app lines only (context, received messages); local time, UTC−3.
- `logcat_crash_v4.txt`: crash of the unmodified v4 APK.
- `notas_mhub.md`: how the app works, findings, the patch.

Note on the alert text (LLM output, not changed): the co-exposure alert says the effective limit of 80 dB(A) was "already
exceeded" by LAeq 77.8 dB(A); 77.8 is below 80. The deterministic values in the same alert are right.
