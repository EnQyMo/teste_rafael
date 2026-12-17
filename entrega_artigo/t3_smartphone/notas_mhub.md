# Mobile Hub notes (Appendix A1)

Source: `EnQyMo/MHub-package`, branch `main`, commit `e140c626cd1e982536f4d5504ca2720c9048bcae`.
APK installed: `apks/v4-app-release.apk` (newest of v1–v4), on a Samsung Galaxy A06, One UI 8, Android 16. The APK is a binary; its behavior was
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

1. **"Start Mobile Hub" crashes the v4 app; the IP is never kept.** Observed on the phone with the
   v4 APK: the app crashes on "Start Mobile Hub" (with any IP), so the typed IP is lost with it.
   Cause: see "Patch" below (`logcat_crash_v4.txt`). In the code, the Mobile Hub
   screen is also built again each time it is opened (`Navigator.push(MaterialPageRoute(...))`), its
   IP field starts from the hardcoded `'192.168.0.154'`, and the app does not save settings (no
   `shared_preferences` or similar), so even without the crash the IP would not be kept.
   Consequence: with the unmodified v4 APK the hub never starts; with the patch it starts, but the IP must be
   typed again each time the screen opens.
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
4. **Each received message appears twice in the list**, and the phone log shows each delivery logged several
   times (`Swap Data JSON Message received`).
5. **"Start" on a running hub leaves a stale group.** If the screen was rebuilt (finding 2), "Start" is enabled again
   while the native hub runs. Pressing it restarted scanning (empty beacon list), but from then on the phone's contexts
   no longer reached the Group Definer, while group 1001 messages still arrived: the phone stayed in zone 1001 after
   leaving it (`../t4_zone.md`). Workaround: force-stop the app before starting the hub again.
6. **Other ContextNet nodes on the same group are shown too.** Two ESP32s on the bench ran a ContextNet test firmware
   that sends `{"from":…,"n":…,"temp":…,"heap":…}` to group 1001; the app lists them with the alerts. They did not
   reach INSPIRE (no rows from them in the database).

## Patch (branch `fix/mobilehub-ip-settings`, commit `6cd037c`)

**Deviation from the test plan:** the plan said to use only `main` of `EnQyMo/MHub-package`. The v4 APK of `main`
cannot start the hub, so the repository owner approved a patch on a new branch. The APK used in T3/T4 was built from
that branch.

Both bugs come from R8 (`isMinifyEnabled = true` in the example app's release build) and the jars in `android/libs/`:

| Symptom | Cause | Rule added (`android/consumer-rules.pro`) |
|---|---|---|
| Crash on Start: `NoClassDefFoundError: org.apache.commons.logging.LogFactory` (`logcat_crash_v4.txt`) | `asper-4.9.0.jar` bundles commons-logging 1.1, whose pre-Java-5 class literals call `Class.forName("org.apache.commons.logging.LogFactory")`; R8 renamed the class (`ga.b` in v4) | `-keep` Esper, Asper, commons-logging, slf4j, ANTLR, `mf.*` |
| Gateway: `ClassNotFoundException: t2.a` for every context; phone never joins a group | ContextNet messages use Java serialization; R8 renamed `ckafka.data.SwapData` (`t2.a`) and removed its write-only fields | `-keep` `ckafka.**`, `lac.**` (not the desktop demos), `net.rudp.**`; standard keep rules for `Serializable` |

The rules are consumer rules of the plugin (`consumerProguardFiles` in `android/build.gradle`), so every app using
the plugin gets them. `-dontwarn` lines cover optional back-ends these libraries load only when present (servlet,
log4j, Avalon, LogKit, StringTemplate, Jackson JSR-310). No Dart or Kotlin code was changed.

Build: Flutter **3.29.2** (the revision in `example/.metadata`; newer Flutter needs AGP ≥ 8.5.2, the repo pins 8.2.1),
JDK 17, Android SDK platform 33, NDK 27.0.12077973; `flutter build apk --release` in `example/`. The APK is signed
with the builder's debug key: uninstall the v4 app before installing it.

APK used in T3/T4: `apks/fix-mobilehub-ip-settings-app-release.apk` on the same branch (commit `5e870f4`),
sha256 `2049597f40bd6430081e1a07917b51f5957f0060d9e72ae4b40cf6be5b168d9a`; checked identical to the APK pulled
back from the phone with `adb pull`.
