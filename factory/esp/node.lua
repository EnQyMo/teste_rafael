-- A virtual ESP32 of the factory floor: the real clientlib (cn, mrudp,
-- codec) on the PC through host_shim, as in clientlib_esp32/test.lua.
--   lua5.3 esp/node.lua a|b|c        (run from factory/, see up.sh / demo.sh)
--   lua5.3 esp/node.lua air|audio <zone>   (scale runs, see scale.sh)
-- a: fixed air-quality sensor.  b: worker's device, sound-level meter and
-- alert receiver (appends every alert to out/alerts.jsonl).
-- c: receiver only, in another zone (beacon of group 1002); its alerts go
-- to out/alerts-c.jsonl and should stay empty (T4, zone-only delivery).
-- a and b log every reading sent to out/sent-<role>.jsonl.
-- air|audio <zone>: sensor IAQ_<zone> / SLM_<zone> with the beacon of that zone
-- (beacons.json); the audio node also receives, to out/alerts-<zone>.jsonl.
-- Sent readings go to out/sent-<sensor>.jsonl.
-- Env: GW_HOST (127.0.0.1), GW_PORT (6200), PHASE_S (600), EVERY_S (10),
-- START_PHASE (0: play the timeline from this phase, e.g. 1 for the smartphone test).
local lib = os.getenv("CLIENTLIB") or "../../update_oldclient_lib/clientlib_esp32"
package.path = lib .. "/?.lua;esp/?.lua;" .. package.path
local shim = require("host_shim")
local cn = require("cn")
local socket = require("socket")
local timeline = require("timeline")

-- Beacons of zones 1001-1003 come from Teste-de-Escalonamento/group-definer/data/beacons.json;
-- the others are made up; factory/beacons.json maps them all to their groups.
local BEACON = {["1001"] = "4a215260-da59-42f6-b273-38fcde738f98",
                ["1002"] = "ea02d05b-179b-46a9-9137-103b06028fb7",
                ["1003"] = "945d6c6f-959f-4e35-ad73-6ec2ff14ecf9"}
local function beacon_of(zone)
  return BEACON[zone] or string.format("00000000-0000-4000-8000-0000%08d", tonumber(zone))
end
local ROLES = {
  a = {sensor = "IAQ_FACTORY_A", uuid = "00000000-0000-4000-8000-00000000fa01", kind = "air", zone = "1001",
       tag = "a"},
  b = {sensor = "SLM_FACTORY_B", uuid = "00000000-0000-4000-8000-00000000fb02", kind = "audio", zone = "1001",
       tag = "b", alerts = "out/alerts.jsonl"},
  c = {sensor = "RX_FACTORY_C", uuid = "00000000-0000-4000-8000-00000000fc03", zone = "1002",
       tag = "c", alerts = "out/alerts-c.jsonl"},
}
local role = ROLES[arg[1]]
if not role then
  local kind, zone = arg[1], tostring(tonumber(arg[2] or "") or "")
  assert((kind == "air" or kind == "audio") and zone ~= "",
         "usage: lua5.3 esp/node.lua a|b|c  or  lua5.3 esp/node.lua air|audio <zone>")
  local sensor = (kind == "air" and "IAQ_" or "SLM_") .. zone
  role = {sensor = sensor, kind = kind, zone = zone, tag = sensor,
          uuid = string.format("00000000-0000-4000-8000-%s%08d", kind == "air" and "00a1" or "00b2", tonumber(zone)),
          alerts = kind == "audio" and ("out/alerts-" .. zone .. ".jsonl") or nil}
end
role.beacon = beacon_of(role.zone)
local PHASE_S = tonumber(os.getenv("PHASE_S")) or 600
local EVERY_S = tonumber(os.getenv("EVERY_S")) or 10
local START_PHASE = tonumber(os.getenv("START_PHASE")) or 0

-- JSON for flat tables of numbers and strings (all a reading needs).
local function json(t)
  local keys, out = {}, {}
  for k in pairs(t) do keys[#keys + 1] = k end
  table.sort(keys)
  for _, k in ipairs(keys) do
    local v = t[k]
    local s = type(v) == "number" and string.format("%.2f", v)
      or type(v) == "boolean" and tostring(v)
      or string.format("%q", v)
    out[#out + 1] = string.format("%q:%s", k, s)
  end
  return "{" .. table.concat(out, ",") .. "}"
end

local function jitter(v) return v * (1 + (math.random() - 0.5) * 0.04) end

local function reading(phase)
  local r = {zone_id = role.zone, kind = role.kind}
  if role.kind == "air" then
    r.id = role.sensor
    for k, v in pairs(phase.air) do r[k] = jitter(v) end
  else
    r.sensor_id, r.tipo, r.kurtosis_available = role.sensor, "medicao_continua", false
    for k, v in pairs(phase.noise) do r[k] = jitter(v) end
  end
  return json(r)
end

local start = socket.gettime()
local function phase_now()
  return timeline[math.floor((socket.gettime() - start) / PHASE_S) + 1 + START_PHASE]
end

-- UTC ISO 8601 with milliseconds
local function utc_ms()
  local t = socket.gettime()
  return os.date("!%Y-%m-%dT%H:%M:%S", math.floor(t)) .. string.format(".%03dZ", math.floor(t % 1 * 1000))
end

local function append(path, line)
  local f = assert(io.open(path, "a"))
  f:write(line, "\n")
  f:close()
end

local function log(...) print(os.date("%H:%M:%S"), role.tag, ...) io.stdout:flush() end

cn.on("connected", function() log("connected to the gateway") end)
cn.on("disconnected", function() log("disconnected") end)
cn.on("message", function(topic, msg)
  log("message", topic, #msg .. " bytes")
  if role.alerts and topic == "Alert" then
    append(role.alerts, string.format('{"received_at":%q,"node":%q,"alert":%s}', utc_ms(), role.tag, msg))
    log("ALERT", msg:sub(1, 200))
  end
end)

cn.connect{host = os.getenv("GW_HOST") or "127.0.0.1", port = tonumber(os.getenv("GW_PORT")) or 6200,
           uuid = role.uuid, beacon = role.beacon,
           rx_bytes = 16384} -- alerts with LLM text exceed the 4 KB firmware default

local sender = role.kind and tmr.create() -- c only receives
if sender then sender:alarm(EVERY_S * 1000, tmr.ALARM_AUTO, function()
  local p = phase_now()
  if not p then return end
  local r = reading(p)
  local at = utc_ms()
  cn.send("AppModel", r)
  append("out/sent-" .. role.tag .. ".jsonl",
         string.format('{"sent_at":%q,"node":%q,"phase":%q,"values":%s}', at, role.sensor, p.name, r))
  log(p.name, r)
end) end

-- Run the timeline, then stay up one more phase so the last window's alerts arrive.
shim.run(PHASE_S * (#timeline - START_PHASE + 1))
log("done")
