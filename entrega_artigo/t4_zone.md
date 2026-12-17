# T4: delivery only to the affected zone

## How a device gets its group

`MyGroupDefiner` (`Teste-de-Escalonamento/group-definer/src/main/java/EnQyMo/MyGroupDefiner.java`) reads the `beacons`
field of each context a node sends (a list of BLE UUIDs) and maps the first UUID found in `data/beacons.json` to its
group (`4a215260-…` → 1001, `ea02d05b-…` → 1002); a context with no known UUID gives no group ("No valid group found").
The group is recomputed on every context the gateway forwards; `MyGroupDefiner` has no timeout. The virtual nodes resend
their context every 60 s; the Mobile Hub example app sends it every 2 s. Alerts go to `GroupMessageTopic` with key = zone
(1001), so the gateway delivers them only to the members of group 1001.

## Run 1: virtual nodes (main run, `results/run_20261217T175150Z/`)

| Device | Beacon / group | Alerts received |
|---|---|---|
| ESP-B (virtual) | `4a215260-…` / 1001 | 6 (co_exposure 2, noise 1, air 3) |
| ESP-C (virtual, receive only) | `ea02d05b-…` / 1002 | 0 |

Group Definer log (`docker_group-definer.log`): ESP-C placed in group 1002 at each of its 50 context refreshes; ESP-C
stayed connected for the whole run (`esp-c.log`).

## Run 2: smartphone in and out of the zone (`results/run_20261217T191424Z/`)

Phase-1 start (`START_PHASE=1`), Samsung Galaxy A06 with the patched Mobile Hub app (see `t3_smartphone/`). Zone 1001
beacon: a physical ESP32 on the desk. "Out of zone": both ESP32s unplugged, app force-stopped and restarted.

| Alert (received by ESP-B, UTC) | Flow | ESP-B (1001) | ESP-C (1002) | Phone | Phone's group |
|---|---|---|---|---|---|
| 19:18:40 `coexp_1001_738291564` | co_exposure | yes | no | yes | 1001 |
| 19:23:41 `coexp_20261217-1923-7f3a91` | co_exposure | yes | no | yes | 1001 |
| 19:28:40 `alert_739154-20261217T192831` | noise | yes | no | yes | 1001 |
| 19:28:43 `coexp_730491` | co_exposure | yes | no | yes | 1001 |
| 19:33:38 `coexp_1001_7f3a91c4` | co_exposure | yes | no | yes | 1001 (stale, see below) |
| 19:33:41 `alert_748213` | noise | yes | no | yes | 1001 (stale, see below) |
| 19:38:40 `alert_20261217193831665` | air | yes | no | **no** | none ("No valid group", 19:34:35 on) |

Totals: ESP-B 7, ESP-C 0, phone in zone 6, phone out of zone 0. Evidence: `alerts.jsonl`, `db_alert_notifications.csv`,
`docker_group-definer.log` (145 "No valid group" verdicts for the phone after its restart),
`t3_smartphone/logcat_app_t3_t4.txt`, `t3_smartphone/screenshot_out_of_zone_after_alert_20261217193831665.png`.

## Finding: stale group membership after "Start" on a running hub

The first attempt to leave the zone (19:28:5x) unplugged the beacon and pressed "Start Mobile Hub" again on a rebuilt
screen while the native hub was still running. The phone's log then shows empty contexts every 2 s, but from that
moment the Group Definer received no context from the phone, and the phone kept receiving group 1001 messages
(19:33:38, 19:33:41). After a force-stop and a fresh start away from the beacon, the empty context reached the Group
Definer at once and the phone received nothing. A node that stops reporting context kept its last group for the
~5 min observed (19:28:55–19:33:41); `MyGroupDefiner` has no timeout, and no expiry by the gateway was seen in that time.
