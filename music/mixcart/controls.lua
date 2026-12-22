-- Drive the actual UI. Run once for each possible power-on PRG mode.
local f = assert(io.open(dir .. "/trace","w"))
local r,w = memory.readbyte, memory.writebyte
local function word(a) return r(a)+256*r(a+1) end
local function clock(n) w(0xEB,n%256) w(0xEC,math.floor(n/256)) end
local failed, done
local function check(ok, why)
    if not ok and not failed then failed=why end
end
local function frames(n,buttons)
    for i=1,n do
        joypad.set(1,buttons or {})
        emu.frameadvance()
    end
end
local function press(key)
    frames(1,{[key]=true})
    frames(1)
end
local boots, starts, strobes, ticks, seq, mix, clicks, stops, hits = 0,0,0,0,0,0,0,0,0
local loading, engine, last, force, pending, fault, frozen
local resume_writes
local peak, display, parts = 0,0,0
local function cycle() return debugger.getcyclescount() end
local function sample_active() return r(0x4015)%32>=16 end
memory.registerexec(s.reset,1,function()
    boots=boots+1
    w(0x8000,0x86+mode)
    w(0x8001,53)
    w(0x8000,0x87+mode)
    w(0x8001,41)
    local addr=mode==0 and 0x8000 or 0xC000
    check(r(addr)==first and r(0xA000)==second,"initial mapping")
end)
memory.registerexec(s.nmi,1,function()
    if done then return end
    check(not last,"overlapping NMI")
    last=cycle()
    strobes=0
end)
memory.registerexec(s.video_done,1,function()
    if last then display=math.max(display,cycle()-last) end
end)
memory.registerwrite(0x4016,1,function(addr,size,value)
    if value==1 then strobes=strobes+1 end
end)
-- Inject a spurious A into one completed poll, or make all four
-- disagree. The actual strobes and reads still run under looping DMC.
memory.registerexec(after_poll,1,function()
    if not fault then return end
    if fault==4 then w(0xF3,strobes)
    elseif fault==strobes then w(0xF3,128) end
end)
memory.registerexec(s.activate,1,function() starts=starts+1 loading=true end)
memory.registerexec(s.sequencer_tick,1,function() seq=seq+1 end)
memory.registerexec(s.mixer_tick,1,function() mix=mix+1 end)
memory.registerexec(s.music_frame,1,function()
    ticks=ticks+1
end)
memory.registerwrite(0x4000,22,function(a,size,v)
    if resume_writes then resume_writes[a]=true end
    if a==0x4003 and r(0x400)~=2 then clicks=clicks+1 end
    if a==0x4015 then
        if v==0 then stops=stops+1 end
        if v==31 then hits=hits+1 end
    end
    if frozen then
        check(a<=0x4003 or (a==0x4015 and v==1),"non-pulse write during pause")
    end
end)
memory.registerexec(s.finish_frame,1,function()
    if not force then return end
    local part=r(s.current_song)
    w(s.tracks+2,r(0xE6+part))
    w(s.sound_status,0x12)
    w(s.mixer+120,0x80)
    pending={3-part,r(0xF1),word(0xEB),memory.readbyterange(s.mixer,121)}
    force=nil
end)
memory.registerexec(s.nmi_done,1,function()
    if done then return end
    check(strobes>=2 and strobes<=4,"controller confirmation")
    if loading then
        check(word(0xEB)==durations[r(0xEE)],"wrong catalog duration")
        loading=nil
    end
    if engine then
        check(engine==memory.readbyterange(0,224)..memory.readbyterange(0x300,256),
              "visualizer modified engine state")
        check(r(0x5FF)==0x3A and r(0x650)==0xA3,"meter buffer guard")
        engine=nil
    end
    peak=math.max(peak,cycle()-last)
    last=nil
    if pending then
        check(r(s.current_song)==pending[1] and r(0xF1)==pending[2],"wrong part or R6")
        check(word(0xEB)==math.max(0,pending[3]-1),"countdown restarted")
        check(r(s.sound_status)==0x12 and memory.readbyterange(s.mixer,121)==pending[4],
              "volume, mute or mixer reset")
        pending=nil
        parts=parts+1
    end
end)

local function screen_text(x,y,text)
    for i=1,#text do
        check(ppu.readbyte(0x2000+32*y+x+i-1)==string.byte(text,i),
              "tile at "..(x+i-1)..","..y.." expected "..string.byte(text,i))
    end
end
memory.registerexec(s.visual_frame,1,function()
    engine=memory.readbyterange(0,224)..memory.readbyterange(0x300,256)
end)
local function root_cursor(selected)
    check(r(0x400)==0 and r(0x402)==selected,"main menu selection "..selected)
    for i,label in ipairs({"ALBUM","SHUFFLE","SINGLES"}) do
        local row=16+3*(i-1)
        screen_text(13,row,label)
        check(ppu.readbyte(0x2000+32*row+11)==(i-1==selected and 1 or 0),
              "main menu cursor at "..label)
    end
end
local function menu(n)
    press("start")
    check(r(0x400)==3 and r(0x407)==0,"pause menu option "..n)
    for i=1,n do press("down") end
    press("A")
    if n==4 then frames(2) end  -- let the menu redraw, even on a one-tick edition
end
local function memory_state()
    return memory.readbyterange(0,224)..memory.readbyterange(0x300,256)..memory.readbyterange(0xEB,2)
end
emu.speedmode("maximum")
frames(14)
w(0x5FF,0x3A) w(0x650,0xA3)
check(boots==1 and starts==0 and r(0x400)==0 and r(0x402)==0,"power-on menu")
-- Loop a fast sample during idle polling and synthetic disagreements.
w(0x4010,0x4F) w(0x4012,0) w(0x4013,4) w(0x4015,31)
frames(10)
for _,i in ipairs({1,2,4}) do
    fault=i
    frames(1)
    fault=nil
    check(strobes==(i==1 and 3 or 4) and r(0xF3)==0 and r(0xF4)==0
          and starts==0 and sample_active(),"glitch "..i)
end
w(0x4015,0) w(0x4010,0)
root_cursor(0)
screen_text(11,12,edition_date)
screen_text(9,26,"MADE IN NORWAY")
frames(5,{select=true})
frames(1)
root_cursor(1)
check(clicks==1,"held Select repeated")
press("select") root_cursor(2)
press("select") root_cursor(0)
press("down") root_cursor(1)
press("up") root_cursor(0)
frames(5,{up=true})
frames(1)
root_cursor(2)
check(clicks==6,"held Up repeated")
press("down") root_cursor(0)
press("up") root_cursor(2)
local moves=clicks
press("A")
frames(2)
check(r(0x400)==1 and r(0x403)==1 and clicks==moves,"enter Singles")
local pages=math.ceil(count/12)
for p=1,pages do
    if pages>1 then screen_text(20,2,"PAGE "..p.."/"..pages)
    else screen_text(20,2,string.char(0)) end
    for i=1,12 do
        local title=titles[(p-1)*12+i]
        if title then screen_text(4,2+2*i,title) end
    end
    if pages>1 then press("right") frames(2) end
end
local before=clicks
press("left")
check(r(0x404)==pages-1 and r(0x403)==(pages-1)*12+1,"wrap left")
press("right")
check(r(0x403)==1 and clicks==before+(pages>1 and 2 or 0),"wrap right or blocked sound")
if count>12 then
    for i=1,11 do press("select") end
    press("left")
    check(r(0x403)==count and r(0x406)==(count-1)%12,"last-page clamp")
    press("down")
    check(r(0x403)==1,"wrap last to first")
end
press("up")
check(r(0x403)==count,"Singles wrap up")
press("B")
check(r(0x400)==0 and r(0x402)==2,"back from list")
press("start")
press("up")
press("start")
frames(4)
check(starts==1 and r(0xEE)==count and r(0x401)==2,"play highlighted song")
screen_text(2,4,titles[count])
screen_text(0,19,string.rep(string.char(0),64))
screen_text(0,21,last_credits)
screen_text(0,27,string.rep(string.char(0),32))
screen_text(22,18,"F")
clock(1)
frames(4)
check(word(0xEB)==0 and starts==1,"Singles advanced")
for i,key in ipairs({"up","down","left","right","select"}) do
    press(key)
    check(r(s.sound_status)==2^i-1,"mute mapping for "..key)
end
press("A")
check(r(s.mixer+120)==240,"master upper limit")
press("B")
check(r(s.sound_status)==31 and r(s.mixer+120)==224,"mute or master")
-- Put a delayed duty change exactly one active tick away.
w(s.mixer+10,1)
w(s.mixer+9,64)
w(s.mixer+8,0x30)
clock(300)
screen_text(22,18,"E")
for i=0,4 do check(ppu.readbyte(0x210E+i*64)==2,"mute display") end
local ram=memory_state()
local sq,mx,off,tones,notes=seq,mix,stops,clicks,hits
press("start")
check(stops==off+1 and not sample_active(),"pause silence")
frozen=true
screen_text(0,19,string.rep(string.char(0),64))
local options={"RESUME","RESTART","PREV SONG","NEXT SONG","QUIT"}
screen_text(0,26,string.rep(string.char(0),32)) -- no fifth artist below Quit
for i,label in ipairs(options) do
    local y=20+i
    -- Check the full width to catch stale names on either side of the menu.
    local cursor = i==1 and 1 or 0
    screen_text(0,y,string.rep(string.char(0),10)..string.char(cursor,0)..label..
        string.rep(string.char(0),32-12-#label))
    -- Both attribute rows must use palette 0 (white text, yellow cursor).
    for x=10,21,2 do
        local attr=ppu.readbyte(0x23C0+8*math.floor(y/4)+math.floor(x/4))
        local shift=4*math.floor(y%4/2)+2*math.floor(x%4/2)
        check(math.floor(attr/2^shift)%4==0,"pause palette at "..x..","..y)
    end
end
check(ppu.readbyte(0x22AA)==1,"Resume cursor")
press("up")
check(r(0x407)==4 and ppu.readbyte(0x232A)==1,"cursor up")
press("select")
frames(64)
frozen=false
check(clicks==tones+2 and stops==off+1 and hits==notes,"menu sound isolation")
check(seq==sq and mix==mx and memory_state()==ram and r(s.mixer+10)==1
      and r(s.mixer+9)==64,"paused engine changed")
-- Pause clears the pulse length counters. A later pitch change must
-- not conceal a failure to reload them on the first active tick.
resume_writes={}
frames(1,{B=true})
check(mix==mx+1 and resume_writes[0x4003] and resume_writes[0x4007],
      "missing pulse reload on first resumed tick")
resume_writes=nil
frames(1)
screen_text(0,19,string.rep(string.char(0),64))
screen_text(0,21,last_credits)
screen_text(0,27,string.rep(string.char(0),32))
check(r(0x400)==2 and word(0xEB)==298 and seq==sq+2 and mix==mx+2
      and hits==notes and r(s.sound_status)==31 and r(s.mixer+120)==224,"resume")
menu(1)
check(starts==2 and r(0xEE)==count and r(s.sound_status)==0 and r(s.mixer+120)==240,"restart")
menu(3)
check(r(0xEE)==1,"next wraps")
menu(2)
check(r(0xEE)==count,"prev wraps")
menu(4)
check(r(0x400)==1 and r(0x403)==count,"quit to highlight")
press("B")
press("select")
check(r(0x402)==0,"return to Album")
-- Exercise both confirm buttons across the two power-on mapping runs.
local confirm=mode==0 and "A" or "start"
press(confirm)
clock(3)
local t=ticks
frames(3)
screen_text(17,2,"SONG 1 OF "..count)
check(ticks==t+3 and word(0xEB)==0 and r(0xEF)==1%count+1,"auto duration")
frames(2)
check(r(0xEE)==1%count+1 and r(0x401)==0,"Album sequence")
local function wait_gap()
    local elapsed, active, starts_before, samples = ticks, word(0xEB), starts, hits
    local sequence, mixer = seq, mix
    frames(gap)
    check(ticks==elapsed and seq==sequence and mix==mixer and word(0xEB)==active
          and starts==starts_before and hits==samples,
          "music advanced during automatic gap")
    clock(300)
    frames(1)
    check(ticks==elapsed+1 and word(0xEB)==299,"wrong first tick after automatic gap")
end
wait_gap()
if gap>0 then
    -- Pause freezes the gap. A manual restart instead cancels it.
    clock(1)
    frames(3)
    local before,left=ticks,gap
    local function check_gap_display()
        check(r(s.mixer+120)==224 and r(s.sound_status)==1,"gap input lost")
        check(ppu.readbyte(0x2256)==string.byte("E"),"stale volume during gap")
        check(ppu.readbyte(0x210E)==2,"stale pulse mute during gap")
    end
    if gap>=3 then
        -- Read the uploaded tiles after the next VBlank, still inside the gap.
        frames(1,{B=true,up=true})
        frames(1)
        left=left-2
        check_gap_display()
    end
    press("start")
    frames(3)
    check(r(0x400)==3 and ticks==before,"pause during gap")
    if gap>=3 then check_gap_display() end
    clock(300)
    frames(1,{B=true})
    frames(left-1)
    check(ticks==before and word(0xEB)==300,"gap ran while paused")
    frames(1)
    check(ticks==before+1,"resume lost first tick")
    clock(1)
    frames(3)
    menu(1)
    clock(300)
    frames(1)
    check(ticks==before+3 and word(0xEB)==299,"manual restart retained gap")
end
menu(4)
check(r(0x400)==0 and r(0x402)==0,"quit to root")
press("down")
local seed=(r(0x409)+1)%256  -- input increments entropy before seeding
press(confirm)
clock(300)
local initial=r(0xEE)
check(r(0x401)==1 and initial==r(0x480),"Shuffle start")
if count>1 then
    -- End the bag on its first song and reuse its seed. The first
    -- draw must collide, so the player must swap the first two slots.
    w(0x408,count-1)
    w(0x40A,seed)
    clock(1)
    frames(3)
    wait_gap()
    check(r(0xEE)~=initial and r(0x481)==initial,"forced shuffle boundary repeat")
    clock(300)
end
menu(2)
check(r(0xEE)==r(0x480+count-1),"Shuffle previous")
menu(4)
press("A")
-- Two whole shuffled bags using exactly one active tick per song.
local prev
for bag=1,2 do
    local seen={}
    for i=1,count do
        local id=r(0xEE)
        check(id>=1 and id<=count and not seen[id],"shuffle permutation")
        check(count==1 or id~=prev,"shuffle boundary repeat")
        seen[id]=true
        prev=id
        clock(1)
        frames(3+gap)
    end
end
clock(300)
menu(4)
for _,id in ipairs(medleys) do
    w(0x401,2)
    w(0xEF,id)
    frames(4)
    check(r(s.current_song)==1,"wrong initial part")
    for i=1,2 do force=true frames(1) end
end
check(parts==2*#medleys,"missing medley checks")
check(peak<29600 and display<2200,"NMI budget "..peak.." display "..display)
done=true
if failed then f:write("error ",failed,"\n")
else f:write("done ",peak," ",display," ",parts,"\n") end
f:close()
emu.exit()
