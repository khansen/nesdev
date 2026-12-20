-- Boot both ways, use real controller edges and stress the handoff state
-- separately from the unmodified full-length performance tests.
local f = assert(io.open(dir .. "/trace","w"))
local r,w = memory.readbyte, memory.writebyte
local boots, starts, strobes, attempts, force, pending = 0,0,0,0,nil,nil
local problem, live, switched = nil,false,0
local function check(ok, why)
    if not ok and not problem then problem=why end
end
memory.registerexec(s.reset,1,function()
    boots=boots+1
    -- Scramble the two PRG slots and start with CHR inversion enabled.
    w(0x8000,0x86+mode)
    w(0x8001,53)
    w(0x8000,0x87+mode)
    w(0x8001,41)
    local addr=mode==0 and 0x8000 or 0xC000
    check(r(addr)==first and r(0xA000)==second,"initial mapping")
end)
memory.registerexec(s.nmi,1,function()
    strobes=0
end)
memory.registerwrite(0x4016,1,function(addr,size,value)
    if value==1 then strobes=strobes+1 end
end)
memory.registerexec(s.activate,1,function()
    starts=starts+1
end)
memory.registerexec(s.finish_frame,1,function()
    if not force then return end
    local part=r(s.current_song)
    w(s.tracks+2,r(0xE6+part))
    w(s.sound_status,0x12)
    w(s.mixer+120,0x80)
    pending={3-part,r(0xF1),r(0xEB)+256*r(0xEC),memory.readbyterange(s.mixer,121)}
    force=nil
end)
memory.registerexec(s.nmi_done,1,function()
    check(strobes>=2 and strobes<=4,"controller confirmation")
    attempts=attempts+1
    if pending then
        check(r(s.current_song)==pending[1] and r(0xF1)==pending[2],"wrong part or R6")
        check(r(0xEB)+256*r(0xEC)==math.max(0,pending[3]-1),"countdown restarted")
        check(r(s.sound_status)==0x12 and memory.readbyterange(s.mixer,121)==pending[4],
              "volume, mute or mixer reset")
        pending=nil
        switched=switched+1
    end
    live=true
end)
local function frames(n, buttons)
    for i=1,n do
        joypad.set(1,buttons or {})
        emu.frameadvance()
    end
end
emu.speedmode("maximum")
frames(14)
check(live and boots==1 and starts==1 and r(0xEE)==1,"power-on selection")
local function press(button,id)
    local before=starts
    frames(5,{[button]=true})
    frames(2)
    check(starts==before+1 and r(0xEE)==id,button .. " edge or wrap")
end
press("left",count)
press("right",1)
press("A",1)
press("start",1)
for _,id in ipairs(medleys) do
    w(0xEF,id)
    frames(4)
    check(r(s.current_song)==1,"wrong initial part")
    for i=1,2 do
        force=true
        frames(1)
    end
end
check(switched==2*#medleys and attempts>=30,"missing controller or handoff test")
if problem then f:write("error ",problem,"\n")
else f:write("done ",attempts," ",switched,"\n") end
f:close()
emu.exit()
