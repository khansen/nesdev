-- Force an active hit, an external skip, rapid requests and a restart.
-- Capture the effective DAC from the emulator's sound state, not $4011.
local f = assert(io.open(dir .. "/trace","w"))
local frames = assert(io.open(dir .. "/engine","wb"))
local r,w = memory.readbyte,memory.writebyte
local frames_left, stopped, new_song = limit, false, false
local done, failed, nmi, active = false, nil, 0, false
local step, last_stop, dac, stopped_bank = 0, 0, 0, 0
local count, writes = 0, {}
local stop_cycle, port, r6
local function check(ok, why)
    if not ok and not failed then failed=why end
end
local function snapshot(name)
    local state = savestate.create(dir .. "/" .. name .. ".fcs")
    savestate.save(state)
    savestate.persist(state)
end
local function target(id)
    w(0xEF,id)
end
memory.registerexec(s.nmi,1,function()
    if done then return end
    nmi=nmi+1
    if nmi==1 then
        w(0x401,2) -- disable automatic advance for short-duration fixtures
        w(0x500,0x6B)
        if dirty then target(candy) else target(live) end
    end
end)
memory.registerwrite(0x8000,2,function(addr,size,v)
    if addr==0x8000 then
        port=v
    elseif port==0x46 then
        if nmi>0 then
            check(stopped and dac==1 and nmi>last_stop,"R6 changed before the DAC reset")
        end
        r6=v
    end
end)
memory.registerexec(s.activate,1,function()
    if done then return end
    check(stopped and nmi==last_stop+1 and r(0xF1)==stopped_bank, "DMC drain window")
    check(r(0x500)==0x6B,"outside player storage")
    if dirty and step==1 then
        -- A newer request during the drain interval supersedes the first.
        target(live)
        math.randomseed(112)
        for i=0,0xDF do w(i,math.random(0,255)) end
        for i=0x300,0x3FF do w(i,math.random(0,255)) end
        w(0xF1,livebank)
        w(0xF2,firstbank)
    end
end)
memory.registerwrite(0x4015,1,function(a,z,v)
    if nmi>0 and v==0 then
        stopped=true
        last_stop=nmi
        stopped_bank=r6
        stop_cycle=debugger.getcyclescount()
        dac=0
    end
end)
memory.registerexec(s.start_part,1,function()
    if done then return end
    local expected=r(0xEE)==live and livebank or candybank
    check(r6==expected and r(0xF1)==expected,"wrong physical kit")
    check(stopped and dac==1 and r(0x500)==0x6B,"activation")
    check(r(0xF2)==255 and r(s.sound_status)==0 and r(s.mixer+120)==240,"stale player")
    stopped=false
    count=count+1
    new_song=true
end)
memory.registerexec(s.music_frame,1,function()
    writes={}
    active=true
end)
memory.registerwrite(0x4000,0x14,function(a,z,v)
    if stopped and a==0x4011 then
        check(v==0 and nmi>last_stop and debugger.getcyclescount()-stop_cycle>16*428,
              "early DAC reset")
        dac=dac+1
    end
    if active then writes[#writes+1]=string.format("%04X=%02X",a,v) end
end)
memory.registerexec(s.nmi_done,1,function()
    if done or not active then return end
    active=false
    if r(0xEE)==live and frames_left>0 then
        frames:write(memory.readbyterange(0,224),memory.readbyterange(0x300,256))
        local apu=sound.get().rp2a03
        f:write(string.format("live %g %g ", apu.triangle.volume,apu.noise.volume),
                table.concat(writes," "),"\n")
        frames_left=frames_left-1
    end
end)
emu.speedmode("maximum")
for frame=1,limit+80 do
    emu.frameadvance()
    if failed then break end
    if new_song then
        new_song=false
        if r(0xEE)==live then snapshot("clean") end
    elseif nmi>0 and not stopped then
        if step==0 and dirty and r(0xEE)==candy and r(0x4015)%32>=16 then
            snapshot("hit")
            step=1
            target(candy)
        elseif frames_left==0 then
            -- Return to DMC and reselect the same ID while it is still playing.
            if r(0xEE)==live then
                step=2
                target(candy)
            elseif r(0x4015)%32>=16 then
                if step==2 then
                    target(candy)
                    step=3
                elseif step==3 then
                    done=true
                    break
                end
            end
        end
    end
end
if done and count==(dirty and 4 or 3) then f:write("done ",count,"\n")
else f:write("error ",failed or "timeout"," ",step," ",nmi," ",count,"\n") end
done=true
frames:close()
f:close()
emu.exit()
