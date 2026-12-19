-- What the neon login screen shows, drawn over the wallpaper video. Events come from greeter.py:
-- lock-key CAPS | lock-back | lock-clear | lock-check | lock-fail | lock-info TEXT | lock-open
-- login-user NAME | login-session NAME | login-leave | login-back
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
C.blood, C.hot, C.pit = bgr(light and "#e0002f" or "#ff1638"), bgr(light and "#ff4d6d" or "#ff8a96"), bgr(light and "#fff2f5" or "#0d0206")

local H, W, CY, MID = 840, 1260, 400, 630
local MONO, CJK = "JetBrainsMono Nerd Font", "Noto Sans CJK JP"
local function chars(s) local t = {} for c in s:gmatch("[%z\1-\127\194-\244][\128-\191]*") do t[#t + 1] = c end return t end
local NOISE = chars("アカサタナハマヤラワイウエオキシチニヒミリクスツヌフムユルケセテネヘメレコソトノホモヨロ電脳網鍵罠影零壱#%&@$/<>▓▒░▚▞█01ΣΔΨ§¥")
local DAYS = { "日", "月", "火", "水", "木", "金", "土" }
local DAYS_EN = { "SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT" }
local MONTHS = { "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC" }

local rnd, sin, cos, rad, floor, max, min = math.random, math.sin, math.cos, math.rad, math.floor, math.max, math.min
math.randomseed(os.time())
local now = mp.get_time
local born = now()
local FAIL = 2.6  -- seconds the skull stays
local S = { mode = "idle", since = born, burst = born + .9, level = 1, chars = {}, lit = {}, nextglitch = born + 6, power = "", user = "", session = "" }
local ov = mp.create_osd_overlay("ass-events")

local function noise(n) local t = {} for i = 1, n do t[i] = NOISE[rnd(#NOISE)] end return table.concat(t) end
local function scramble(s, t, span)  -- text that resolves from noise, left to right
    if t >= span then return s end
    local c = chars(s)
    for i = floor(#c * max(t, 0) / span) + 1, #c do if c[i] ~= " " then c[i] = NOISE[rnd(#NOISE)] end end
    return table.concat(c)
end
local function both(jp, en, t)  -- 日本語 that turns into English and back
    local p = t % 9
    if p < 5 then return scramble(jp, p, .35) end
    return scramble(en, p - 5, .45)
end

local out
local function text(x, y, size, color, s, o)
    o = o or {}
    out[#out + 1] = string.format("{\\an%d\\pos(%.1f,%.1f)\\fn%s\\fs%.1f\\b%d\\bord%s\\shad0\\blur%s\\1c&H%s&\\3c&H%s&\\1a&H%02X&\\3a&H%02X&\\fsp%s\\q2%s}%s",
        o.an or 4, x, y, o.font or MONO, size, o.bold and 1 or 0, o.bord or 0, o.blur or 0, color, o.bc or color, o.a or 0, o.ba or 0, o.sp or 0, o.more or "", s)
end
local function shape(color, a, path, more)
    if path ~= "" then out[#out + 1] = string.format("{\\an7\\pos(0,0)\\bord0\\shad0\\1c&H%s&\\1a&H%02X&%s\\p1}%s{\\p0}", color, floor(a), more or "", path) end
end
local function poly(...)
    local p, t = { ... }, {}
    for i = 1, #p, 2 do t[#t + 1] = string.format("%s%.1f %.1f", i == 1 and "m " or i == 3 and "l " or "", p[i], p[i + 1]) end
    return table.concat(t, " ") .. " "
end
local function box(x, y, w, h) return poly(x, y, x + w, y, x + w, y + h, x, y + h) end
local function line(x1, y1, x2, y2, w)
    local dx, dy = x2 - x1, y2 - y1
    local l = math.sqrt(dx * dx + dy * dy)
    dx, dy = -dy / l * w / 2, dx / l * w / 2
    return poly(x1 + dx, y1 + dy, x2 + dx, y2 + dy, x2 - dx, y2 - dy, x1 - dx, y1 - dy)
end
local function trace(w, ...)  -- a line through several points
    local p, t = { ... }, {}
    for i = 1, #p - 3, 2 do t[#t + 1] = line(p[i], p[i + 1], p[i + 2], p[i + 3], w) end
    return table.concat(t)
end
local function arc(r1, r2, a, b)  -- degrees
    local t, n = {}, max(1, math.ceil((b - a) / 5))
    for i = 0, n do local q = rad(a + (b - a) * i / n) t[#t + 1] = MID + r2 * cos(q) t[#t + 1] = CY + r2 * sin(q) end
    for i = n, 0, -1 do local q = rad(a + (b - a) * i / n) t[#t + 1] = MID + r1 * cos(q) t[#t + 1] = CY + r1 * sin(q) end
    return poly(unpack(t))
end

-- big text with colour ghosts; during a burst it is cut in strips that slip sideways
local function ghost(x, y, size, s, g, o)
    o = o or {}
    local off = 1.5 + 9 * g
    local base = { an = o.an, bold = true, sp = o.sp, font = o.font }
    local function copy(more) local t = {} for k, v in pairs(base) do t[k] = v end for k, v in pairs(more) do t[k] = v end return t end
    text(x - off, y, size, o.g1 or C.ghost1, s, copy { a = 70 })
    text(x + off, y, size, o.g2 or C.ghost2, s, copy { a = 70 })
    if g < .05 then text(x, y, size, o.color or C.bright, s, base) return end
    for i = 0, 5 do
        text(x + (rnd() < .7 and (rnd() - .5) * 60 * g or 0), y, size, o.color or C.bright, s,
            copy { more = string.format("\\clip(0,%.1f,%.1f,%.1f)", y - size * .5 + i * size / 6, W, y - size * .5 + (i + 1) * size / 6) })
    end
end

-- The skull, in its own units: 100 = half its width, y down, 0 between the eyes. Its layers are built once
-- per size and afterwards only moved, which is what keeps it cheap.
local OX, OY = 190, 150
local built = {}
local function build(k)
    if built[k] then return built[k] end
    local head, jawl = {}, {}
    built[k] = { head = head, jaw = jawl }
    do
        local cx, cy, dx = OX * k, OY * k, 0
        local into = head
        local function shape(color, a, path, more) into[#into + 1] = { color, a, path, more or "" } end
        local function P(sym, ...)                                      -- sym: given the right half, add the left
            local p, t = { ... }, {}
            for i = 1, #p, 2 do t[#t + 1] = cx + dx + p[i] * k t[#t + 1] = cy + p[i + 1] * k end
            if sym then for i = #p - 1, 1, -2 do t[#t + 1] = cx + dx - p[i] * k t[#t + 1] = cy + p[i + 1] * k end end
            return poly(unpack(t))
        end
        local function L(w, ...)
            local p, t = { ... }, {}
            for i = 1, #p, 2 do t[i], t[i + 1] = cx + dx + p[i] * k, cy + p[i + 1] * k end
            return trace(w * k, unpack(t))
        end
        into = head
        local cables = {}
        for _, m in ipairs { -1, 1 } do
            for n = 0, 2 do
                local pts = {}
                for i = 0, 9 do local q = i / 9 pts[#pts + 1] = m * (84 + 52 * sin(q * 2.2) + n * 9 * q) pts[#pts + 1] = -30 + n * 11 + q * (150 + n * 6) + 4 * sin(q * 7 + n) end
                cables[#cables + 1] = L(4.6 - n * .8, unpack(pts))
            end
        end
        shape(C.blood, 95, table.concat(cables))
        local cranium = P(true, 0, -118, 34, -116, 68, -100, 90, -70, 94, -36, 82, -8, 88, 12, 70, 34, 50, 42, 45, 70, 28, 76, 0, 78)
        shape(C.blood, 130, cranium, "\\blur18")
        shape(C.blood, 0, cranium)
        -- shading: light from the left, plates on the right
        shape(C.pit, 120, P(false, 34, -115, 66, -99, 87, -70, 94, -34, 86, -4, 90, 16, 76, 36, 52, 44, 60, 20, 70, -20, 62, -70))
        shape(C.hot, 40, P(false, -34, -115, -66, -99, -87, -70, -94, -34, -86, -44, -78, -72, -58, -94) .. P(false, -20, -100, 0, -104, -4, -97, -22, -93))
        -- eye sockets, nose, hollow cheeks
        shape(C.pit, 0, P(false, 11, 2, 20, -12, 74, -40, 79, -16, 62, 13, 29, 17) .. P(false, -11, 2, -20, -12, -74, -40, -79, -16, -62, 13, -29, 17)
            .. P(false, 2, 20, 16, 45, 6, 49, 2, 41) .. P(false, -2, 20, -16, 45, -6, 49, -2, 41))
        shape(C.pit, 70, P(false, 54, 26, 78, 18, 66, 34, 50, 40, 46, 52) .. P(false, -54, 26, -78, 18, -66, 34, -50, 40, -46, 52))
        -- frowning brows
        shape(C.hot, 0, P(false, 5, -4, 14, -22, 80, -56, 77, -44, 20, -13, 10, 1) .. P(false, -5, -4, -14, -22, -80, -56, -77, -44, -20, -13, -10, 1))
        -- ports in the temples
        shape(C.pit, 0, P(false, 80, -44, 92, -44, 94, 2, 82, -2) .. P(false, -80, -44, -92, -44, -94, 2, -82, -2))
        shape(C.hot, 0, P(false, 84, -36, 90, -36, 90, -30, 84, -30) .. P(false, 84, -24, 90, -24, 90, -18, 84, -18) .. P(false, 84, -12, 90, -12, 90, -6, 84, -6)
            .. P(false, -84, -36, -90, -36, -90, -30, -84, -30) .. P(false, -84, -24, -90, -24, -90, -18, -84, -18) .. P(false, -84, -12, -90, -12, -90, -6, -84, -6))
        -- upper teeth, circuits and a port in the forehead, seams, a crack, hologram lines
        local gaps = {}
        for i = -3, 3 do gaps[#gaps + 1] = L(2.6, i * 12.5, 56, i * 12.5, 79) end
        shape(C.pit, 0, table.concat(gaps) .. L(2.6, -46, 56, 46, 56)
            .. L(2.4, 0, -118, 0, -86, 10, -76, 10, -62) .. L(2.4, 24, -113, 24, -84, 40, -68, 40, -54) .. L(2.4, 50, -105, 50, -86, 66, -70, 78, -70)
            .. P(false, 10, -62, 16, -58, 16, -51, 10, -47, 4, -51, 4, -58) .. P(false, 36, -54, 44, -54, 44, -47, 36, -47)
            .. L(2.4, 84, 4, 64, 22, 64, 38) .. L(2.4, -84, 4, -66, 24, -54, 26) .. L(2.2, -52, -105, -40, -88, -48, -76, -32, -60, -38, -48) .. L(1.8, -40, -88, -26, -82))
        local function lines(from, to, w) local t = {} for y = from, to, 6.4 do t[#t + 1] = P(false, -w, y, w, y, w, y + 1.8, -w, y + 1.8) end return table.concat(t) end
        shape(C.pit, 150, lines(-118, 78, 94))
        shape(C.hot, 0, P(false, 10, -58, 13, -56, 13, -53, 10, -51, 7, -53, 7, -56))
        into = jawl
        local mandible = P(false, 70, 44, 64, 84, 40, 112, 16, 121, -16, 121, -40, 112, -64, 84, -70, 44, -56, 52, -50, 80, 50, 80, 56, 52)
        shape(C.blood, 130, mandible, "\\blur18")
        shape(C.blood, 0, mandible)
        shape(C.pit, 120, P(false, 64, 84, 40, 112, 16, 121, 22, 104, 48, 84))
        gaps = {}
        for i = -3, 3 do gaps[#gaps + 1] = L(2.6, i * 12.5, 79, i * 12.5, 97) end
        shape(C.pit, 0, table.concat(gaps) .. L(2.6, -46, 97, 46, 97) .. L(2.2, 0, 104, 0, 121) .. L(2.2, 30, 103, 38, 110) .. L(2.2, -30, 103, -38, 110))
        shape(C.pit, 150, lines(50, 116, 62))
        -- left eye: a lens in 6 positions; right eye: crossed out
        local ex, ey = -48, -8
        local lens = {}
        for n = 0, 5 do
            local ring = {}
            for i = 0, 11 do
                local a, b = rad(i * 30 + n * 5), rad(i * 30 + n * 5 + 20)
                ring[#ring + 1] = P(false, ex + 15 * cos(a), ey + 15 * sin(a), ex + 15 * cos(b), ey + 15 * sin(b), ex + 12 * cos(b), ey + 12 * sin(b), ex + 12 * cos(a), ey + 12 * sin(a))
            end
            lens[n] = table.concat(ring) .. P(false, ex, ey - 7, ex + 7, ey, ex, ey + 7, ex - 7, ey)
        end
        built[k].eye = { glow = {}, beam = P(false, ex - 40, ey, ex, ey - 2.5, ex + 40, ey, ex, ey + 2.5), lens = lens, dot = P(false, ex, ey - 3, ex + 3, ey, ex, ey + 3, ex - 3, ey),
            cross = L(4.5, 38, -17, 58, 5) .. L(4.5, 58, -19, 38, 7) }
        for n = 0, 3 do local q = 15 + n * 3 built[k].eye.glow[n] = P(false, ex, ey - q, ex + q, ey, ex, ey + q, ex - q, ey) end
    end
    return built[k]
end
local function skull(cx, cy, k, e, g)
    local b = build(k)
    local jaw = floor((7 + 9 * math.abs(sin(e * 9)) * max(0, 1 - e / 1.6)) * k)     -- it laughs at you
    local blink = rnd() < .08
    local function at(dx, clip, part)
        local x, y = floor(cx - OX * k + dx), floor(cy - OY * k)
        local function put(color, a, path, more, dy)
            out[#out + 1] = string.format("{\\an7\\pos(%d,%d)\\bord0\\shad0\\1c&H%s&\\1a&H%02X&%s%s\\p1}%s{\\p0}", x, y + (dy or 0), color, floor(a), more or "", clip, path)
        end
        if part ~= "head" then for _, l in ipairs(b.jaw) do put(l[1], l[2], l[3], l[4], jaw) end end
        if part == "jaw" then return end
        for _, l in ipairs(b.head) do put(l[1], l[2], l[3], l[4]) end
        if blink then return end
        local o = b.eye
        put(C.blood, 0, o.glow[floor(1.99 + 1.9 * sin(e * 14))], "\\blur12")
        put(C.hot, 60, o.beam, "\\blur3")
        put(C.hot, 0, o.lens[floor(e * 30) % 6])
        put(C.bright, light and 255 or 0, o.dot)
        put(C.hot, 0, o.cross)
    end
    if g <= .05 then at(0, "") return end
    local y0, n = cy - 125 * k, 7
    local h = 265 * k / n
    for i = 0, n - 1 do
        if rnd() > .12 * g then
            at(rnd() < .65 and (rnd() - .5) * 110 * g or 0, string.format("\\clip(0,%d,%d,%d)", floor(y0 + i * h), floor(W), floor(y0 + (i + 1) * h)), i < 4 and "head" or i == 6 and "jaw")
        end
    end
end

-- the ring that answers to the keys; the turning rings around it are in glitch.glsl. Each segment is drawn on
-- its own and in few different sizes, so that it is computed once and then reused.
local SEG, R = 72, 300
local function rgb(c) return tonumber(c:sub(5, 6), 16) / 255, tonumber(c:sub(3, 4), 16) / 255, tonumber(c:sub(1, 2), 16) / 255 end
local function hud(t)
    local fail, open, check = S.mode == "fail", S.mode == "open", S.mode == "check"
    local e = t - S.since
    local col = fail and C.blood or open and C.green or check and C.amber or C.primary
    for i = 0, SEG - 1 do
        local a, v = i * 360 / SEG - 90, S.lit[i] or 0
        if fail then v = min(i, SEG - i) / (SEG / 2) < e / .22 and 1 or 0   -- slams shut from both sides
        elseif open then v = min(i, SEG - i) / (SEG / 2) < e / .3 and 1 or 0
        elseif check then v = (i - t * 60) % (SEG / 3) > SEG / 3 - 9 and 1 or 0 end
        if fail and e > .3 and rnd() < .03 then v = 0 end
        local q = math.ceil(v * 5) / 5
        if v > .05 then
            shape(col, 120, arc(R - 3, R + 7 + 10 * q, a, a + 3.6), "\\blur8")
            shape(col, 0, arc(R - 2, R + 4 + 10 * q, a, a + 3.6))
        end
        S.lit[i] = v > .05 and not (fail or open) and (S.lit[i] or 0) * .9 or nil
    end
    local m = R + 46 - 4 * sin(t * 3)
    local side = fail and C.blood or C.accent
    shape(side, 0, poly(MID - m, CY - 9, MID - m + 12, CY, MID - m, CY + 9))
    shape(side, 0, poly(MID + m, CY - 9, MID + m - 12, CY, MID + m, CY + 9))
    local r1, g1, b1 = rgb(col)
    local r2, g2, b2 = rgb(side)
    return string.format("cr=%.2f,cg=%.2f,cb=%.2f,ar=%.2f,ag=%.2f,ab=%.2f,speed=%.1f", r1, g1, b1, r2, g2, b2, check and 5 or fail and -1.5 or open and 8 or .3)
end

-- "Welcome user.", typed at the start; every 15 s its Japanese counterpart glitches in for a moment
local EVERY, STAY, CUT = 15, 3.2, .42
local function title(y, t, g)
    if S.mode == "open" then
        ghost(MID, y, 52, scramble("Welcome back.", t - S.since, .35), g * .5, { an = 5, color = C.green }) return
    end
    local age = t - born - .5
    if age < 1.1 then
        local s = "Welcome user."
        text(MID - 203, y, 68, C.bright, s:sub(1, max(0, floor(age / .075))) .. "█", { bold = true }) return
    end
    local p = (t - born) % EVERY
    local jp = p > EVERY - STAY
    local since, before = jp and p - (EVERY - STAY) or p, (jp and EVERY or EVERY - STAY) - p
    local near = max(1 - since / CUT, 1 - before / CUT, 0)
    if t - born < 3 then near = 0 end
    local s = jp and "ようこそ、ユーザー。" or "Welcome user."
    if near > 0 then
        local c = chars(s)
        for i = 1, #c do if rnd() < near * .9 then c[i] = NOISE[rnd(#NOISE)] end end
        s = table.concat(c)
        if near > .55 and S.swap ~= jp then S.swap, S.level, S.burst = jp, .7, t + .4 end
    end
    if rnd() < .015 then S.twitch = t + .09 end
    ghost(MID, y, jp and 54 or 68, s, max(g, near, (S.twitch or 0) > t and .3 or 0), { an = 5, font = jp and CJK or MONO })
end

-- log on the left; nothing in it depends on what is typed
local LOG = {}
local function log(s, color) LOG[#LOG + 1] = { s = s, t = now(), c = color } while #LOG > 13 do table.remove(LOG, 1) end end
local BOOT = { { .2, "電脳起動 // CYBERBRAIN BOOT" }, { .5, "深層接続 // DEEP LINK ... OK" }, { .8, "脳波同期 // NEURAL SYNC ... OK" }, { 1.1, "防壁展開 // ICE BARRIER ... ARMED", "accent" },
    { 1.5, "身元確認 // IDENTITY REQUIRED", "amber" } }
local HEX, hexat = {}, 0
local CHAT = { "監視中 // WATCHING", "信号正常 // SIGNAL NOMINAL", "網域走査 // SCANNING GRID", "記憶領域 // MEMORY CLEAN", "零番街 // SECTOR ZERO QUIET", "雨 // RAIN ON THE WIRE" }
local nextchat = born + 9

local function draw()
    local t, d = now(), os.date("*t")
    out = {}
    if S.leave then  -- login done: everything goes, only the wallpaper stays, and it stops for the desktop to take over
        local p = min(1, (t - S.leave) / .4)
        ov.data = "" ov:update()
        mp.set_property("options/glsl-shader-opts", string.format("burst=%.2f,fail=0,panel=%.2f,light=%d,%s", .5 * (1 - p), 1 - p, light and 1 or 0, S.look or "speed=0.3"))
        S.opts = nil
        if t - S.leave > .55 and not S.still then S.still = true mp.set_property_bool("pause", true) end  -- greeter.py waits for this
        return
    end
    local g = max(0, min(1, (S.burst - t) / .5)) * S.level
    if t > S.nextglitch then S.level, S.burst, S.nextglitch = .3 + rnd() * .4, t + .2 + rnd() * .25, t + 5 + rnd() * 9 end
    if S.mode == "fail" and (t - S.since > FAIL or S.pending and t - S.since > 1) then
        S.mode, S.since, S.pending = S.pending and "typing" or "idle", t, nil
        S.level, S.burst = .5, t + .25
    end
    if S.info and t - S.infoat > 8 then S.info = nil end
    while BOOT[1] and t - born > BOOT[1][1] do log(BOOT[1][2], BOOT[1][3] and C[BOOT[1][3]]) table.remove(BOOT, 1) end
    if t > nextchat then nextchat = t + 7 + rnd() * 9 log(CHAT[rnd(#CHAT)]) end
    local e, age = t - S.since, t - born
    local failed = S.mode == "fail"

    local look = hud(t)

    if failed then
        skull(MID, CY - 42, e < .07 and 1.6 or 1.28, e, e < .5 and 1 - e or e > FAIL - .3 and .8 or max(g, rnd() < .07 and .4 or 0))
        ghost(MID, CY + 182, 42, scramble("ACCESS DENIED", e, .3), max(0, .9 - e), { an = 5, color = C.blood, g1 = C.hot, g2 = C.pit })
        text(MID, CY + 218, 20, C.hot, scramble("認証失敗 // 防壁作動", e, .5), { an = 5, font = CJK, bold = true })
    else
        text(MID, 232, 17, C.accent, both("神経接続端末", "NEURAL LINK TERMINAL", age), { an = 5, font = CJK, bold = true, sp = 3 })
        shape(C.dim, 110, box(MID - 150, 250, 300, 1))
        title(304, t, g)
        text(MID, 366, 21, C.primary, "ID // " .. scramble(S.user, t - (S.userat or t), .5), { an = 5, bold = true, sp = 3 })

        -- password field, cut corners
        local w, h, y, c = 390, 60, 420, 14
        local x = MID - w / 2
        local label, en, col = "鍵を入力せよ", "ENTER KEY", C.dim
        if S.mode == "typing" then label, en, col = "受信中", "RECEIVING KEY", C.primary
        elseif S.mode == "check" then label, en, col = "照合中", "VERIFYING", C.amber
        elseif S.mode == "open" then label, en, col = "接続完了", "LINK ESTABLISHED", C.green end
        local edge = S.mode == "idle" and C.primary or col
        shape(C.view, 70, poly(x + c, y, x + w, y, x + w, y + h - c, x + w - c, y + h, x, y + h, x, y + c))
        shape(edge, S.mode == "idle" and 110 or 0, trace(2, x, y + h, x, y + c, x + c, y, x + w * .62, y) .. trace(2, x + w, y, x + w, y + h - c, x + w - c, y + h, x + w * .38, y + h))
        shape(edge, 0, box(x - 8, y + h / 2 - 9, 3, 18) .. box(x + w + 5, y + h / 2 - 9, 3, 18))
        if S.mode == "open" then ghost(MID, y + h / 2, 27, scramble(S.user .. " // 接続", e, .35), .05, { an = 5, font = CJK, color = C.green })
        elseif #S.chars > 0 then
            for i, ch in ipairs(S.chars) do
                if rnd() < .16 then ch.c = NOISE[rnd(#NOISE)] end
                local fresh = max(0, 1 - (t - ch.t) / .35)
                local cx, cy = x + 34 + (i - 1) * 25, y + h / 2 + (rnd() < .08 and rnd(-3, 3) or 0)
                if fresh > 0 then text(cx, cy, 27 + 12 * fresh, C.glow, ch.c, { an = 5, font = CJK, a = 90, blur = 6 }) end
                text(cx, cy, 25 + 9 * fresh, fresh > .3 and C.bright or rnd() < .07 and C.ghost1 or col, ch.c, { an = 5, font = CJK, bold = true })
            end
        elseif t % 1.1 < .6 then shape(C.primary, 0, box(x + 24, y + 17, 13, 26)) end
        text(MID, y + 86, 18, S.mode == "idle" and C.fg or col, S.mode == "idle" and both(label, en, age) or scramble(en, e, .3), { an = 5, font = CJK, bold = true, sp = 2 })
        if S.caps and S.mode ~= "open" then text(MID, y + 144, 17, C.amber, "大文字 // CAPS LOCK", { an = 5, font = CJK, bold = true }) end
    end
    if S.info then text(MID, failed and 748 or 536, 18, C.amber, S.info, { an = failed and 5 or 5, font = CJK, bold = true }) end

    -- left: log and clock
    for i, l in ipairs(LOG) do
        text(44, 62 + (i - 1) * 22, 15, l.c or C.fg, "> " .. scramble(l.s, t - l.t, .4), { font = CJK, a = l.c and 0 or min(130, (#LOG - i) * 14), bold = l.c ~= nil })
    end
    ghost(40, 732, 92, string.format("%02d:%02d", d.hour, d.min), g * .6, { sp = -3 })
    text(44, 788, 20, C.bright, both(string.format("%d月%d日(%s)", d.month, d.day, DAYS[d.wday]),
        string.format("%s %02d %s %d", DAYS_EN[d.wday], d.day, MONTHS[d.month], d.year), age), { font = CJK, bold = true })

    -- right: memory, keys
    if t > hexat then
        hexat = t + (failed and .05 or .35)
        local r = {}
        for i = 1, 6 do r[i] = string.format("%02X", rnd(0, 255)) end
        HEX[#HEX + 1] = string.format("%04X  %s", rnd(0, 65535), table.concat(r, " "))
        while #HEX > 12 do table.remove(HEX, 1) end
    end
    text(W - 44, 62, 15, failed and C.blood or C.accent, failed and "侵入検知 // INTRUSION" or both("記憶領域", "MEMORY DUMP", age), { an = 6, font = CJK, bold = true })
    for i, l in ipairs(HEX) do text(W - 44, 66 + i * 19, 14, failed and C.blood or C.dim, l, { an = 6, a = failed and 30 or (12 - i) * 12 }) end
    local keys = { { "F2", "環境", S.session ~= "" and S.session or "SESSION" }, { "F11", "再起動", "RESTART" }, { "F12", "電源", "SHUT DOWN" }, { "F1", "旧画面", "CLASSIC" } }
    for i, k in ipairs(keys) do
        local y = 704 + (i - 1) * 25
        text(W - 44, y, 16, C.bright, k[1], { an = 6, bold = true })
        text(W - 88, y, 16, C.fg, i == 1 and scramble(S.session, t - (S.sessionat or t), .4) or both(k[2], k[3], age), { an = 6, font = CJK })
    end
    text(W - 44, 676, 16, C.primary, S.power, { an = 6, font = CJK, bold = true })

    -- corners
    local c = failed and C.blood or C.primary
    for _, q in ipairs { trace(2, 24, 60, 24, 36, 36, 24, 120, 24), trace(2, W - 120, 24, W - 24, 24, W - 24, 60), trace(2, 24, H - 60, 24, H - 24, 120, H - 24),
        trace(2, W - 120, H - 24, W - 36, H - 24, W - 24, H - 36, W - 24, H - 60) } do shape(c, 60, q) end
    if failed then  -- hazard stripes
        local top, bottom, o = {}, {}, (t * 60) % 36
        for x = -36, W, 36 do top[#top + 1] = poly(x + o, 14, x + o + 18, 14, x + o + 8, 0, x + o - 10, 0) bottom[#bottom + 1] = poly(x + o, H, x + o + 18, H, x + o + 8, H - 14, x + o - 10, H - 14) end
        shape(C.blood, 20, table.concat(top)) shape(C.blood, 20, table.concat(bottom))
    end

    if g > .25 then
        for _ = 1, floor(10 * g) do shape(failed and C.blood or ({ C.accent, C.glow, C.second })[rnd(3)], 60, box(rnd(0, W), rnd(0, H), rnd(20, 190), rnd(2, 9))) end
        for _ = 1, floor(5 * g) do text(rnd(0, W), rnd(0, H), rnd(14, 34), failed and C.blood or C.glow, noise(rnd(3, 12)), { font = CJK, a = 60 }) end
    end
    ov.res_x, ov.res_y, ov.data = W, H, table.concat(out, "\n")
    ov:update()

    local function steps(v, n) return math.ceil(v * n) / n end
    local red = failed and steps(max(0, min(1, (FAIL - e) / .5)), 5) or 0
    local opts = string.format("burst=%.2f,fail=%.2f,panel=%.2f,light=%d,%s", steps(g, 5), red, min(1, age / .7), light and 1 or 0, look)
    S.look = look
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

local function mode(m) if S.mode ~= m then S.mode, S.since = m, now() end end
local function typing() if S.mode == "fail" then S.pending = true else mode("typing") end end
local function clean(s) return (s:gsub("[{}\\\n]", " ")) end
mp.register_script_message("lock-key", function(caps)
    typing()
    S.caps, S.info = caps == "1", nil
    for _ = 1, rnd(1, 3) do S.chars[#S.chars + 1] = { c = NOISE[rnd(#NOISE)], t = now() } end
    while #S.chars > 13 do table.remove(S.chars, rnd(1, 6)) end
    for _ = 1, 3 do local i = rnd(0, SEG - 1) for k = 0, rnd(1, 4) do S.lit[(i + k) % SEG] = 1 end end
    if rnd() < .3 then S.level, S.burst = .25, now() + .12 end
end)
mp.register_script_message("lock-back", function()
    typing()
    for _ = 1, rnd(1, 2) do if #S.chars > 1 then table.remove(S.chars) end end
end)
mp.register_script_message("lock-clear", function() S.chars, S.caps, S.pending = {}, false, nil if S.mode ~= "fail" then mode("idle") end end)
mp.register_script_message("lock-check", function() S.pending = nil mode("check") log("鍵照合 // VERIFYING KEY", C.amber) end)
mp.register_script_message("lock-fail", function()
    S.chars, S.pending, S.mode, S.since, S.level, S.burst = {}, nil, "fail", now(), 1, now() + .7
    log("認証失敗 // ACCESS DENIED", C.blood)
    log("侵入対策 // BLACK ICE DEPLOYED", C.blood)
end)
mp.register_script_message("lock-info", function(s) S.info, S.infoat = clean(s), now() end)
mp.register_script_message("lock-open", function() S.chars, S.info = {}, nil mode("open") log("接続完了 // LINK ESTABLISHED", C.green) S.level, S.burst = .8, now() + .5 end)
mp.register_script_message("login-user", function(s) if S.user ~= clean(s) then S.user, S.userat = clean(s), now() end end)
mp.register_script_message("login-session", function(s) if S.session ~= clean(s) then S.session, S.sessionat = clean(s), now() end end)
mp.register_script_message("login-leave", function() S.leave = now() end)
mp.register_script_message("login-back", function() S.leave, S.still = nil, nil mp.set_property_bool("pause", false) mode("idle") end)

mp.observe_property("osd-dimensions", "native", function(_, d) if d and d.h and d.h > 0 then W = H * d.w / d.h MID = W / 2 end end)
mp.add_periodic_timer(1 / 30, draw)
