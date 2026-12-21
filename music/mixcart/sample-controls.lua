-- Replay the same opening from the start. Only the UI restrictions change.
local f=assert(io.open(dir.."/trace","w"))
local r,w=memory.readbyte,memory.writebyte
-- FCEUX can stop the Lua thread without exiting if a memory hook throws.
-- Keep the first failure and report it from the main script instead.
local failed
local function check(ok,why)
    if not ok and not failed then failed=why end
end
local tick,epoch=0,0
local original,events={},{}
local stopped,hit,playing,done=false,false,false,false
local target, gate, quiet, resume_at
local function active() return r(0x4015)%32>=16 end
local function start()
    w(0x401,2)
    w(0xEF,choice)
    tick=0
    for i=1,2 do joypad.set(1,{}) emu.frameadvance() end
    check(tick==0 and r(0xEE)==choice,"expected external start")
end
local function step(key)
    stopped=false
    hit=false
    joypad.set(1,key and {[key]=true} or {})
    emu.frameadvance()
end
memory.registerexec(s.music_frame,1,function()
    if done then return end
    playing=true
    tick=tick+1
    gate=r(s.mixer+120)==0 or r(s.sound_status)%32>=16
end)
memory.registerwrite(0x4015,1,function(a,size,v)
    if v==15 and not playing then stopped=true end
    if v==31 and not playing and epoch>0 then check(false,"replayed sample outside a music tick") end
    if v==31 then hit=true end
end)
memory.registerexec(s.nmi_done,1,function()
    if not playing then return end
    playing=false
    local state=memory.readbyterange(s.tracks,65)
    if epoch==0 then
        original[tick]=state
        events[tick]=hit
    else
        check(state==original[tick],"track timing changed at "..tick)
        check(hit==(events[tick] and not gate),
              "unexpected DMC trigger sequence in test "..epoch.." at tick "..tick)
        if gate then
            check(not active(),"reader still active at "..tick)
            if events[tick] then quiet=quiet+1 end
        elseif hit and resume_at then
            target=target+1
            resume_at=nil
        end
    end
end)
emu.speedmode("maximum")
for i=1,14 do emu.frameadvance() end
start()
for i=1,500 do step() end
local function until_hit()
    for i=1,300 do
        if active() or tick>=300 or failed then break end
        step()
    end
    check(active(),"no active sample")
end
local function restrict(key)
    step(key)
    check(stopped and not active(),"missing immediate stop for "..key)
    step()
end
local function allow(key)
    resume_at=tick
    step(key)
    step()
    for i=1,100 do
        if not resume_at then break end
        step()
    end
    check(not resume_at,"no later authored hit")
end
target=0
-- Mute alone, zero alone, then both with each release order.
for i=1,4 do
    epoch=i
    quiet=0
    start()
    if i~=1 then
        for j=1,14 do step("B") step() end
        check(r(s.mixer+120)==16,"expected master 1")
    end
    until_hit()
    if i==1 then restrict("select") else restrict("B") end
    if i==2 then
        step("B") step()
        check(r(s.mixer+120)==0,"master lower limit")
    end
    if i>=3 then
        restrict("select")
        check(r(s.mixer+120)==0 and r(s.sound_status)%32>=16,"combined restrictions")
        step(i==3 and "A" or "select")
        step()
    end
    -- Only count authored hits after exactly one restriction remains.
    local muted=i==1 or i==3
    quiet=0
    for j=1,80 do
        step()
        local mute_on=r(s.sound_status)%32>=16
        local zero=r(s.mixer+120)==0
        check(mute_on==muted and zero~=mute_on,
              "wrong remaining restriction in test "..i)
    end
    check(quiet>0,"restriction missed all notes in test "..i)
    allow(muted and "select" or "A")
    check(target==epoch,"resume count")
end
-- Pause an active, unmuted sample. The next music tick must still
-- agree with the reference, including the exact tick of the next hit.
epoch=5
start()
until_hit()
local paused_at=tick
step("start")
for j=1,8 do step() end
check(tick==paused_at and not active(),"pause did not stop the reader")
allow("B")
check(target==5,"missing hit after pause")
done=true
if failed then f:write("error ",failed,"\n")
else f:write("done ",target,"\n") end
f:close()
emu.exit()
