.ifndef SOUND_H
.define SOUND_H

; Exported symbols.
.extrn sound_init:proc
.extrn start_song_header:proc
.ifndef SOUND_HEADER_ONLY
.extrn start_song:proc
.extrn maybe_start_song:proc
.endif
.extrn update_sound:proc
.extrn pause_music:proc
.extrn unpause_music:proc
.extrn is_music_paused:proc
.extrn start_audio_fade_out:proc
.extrn sound_get_current_song:proc
.extrn sound_get_order_pos:proc
.extrn set_play_note_callback:proc
.ifndef NO_MUTABLE_CHANNELS
.extrn mixer_get_muted_channels:proc
.extrn mixer_set_muted_channels:proc
.endif
.extrn current_song:byte

.endif
