-- A virtual ESP32 of the factory floor: the real clientlib (cn, mrudp,
-- codec) on the PC through host_shim, as in clientlib_esp32/test.lua.
--   lua5.3 esp/node.lua a|b     (run from factory/, see up.sh / demo.sh)
-- a: fixed air-quality sensor.  b: worker's device, sound-level meter and
-- alert receiver (appends every alert to out/alerts.jsonl).
-- Env: GW_HOST (127.0.0.1), GW_PORT (6200), PHASE_S (600), EVERY_S (10).
local lib = os.getenv("CLIENTLIB") or "../../update_oldclient_lib/clientlib_esp32"
package.path = lib .. "/?.lua;esp/?.lua;" .. package.path
local shim = require("host_shim")
local cn = require("cn")
local socket = require("socket")
local timeline = require("timeline")

local ZONE = "1001"
local ROLES = {
  a = {sensor = "IAQ_FACTORY_A", uuid = "00000000-0000-4000-8000-00000000fa01", kind = "air"},
  b = {sensor = "SLM_FACTORY_B", uuid = "00000000-0000-4000-8000-00000000fb02", kind = "audio"},
}
local role = ROLES[arg[1]] or error("usage: lua5.3 esp/node.lua a|b")
local PHASE_S = tonumber(os.getenv("PHASE_S")) or 600
local EVERY_S = tonumber(os.getenv("EVERY_S")) or 10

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
  local r = {zone_id = ZONE, kind = role.kind}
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
  return timeline[math.floor((socket.gettime() - start) / PHASE_S) + 1]
end

local function log(...) print(os.date("%H:%M:%S"), arg[1], ...) io.stdout:flush() end

cn.on("connected", function() log("connected to the gateway") end)
cn.on("disconnected", function() log("disconnected") end)
cn.on("message", function(topic, msg)
  log("message", topic, #msg .. " bytes")
  if arg[1] == "b" and topic == "Alert" then
    local f = assert(io.open("out/alerts.jsonl", "a"))
    f:write(string.format('{"received_at":%q,"alert":%s}\n', os.date("!%Y-%m-%dT%H:%M:%SZ"), msg))
    f:close()
    log("ALERT", msg:sub(1, 200))
  end
end)

cn.connect{host = os.getenv("GW_HOST") or "127.0.0.1", port = tonumber(os.getenv("GW_PORT")) or 6200,
           uuid = role.uuid, beacon = "4a215260-da59-42f6-b273-38fcde738f98", -- beacon of group 1001
           rx_bytes = 16384} -- alerts with LLM text exceed the 4 KB firmware default

local sender = tmr.create()
sender:alarm(EVERY_S * 1000, tmr.ALARM_AUTO, function()
  local p = phase_now()
  if not p then return end
  local r = reading(p)
  cn.send("AppModel", r)
  log(p.name, r)
end)

-- Run the timeline, then stay up one more phase so the last window's alerts arrive.
shim.run(PHASE_S * (#timeline + 1))
log("done")
