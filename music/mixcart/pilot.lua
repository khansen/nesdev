-- The Python harness supplies the linked symbols and one-based selection.
local r, w, reg = memory.readbyte, memory.writebyte, memory.getregister
local cycles = debugger.getcyclescount
local log = assert(io.open(dir .. "/trace","w"))
local file = assert(io.open(dir .. "/test.nes","rb"))
local rom = file:read("*a")
file:close()
local function byte(bank, offset)
    return rom:byte(17 + bank*8192 + offset)
end
local function emit(...)
    log:write(table.concat({...}," "), "\n")
end
local done, problem = false, nil
local function check(ok, why)
    if not ok and not problem then problem = why end
end

local nmi, last, active, frame = nil, nil, false, 0
local peak, vblank, stack, missed = 0, 0, 512, 0
local uploading, writes_this_blank, max_writes = false, 0, 0
local tick, reads, launches, transfers, switches = 0, 0, 0, 0, 0
local writes, parts = {}, {}
local mapper, r6, r7, selected = 0, nil, nil, nil
local reset_banks = {0,2,4,5,6,7,0,0}
local init = 0
local function setup(addr, size, value)
    local order = {0xE000,0xA000,0xA001}
    init = init + 1
    check(not nmi and value==0 and addr==order[init], "mapper init")
end
for _,addr in ipairs({0xE000,0xA000,0xA001}) do memory.registerwrite(addr,1,setup) end
memory.registerwrite(0x8000,2,function(addr,size,v)
    if done then return end
    if addr==0x8000 then
        check(not selected and v>=64 and v<=71, "bank select mode or interleaved select")
        selected = v-64
        return
    end
    if mapper<8 then
        check(selected==mapper and v==reset_banks[mapper+1] and not nmi,"power-on banks")
    else
        check(nmi and ((selected==6 and v<62) or (selected==7 and v<64)), "mapper ownership")
        if selected==6 then
            check(not active and r(0xEE)==choice and v==bank, "R6 changed while playing")
        else
            switches = switches + 1
        end
    end
    if selected==6 then r6=v elseif selected==7 then r7=v end
    mapper=mapper+1
    selected=nil
end)

memory.registerwrite(0x100,256,function(addr)
    if nmi then stack=math.min(stack,addr) end
end)
memory.registerexec(s.nmi,1,function()
    if done then return end
    check(not nmi and (not last or frame>last), "overlapping NMI")
    if last then missed=missed+frame-last-1 end
    nmi=cycles()
    uploading,writes_this_blank=true,0
    if not last then
        check(mapper==8 and init==3, "incomplete mapper reset")
        w(0x401,2) -- Singles keeps the full loop and tail under test
        w(0xEF,choice)
    end
    last=frame
end)
-- PPUMASK is write-only. A DMC fetch can corrupt a PPUDATA read even
-- when the emulator happens to return the correct credit tiles.
local rendering, loading_credits
memory.registerwrite(0x2001,1,function(addr,size,v)
    rendering = v % 32 >= 8
    check(not (loading_credits and rendering), "rendering during credit load")
end)
memory.registerexec(s.load_credits,1,function()
    check(rendering == false, "rendering during credit load")
    check(r(0x4015) % 32 < 16, "DMC active during credit load")
    loading_credits = true
end)
memory.registerexec(s.draw_overlay,1,function() loading_credits = false end)
memory.registerwrite(0x2007,1,function()
    if uploading then writes_this_blank=writes_this_blank+1 end
end)
memory.registerexec(s.video_done,1,function()
    uploading=false
    max_writes=math.max(max_writes,writes_this_blank)
    if not done then vblank=math.max(vblank,cycles()-nmi) end
end)
memory.registerexec(s.music_frame,1,function()
    if done then return end
    check(r6==bank and r(0xEE)==choice and r(0xF1)==bank, "wrong selection")
    active=true
    tick=tick+1
    if tick==1 then
        for a=0x2260,0x229F do
            check(ppu.readbyte(a)==0,"expected two blank rows above credits")
        end
        for i=1,#credits do
            check(ppu.readbyte(0x22A0+i-1)==credits:byte(i),"wrong credit tile "..i)
        end
    end
    writes={}
end)
memory.registerexec(s.start_part,1,function()
    if done then return end
    parts[#parts+1]=reg("a")
    check(r6==bank, "part in wrong R6")
    emit("part",tick,reg("a"),r(s.sound_status),r(s.mixer+120),r(0xEB)+256*r(0xEC))
end)
-- Observe the live accumulator immediately after LDA (pattern),Y.
if wrong_bank then
    -- Change the hardware mapping just before LDA, leaving the cache
    -- intact. Choose a differing byte even in mostly empty editions.
    memory.registerexec(after_read-2,1,function()
        if not wrong_bank then return end
        local offset=r(zp)+256*r(zp+1)+reg("y")-0xA000
        for b=0,63 do
            if byte(b,offset)~=byte(r7,offset) then
                w(0x8000,0x47)
                w(0x8001,b)
                wrong_bank=false
                break
            end
        end
    end)
end
if skip_second then
    memory.registerexec(s.finish_frame,1,function() w(0xE7,255) end)
end
memory.registerexec(after_read,1,function()
    if done then return end
    local p = r(zp)+256*r(zp+1)+reg("y")
    local i = r(s.track_index)
    check(active and i<5 and reg("x")==13*i and r7==r(s.track_bank+i)
          and r7==r(0xF2) and p>=0xA000 and p<0xC000
          and reg("a")==byte(r7,p-0xA000), "R7 pattern fetch")
    reads=reads+1
end)

local note, start, length, previous, address_latch, size_latch
memory.registerexec(s.play_dmc_sample,1,function()
    if not done then note=reg("a") end
end)
memory.registerwrite(0x4000,0x16,function(addr,size,v)
    if addr==0x4015 and loading_credits then
        check(v % 32 < 16, "DMC start during credit load")
    end
    if done or not active or addr==0x4014 then return end
    trace_write()
    if addr==0x4012 then address_latch=0xC000+64*v end
    if addr==0x4013 then size_latch=16*v+1 end
    if addr==0x4015 and v==0x1F then
        start,length=address_latch,size_latch
        check(note and r6==bank and start and length and start+length<=0xE000, "DMC launch")
        emit("sample",tick,note or -1,r6)
        note,previous=nil,nil
        launches=launches+1
    end
    writes[#writes+1]=string.format("%04X=%02X",addr,v)
end)

-- In builds with read hooks, FCEUX's DMCDMA performs four consecutive
-- X6502_DMR reads per byte. A lone read can be the 6502's discarded read
-- when an indexed instrument or table lookup crosses a page.
if memory.registerread and sample_end>0 then
    local prior, clock, run
    memory.registerread(0xC000,sample_end,function(addr,size,v)
        if done then return end
        local here=cycles()
        if addr==prior and here==clock+1 then run=run+1 else run=1 end
        prior,clock=addr,here
        if run~=4 then return end
        run=0
        check(r6==bank and start and addr>=start and addr<start+length
              and v==byte(r6,addr-0xC000), "DMA escaped the mapped sample")
        check(addr==(previous and previous+1 or start), "noncontiguous DMC DMA")
        previous=addr
        transfers=transfers+1
    end)
end

-- Note-cut commands leave the volume envelope running but zero the
-- pulse/triangle period. Check the meter against the mixer, including
-- sustained notes immediately after each cut. Noise has no period gate.
local triangle_scale=({[1]=2, [2]=4, [3]=1.5})[visualizer] or 1
local bars={}
for width=0,15 do
    bars[width]=string.rep(string.char(5),math.min(width,12))
              ..string.rep(string.char(6),math.max(0,width-12))
              ..string.rep(string.char(4),15-width)
end
local function check_meters()
    for ch=0,3 do
        local voice=s.mixer+13*ch
        local envelope=voice+4*13
        local vol=math.floor(r(envelope+4)/16)
        local master=math.floor(r(envelope+8)/16)
        local width=math.floor(vol*master/15)  -- full volume, no mutes in this trace
        if ch<3 and r(voice+1)==0 and r(voice+2)==0 then width=0 end
        if ch==2 then width=math.min(15,math.floor(width*triangle_scale)) end
        if memory.readbyterange(0x601+ch*16,15)~=bars[width] then
            check(false, "meter at tick "..tick.." channel "..ch.." expected width "..width)
        end
    end
end

memory.registerexec(s.nmi_done,1,function()
    if done then return end
    check(nmi and not selected, "NMI exit with unfinished mapper write")
    peak=math.max(peak,cycles()-nmi)
    nmi=nil
    if active then
        check_meters()
        trace_tick()
        emit("tick",tick,table.concat(writes," "))
        active=false
        if tick==limit then done=true end
    end
end)
emu.speedmode("maximum")
for i=1,limit+60 do
    frame=i
    emu.frameadvance()
    if done or problem then break end
end
if problem then emit("error",tick,problem)
elseif done then
    emit("done",peak,vblank,512-stack,reads,switches,launches,
         memory.registerread and transfers or -1,max_writes,missed)
end
done=true
trace:close()
log:close()
emu.exit()
