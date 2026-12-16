-- Factory scenario, played by both virtual ESP32s. Each phase lasts
-- PHASE_S seconds (default 600 = 5-min window + 5-min schedule, so at least
-- one INSPIRE cycle sees a window holding only this phase).
-- Values are the phase means; node.lua adds +-2% jitter.
-- Simulation convention: G = VOC in ppm, TypPS = CO in ppm.
local air = {CO2 = 600, PM1_0 = 5, PM2_5 = 8, PM4_0 = 9, PM_10 = 15, TypPS = 2,
             T = 23, H = 50, P = 1013, G = 0.1, sIAQ = 40}
local noise = {laeq = 70, lcpeak = 100, lafmax = 76, lceq = 74}

local function with(base, over)
  local t = {}
  for k, v in pairs(base) do t[k] = v end
  for k, v in pairs(over or {}) do t[k] = v end
  return t
end

return {
  {name = "0 baseline", air = air, noise = noise}, -- no alert
  {name = "1 ototoxic", air = with(air, {G = 0.55}),  -- HQ_voc 0.55, LAeq 78: hi_auditivo_coexposicao
   noise = with(noise, {laeq = 78, lcpeak = 115, lafmax = 84, lceq = 82})},
  {name = "2 heat+noise", air = with(air, {T = 30, H = 70}), -- WBGT ~32.6, LAeq 82: calor_ruido_sinergia
   noise = with(noise, {laeq = 82, lcpeak = 112, lafmax = 88, lceq = 86})},
  {name = "3 air spike", air = with(air, {PM1_0 = 25, PM2_5 = 45, PM4_0 = 50, PM_10 = 70, CO2 = 1600, sIAQ = 160}),
   noise = noise}, -- air alert only
}
