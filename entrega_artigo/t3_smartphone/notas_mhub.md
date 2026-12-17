# Mobile Hub notes (Appendix A1)

Source: `EnQyMo/MHub-package`, branch `main`, commit `e140c626cd1e982536f4d5504ca2720c9048bcae`.
APK installed: `apks/v4-app-release.apk` (newest of v1–v4). The APK is a binary; its behavior was
checked against `example/lib/main.dart` of this commit, and the observed behavior matches it.

## How the app works

| Item | Answer | Where |
|---|---|---|
| Latest APK | `apks/v4-app-release.apk` | `apks/` |
| Gateway IP/port | Typed in the Mobile Hub screen (hub icon in the app bar); default `192.168.0.154:6200`; transport mrUDP | `example/lib/main.dart` (`_MobileHubScreenState`), `Plugin.kt` `startMobileHub` |
| Beacon identifier | BLE advertised **Service UUID** (not iBeacon UUID); optional UUID whitelist in the main screen | `android/.../ble/BleMessageReceiver.kt` (`scanRecord.serviceUuids`) |
| Context to ContextNet | Every **2 s**, the visible UUIDs sorted by RSSI, sent as field `beacons` (string `"[uuid1, uuid2]"`) | `main.dart` `_sendContextUpdate`, `mrudp/MrudpAndroidClient.kt` `updateContext` |
| Group assignment | Group Definer reads `beacons`, maps the first known UUID to its group (`data/beacons.json`: `4a215260-…` → 1001, `ea02d05b-…` → 1002) | `Teste-de-Escalonamento/group-definer/.../MyGroupDefiner.java` |
| How a group message appears | As a text line in the list on the Mobile Hub screen (`onMessageReceived`). Not an Android notification | `main.dart` `_MobileHubScreenState.initState` |

## Findings (example app, unmodified)

1. **Gateway IP is not kept.** The Mobile Hub screen is built again each time it is opened
   (`Navigator.push(MaterialPageRoute(...))`), and its IP field starts from the hardcoded
   `'192.168.0.154'`. The app does not save settings (no `shared_preferences` or similar). Result: each
   time the user leaves and opens the screen (or restarts the app), the IP goes back to `192.168.0.154`.
   Observed on the phone with the v4 APK.
   Workaround: type the IP each time, before pressing Start.
2. **Received messages are lost when the user leaves the Mobile Hub screen.** The list of received
   messages is state of the same screen, so it is discarded with it. The "hub running" flag is also
   reset, while the native hub can still be running.
   Workaround for T3: open the Mobile Hub screen, start the hub and keep the screen open until the alert
   arrives; take the screenshot there.
3. **Stale beacons while the app is paused.** When the app goes to background (or the screen turns off),
   BLE scanning stops (`didChangeAppLifecycleState` → `_stopListening`), but the 2-s context timer keeps
   running and keeps sending the last list of seen beacons. The list is only cleared when scanning starts
   again (`_startListening`), and scanning does not restart by itself on resume.
   Consequence for T4: turning the beacon off is not enough to leave zone 1001; stop and start the hub
   (away from the beacon) to clear the list. Keep the app in foreground with the screen on during tests.
