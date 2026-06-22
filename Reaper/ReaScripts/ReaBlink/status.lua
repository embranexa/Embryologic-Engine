function log(s)
    reaper.ShowConsoleMsg(tostring(s))
end

-- reaper.ClearConsole()

log('enabled: ')
log(reaper.Blink_GetEnabled())
log('\n')

log('master: ')
log(reaper.Blink_GetMaster())
log('\n')

log('puppet: ')
log(reaper.Blink_GetPuppet())
log('\n')

log('sync: ')
log(reaper.Blink_GetStartStopSyncEnabled())
log('\n')

log('clock: ')
log(reaper.Blink_GetClockNow())
log('\n')

log('playing: ')
log(reaper.Blink_GetPlaying())
log('\n')

log('time of playing: ')
log(reaper.Blink_GetTimeForPlaying())
log('\n')

log('audio buffer size: ')
log(reaper.Blink_GetAudioBufferTimingInfo())
log('\n')

log('timeline offset: ')
log(reaper.Blink_GetTimelineOffset())
log('\n')

log('phase: ')
log(reaper.Blink_GetPhaseAtTime(0,0))
log('\n')

