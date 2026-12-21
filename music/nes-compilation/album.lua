-- Start Album from the menu and let the actual countdown run through wrap.
local log=assert(io.open(dir.."/trace","w"))
local r=memory.readbyte
local song,ticks,total=0,0,0
local frame,last,problem,done,next_tick
memory.registerexec(s.nmi,1,function()
    if done then return end
    if last and frame~=last+1 then problem="missed or overlapping NMI" end
    last=frame
end)
memory.registerexec(s.activate,1,function()
    if done then return end
    if song>0 then
        log:write(song," ",ticks,"\n")
        if ticks~=durations[song] then problem="wrong duration for selection "..song end
    end
    -- Initial selection plays on the next NMI. Every subsequent selection
    -- waits exactly the configured extra frames, including Album wrap.
    next_tick=frame+1+(song>0 and gap or 0)
    song=song+1
    ticks=0
    if r(0xEF)~=(song-1)%#durations+1 then problem="wrong Album order" end
end)
memory.registerexec(s.music_frame,1,function()
    if done then return end
    if r(0x401)~=0 or r(0xEE)~=(song-1)%#durations+1 then problem="wrong song" end
    if frame~=next_tick then problem="wrong gap or skipped tick at "..song end
    next_tick=frame+1
    if song>#durations then done=true return end
    ticks=ticks+1
    total=total+1
    if ticks>(durations[song] or 0) then problem="failed to advance" end
end)
emu.speedmode("maximum")
for i=1,limit+(2+gap)*#durations+60 do
    frame=i
    if i==16 then joypad.set(1,{A=true}) end
    emu.frameadvance()
    if problem or done then break end
end
if problem then log:write("error ",problem,"\n")
elseif done then log:write("done ",total,"\n") end
done=true
log:close()
emu.exit()
