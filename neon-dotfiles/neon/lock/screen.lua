-- What the neon lock screen shows, drawn over the wallpaper video. Events come from auth.py:
-- lock-key CAPS | lock-back | lock-clear | lock-check | lock-fail | lock-info TEXT | lock-open
-- It never learns the password, nor how long it is: the number of characters on screen is random.
local utils = require "mp.utils"
local f = io.open(mp.get_opt("neon-palette") or "", "r")
local P = f and utils.parse_json(f:read("*a")) or {}
if f then f:close() end
local light = P.scheme == "light"
mp.set_property("options/glsl-shader-opts", "burst=0,fail=0,panel=0,light=" .. (light and 1 or 0))

local function bgr(h) return h:sub(6, 7) .. h:sub(4, 5) .. h:sub(2, 3) end
local C = {}
for _, k in ipairs { "bright", "fg", "dim", "primary", "accent", "glow", "label", "second", "red", "green", "view", "amber" } do C[k] = bgr(P[k] or "#ffffff") end
if light then C.ghost1, C.ghost2 = bgr("#ffb0d6"), C.accent else C.ghost1, C.ghost2 = C.accent, C.primary end

local H = 840
local W = 1260
local MONO, CJK = "JetBrainsMono Nerd Font", "Noto Sans CJK JP"
local NOISE = {}
for c in ("アカサタナハマヤラワイウエオキシチニヒミリクスツヌフムユルケセテネヘメレコソトノホモヨロ電脳網鍵罠影零壱#%&@$/<>▓▒░▚▞█01ΣΔΨ§¥"):gmatch("[%z\1-\127\194-\244][\128-\191]*") do NOISE[#NOISE + 1] = c end
local DAYS = { "日", "月", "火", "水", "木", "金", "土" }
local DAYS_EN = { "SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT" }
local MONTHS = { "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC" }

local rnd = math.random
math.randomseed(os.time())
local now = mp.get_time
local born = now()
local S = { mode = "idle", since = born, burst = born + .9, level = 1, chars = {}, caps = false, info = nil, lit = {}, nextglitch = born + 5, power = "" }
local ov = mp.create_osd_overlay("ass-events")

local function noise(n) local t = {} for i = 1, n do t[i] = NOISE[rnd(#NOISE)] end return table.concat(t) end
local function chars(s) local t = {} for c in s:gmatch("[%z\1-\127\194-\244][\128-\191]*") do t[#t + 1] = c end return t end

-- text that resolves from noise, left to right
local function scramble(s, t, span)
    if t >= span then return s end
    local c, keep = chars(s), math.floor(#chars(s) * t / span)
    for i = keep + 1, #c do if c[i] ~= " " then c[i] = NOISE[rnd(#NOISE)] end end
    return table.concat(c)
end
-- 日本語 that turns into English and back
local function both(jp, en, t)
    local p = t % 9
    if p < 5.5 then return scramble(jp, p, .35) end
    return scramble(en, p - 5.5, .45)
end

local out
local function text(x, y, size, color, s, o)
    o = o or {}
    out[#out + 1] = string.format("{\\an%d\\pos(%.1f,%.1f)\\fn%s\\fs%.1f\\b%d\\bord%s\\shad0\\blur%s\\1c&H%s&\\3c&H%s&\\1a&H%02X&\\3a&H%02X&\\fsp%s\\q2%s}%s",
        o.an or 4, x, y, o.font or MONO, size, o.bold and 1 or 0, o.bord or 0, o.blur or 0, color, o.bc or color, o.a or 0, o.ba or 0, o.sp or 0, o.more or "", s)
end
local function shape(color, a, path, more)
    out[#out + 1] = string.format("{\\an7\\pos(0,0)\\bord0\\shad0\\1c&H%s&\\1a&H%02X&%s\\p1}%s{\\p0}", color, a, more or "", path)
end
local function box(x, y, w, h) return string.format("m %.1f %.1f l %.1f %.1f %.1f %.1f %.1f %.1f ", x, y, x + w, y, x + w, y + h, x, y + h) end

-- big text with colour ghosts; during a burst it is cut in strips that slip sideways
local function ghost(x, y, size, s, g, o)
    o = o or {}
    local off = 2 + 9 * g
    text(x - off, y, size, C.ghost1, s, { bold = true, a = 70, sp = o.sp, font = o.font })
    text(x + off, y, size, C.ghost2, s, { bold = true, a = 70, sp = o.sp, font = o.font })
    if g < .05 then
        text(x, y, size, o.color or C.bright, s, { bold = true, sp = o.sp, font = o.font })
        return
    end
    local top, strips = y - size * .5, 6
    for i = 0, strips - 1 do
        local dx = rnd() < .7 and (rnd() - .5) * 60 * g or 0
        text(x + dx, y, size, o.color or C.bright, s, { bold = true, sp = o.sp, font = o.font,
            more = string.format("\\clip(0,%.1f,%.1f,%.1f)", top + i * size / strips, W, top + (i + 1) * size / strips) })
    end
end

local KAIRO = (mp.get_property("path") or mp.get_property("playlist/0/filename") or ""):match("/wall/neon[%w-]*%.mp4$")

-- ring around Kairo's halo; the part that would cross her is left out
local CX, CY, R, SEG = 757, 340, 262, 72
local function segment(i, r1, r2)
    local a, b = math.rad(i * 360 / SEG), math.rad((i + .72) * 360 / SEG)
    local cx = W / 2 + (CX - 630)
    if not KAIRO then cx, CY = W / 2 + 225, H / 2 end
    return string.format("m %.1f %.1f l %.1f %.1f %.1f %.1f %.1f %.1f ", cx + r1 * math.cos(a), CY + r1 * math.sin(a), cx + r2 * math.cos(a), CY + r2 * math.sin(a),
        cx + r2 * math.cos(b), CY + r2 * math.sin(b), cx + r1 * math.cos(b), CY + r1 * math.sin(b))
end
local function hidden(i) if not KAIRO then return false end local d = i * 360 / SEG return d > 48 and d < 132 end

local function ring(t)
    local dim, hot, glow = {}, {}, {}
    for i = 0, SEG - 1 do
        if not hidden(i) then
            local v = S.lit[i] or 0
            if S.mode == "check" then
                local d = (i - t * 60) % (SEG / 3)
                v = d > SEG / 3 - 9 and 1 or 0
            elseif S.mode == "fail" or S.mode == "open" then v = 1 end
            if v > .05 then
                hot[#hot + 1] = segment(i, R, R + 5 + 9 * v)
                glow[#glow + 1] = segment(i, R - 1, R + 7 + 10 * v)
            else dim[#dim + 1] = segment(i, R + 1, R + 4) end
            S.lit[i] = v > .05 and (S.lit[i] or 0) * .90 or nil
        end
    end
    local col = S.mode == "fail" and C.accent or S.mode == "open" and C.green or C.glow
    if light and S.mode == "fail" then col = C.red end
    if KAIRO or #hot > 0 then shape(C.dim, 150, table.concat(dim)) end
    if #hot > 0 then shape(col, 120, table.concat(glow), "\\blur7") shape(col, 0, table.concat(hot)) end
end

-- LOCKED, and every 15 s its Japanese counterpart glitches in for a moment
local EVERY, STAY, CUT = 15, 3.2, .42
local function title(x, y, t, g)
    local p = (t - born) % EVERY
    local jp = p > EVERY - STAY
    local since = jp and p - (EVERY - STAY) or p          -- time since the last swap
    local before = (jp and EVERY or EVERY - STAY) - p       -- time until the next one
    local near = math.max(1 - since / CUT, 1 - before / CUT, 0)
    if t - born < 1 then near = math.max(near, 1 - (t - born)) end
    local s = jp and "施錠中" or "LOCKED"
    if near > 0 then
        local c = chars(s)
        for i = 1, #c do if rnd() < near * .9 then c[i] = NOISE[rnd(#NOISE)] end end
        s = table.concat(c)
        if near > .55 and S.swap ~= jp then S.swap, S.level, S.burst = jp, .8, t + .45 end  -- the picture tears along
    end
    if rnd() < .02 then S.twitch = t + .09 end             -- it never sits quite still
    local k = math.max(g, near, (S.twitch or 0) > t and .35 or 0)
    ghost(x - 3, y, jp and 92 or 104, s, k, { font = CJK, color = C.bright, sp = jp and 10 or 2 })
    shape(C.accent, 0, box(x, y + 62, 64 + 300 * k, 3))
    shape(C.dim, 130, box(x + 70, y + 63, 330, 1))
end

local function draw()
    local t, d = now(), os.date("*t")
    local g = math.max(0, math.min(1, (S.burst - t) / .5)) * S.level
    if t > S.nextglitch then
        S.level, S.burst, S.nextglitch = .35 + rnd() * .45, t + .22 + rnd() * .3, t + 4 + rnd() * 8
    end
    if S.mode == "fail" and t - S.since > 1.6 then S.mode, S.since, S.info = "idle", t, S.info end
    if S.info and t - S.infoat > 8 then S.info = nil end
    out = {}
    local x, e = 70, t - S.since

    -- header
    title(x, 150, t, g)
    -- clock
    ghost(x - 5, 304, 118, string.format("%02d:%02d", d.hour, d.min), g * .6, { sp = -3 })
    text(x + 2, 386, 25, C.bright, both(string.format("%d月%d日(%s)", d.month, d.day, DAYS[d.wday]),
        string.format("%s %02d %s %d", DAYS_EN[d.wday], d.day, MONTHS[d.month], d.year), t - born), { font = CJK, bold = true })

    -- password field
    local y, w = 520, 400
    local label, en, col = "入力待機", "AWAITING KEY", C.dim
    if S.mode == "typing" then label, en, col = "入力中", "RECEIVING KEY", C.primary
    elseif S.mode == "check" then label, en, col = "照合中", "VERIFYING", C.amber
    elseif S.mode == "fail" then label, en, col = "認証失敗", "ACCESS DENIED", light and C.red or C.accent
    elseif S.mode == "open" then label, en, col = "認証成功", "WELCOME BACK", C.green end
    local line = S.mode == "idle" and C.dim or col
    shape(C.view, 110, box(x, y, w, 58))
    shape(line, S.mode == "idle" and 120 or 0, box(x, y + 57, w, 2) .. box(x, y, 3, 58) .. box(x + w - 22, y, 22, 2))
    if S.mode == "fail" or S.mode == "open" then
        ghost(x + 20, y + 29, 30, scramble(en, e, .3), S.mode == "fail" and math.max(0, 1 - e) or .1, { color = col })
    elseif #S.chars > 0 then
        for i, c in ipairs(S.chars) do
            if rnd() < .16 then c.c = NOISE[rnd(#NOISE)] end
            local fresh = math.max(0, 1 - (t - c.t) / .35)
            local cx, cy = x + 20 + (i - 1) * 25 + (rnd() < .08 and rnd(-3, 3) or 0), y + 29
            local cc = fresh > .3 and C.bright or (rnd() < .07 and C.ghost1 or C.primary)
            if fresh > 0 then text(cx, cy, 27 + 12 * fresh, C.glow, c.c, { font = CJK, a = 90, blur = 6 }) end
            text(cx, cy, 25 + 9 * fresh, cc, c.c, { font = CJK, bold = true })
        end
    elseif t % 1.1 < .6 then shape(C.primary, 0, box(x + 20, y + 16, 13, 27)) end
    text(x, y + 84, 19, col, S.mode == "idle" and both(label, en, t - born) or scramble(en, e, .3), { font = CJK, bold = true })
    if S.caps and S.mode ~= "open" then text(x + w, y + 84, 19, C.amber, "大文字 // CAPS LOCK", { an = 6, font = CJK, bold = true }) end
    if S.info then text(x, y + 116, 19, C.amber, S.info, { font = CJK }) end
    -- foot
    text(x, 772, 19, C.dim, S.power, { font = CJK })
    ring(t)

    -- stray glitch blocks
    if g > .25 then
        for _ = 1, math.floor(10 * g) do
            shape(({ C.accent, C.glow, C.second })[rnd(3)], 60, box(rnd(0, W), rnd(0, H), rnd(20, 190), rnd(2, 9)))
        end
        for _ = 1, math.floor(5 * g) do text(rnd(0, W), rnd(0, H), rnd(14, 34), C.glow, noise(rnd(3, 12)), { font = CJK, a = 60 }) end
    end
    ov.res_x, ov.res_y, ov.data = W, H, table.concat(out, "\n")
    ov:update()

    local fail = S.mode == "fail" and math.max(0, 1 - e / .9) or 0
    local opts = string.format("burst=%.2f,fail=%.2f,panel=%.2f,light=%d", g, fail, math.min(1, (t - born) / .7), light and 1 or 0)
    if opts ~= S.opts then S.opts = opts mp.set_property("options/glsl-shader-opts", opts) end
end

local function power()
    for _, b in ipairs { "BAT0", "BAT1" } do
        local c, s = io.open("/sys/class/power_supply/" .. b .. "/capacity"), io.open("/sys/class/power_supply/" .. b .. "/status")
        if c and s then S.power = (s:read("*l") == "Discharging" and "電池 " or "充電 ") .. c:read("*l") .. "%" end
        if c then c:close() end
        if s then s:close() end
    end
end
power()
mp.add_periodic_timer(20, power)

-- --start only counts for the first round of the loop
mp.register_event("file-loaded", function() mp.set_property("options/start", "none") end)
local function mode(m) if S.mode ~= m then S.mode, S.since = m, now() end end
local function light_up(n) for _ = 1, n do local i = rnd(0, SEG - 1) for k = 0, rnd(1, 4) do S.lit[(i + k) % SEG] = 1 end end end
mp.register_script_message("lock-key", function(caps)
    mode("typing")
    S.caps, S.info = caps == "1", nil
    local room = 14
    for _ = 1, rnd(1, 3) do S.chars[#S.chars + 1] = { c = NOISE[rnd(#NOISE)], t = now() } end
    while #S.chars > room do table.remove(S.chars, rnd(1, 6)) end
    light_up(3)
    if rnd() < .3 then S.level, S.burst = .25, now() + .12 end
end)
mp.register_script_message("lock-back", function()
    mode("typing")
    for _ = 1, rnd(1, 2) do if #S.chars > 1 then table.remove(S.chars) end end
end)
mp.register_script_message("lock-clear", function() S.chars, S.caps = {}, false mode("idle") end)
mp.register_script_message("lock-check", function() mode("check") end)
mp.register_script_message("lock-fail", function() S.chars = {} mode("fail") S.since = now() S.level, S.burst = 1, now() + .7 end)
mp.register_script_message("lock-info", function(s) S.info, S.infoat = s:gsub("[{}\\\n]", " "), now() end)
mp.register_script_message("lock-open", function() 
    S.chars = {}
    local f = io.open((os.getenv("XDG_RUNTIME_DIR") or "/tmp") .. "/neon-lock.pos", "w")
    if f then f:write(tostring((mp.get_property_number("time-pos") or 0) + .6)) f:close() end
    mode("open") S.level, S.burst = 1, now() + .9 end)

mp.observe_property("osd-dimensions", "native", function(_, d) if d and d.h and d.h > 0 then W = H * d.w / d.h end end)
mp.add_periodic_timer(1 / 30, draw)
