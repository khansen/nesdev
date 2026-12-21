# Album and menu order. Both parts of a medley travel together.
SONGS := a-day-in-the-life \
    bob-omb-battlefield \
    candy-shop \
    castlevania-the-adventure \
    commando-rambo-combo \
    countdown-to-extinction \
    deadlock \
    desert-dream \
    dire-dire-docks \
    double-dragon-ii-vs-f1 \
    eh-eh \
    eight-bit-or-not \
    end-of-a-long-road \
    everybodys-changing \
    fade-into-a-dark-nes \
    fort-boyard-mashup \
    froeken-franzen \
    game-of-thrones-mashup \
    happy-xmas-vs-smb3 \
    harder-better-faster-stronger \
    help \
    i-want-to-break-free \
    imagine \
    inferiority-complex \
    is-it-scary \
    last-christmas \
    legend-of-the-black-shawarma \
    levva-livet \
    libertango \
    live-and-learn \
    love-is-a-blue-bomber \
    mega-jean-trooper \
    melting-pot-of-songs \
    melting-pot-of-songs-2 \
    merry-xmas-everybody \
    moon-magic \
    mr-brownstone \
    onward-ride \
    puppies-are-forever \
    pyt \
    ripe-seeds-praying-hands \
    road-to-confrontation \
    satellite-one \
    save-all-your-kisses \
    save-your-tears \
    smooth-criminal \
    somebody \
    super-castlevania-iv-stage-2 \
    super-mario-land-ending \
    super-mario-land-world-1 \
    super-mario-vs-lady-madonna \
    sweet-child-o-mine \
    the-name-of-the-game \
    the-ocean \
    the-swing-of-things \
    the-way-you-make-me-feel \
    there-must-be-an-angel \
    trans-atlantic \
    trojan-mashup \
    wanna-be-startin-somethin \
    welcome-to-paradise \
    wishmaster

# Triangle display scales only. Playback uses the original envelopes.
VISUALIZER_eh-eh := 1
VISUALIZER_libertango := 2
VISUALIZER_love-is-a-blue-bomber := 3
VISUALIZER_ripe-seeds-praying-hands := 3

# Display-only names. Two of the 28 safe columns hold the cursor and gap.
TITLE_eh-eh := Eh, Eh (Nothing Else)
TITLE_harder-better-faster-stronger := Harder Better Faster Str.
TITLE_legend-of-the-black-shawarma := Legend of Black Shawarma
TITLE_melting-pot-of-songs := Melting Pot of Songs I
TITLE_melting-pot-of-songs-2 := Melting Pot of Songs II
TITLE_pyt := PYT (Pretty Young Thing)
TITLE_super-castlevania-iv-stage-2 := Super Castlevania IV St. 2
TITLE_super-mario-vs-lady-madonna := Mario vs Lady Madonna
TITLE_wanna-be-startin-somethin := Wanna Be Startin' Somethin

# Album and Shuffle advance points in active ticks. Aim for 30 quiet ticks
# after the fade. With the louder mix, Eh, Eh has 14 and Libertango has 26.
# Recheck the ending when a song changes.
# Other arrangements use the normal 60-tick margin before the loop.
TICKS_a-day-in-the-life := 11939
TICKS_candy-shop := 14106
TICKS_castlevania-the-adventure := 17272
TICKS_commando-rambo-combo := 8864
TICKS_countdown-to-extinction := 13200
TICKS_eh-eh := 8830
TICKS_eight-bit-or-not := 7424
TICKS_everybodys-changing := 11359
TICKS_fort-boyard-mashup := 13586
TICKS_froeken-franzen := 12750
TICKS_game-of-thrones-mashup := 14721
TICKS_harder-better-faster-stronger := 12160
TICKS_help := 9897
TICKS_i-want-to-break-free := 10894
TICKS_inferiority-complex := 12680
TICKS_is-it-scary := 16924
TICKS_last-christmas := 10603
TICKS_legend-of-the-black-shawarma := 23471
TICKS_levva-livet := 12347
TICKS_libertango := 15422
TICKS_live-and-learn := 14751
TICKS_melting-pot-of-songs-2 := 12368
TICKS_mr-brownstone := 12708
TICKS_pyt := 13462
TICKS_ripe-seeds-praying-hands := 8909
TICKS_road-to-confrontation := 5948
TICKS_smooth-criminal := 14541
TICKS_super-castlevania-iv-stage-2 := 11262
TICKS_super-mario-land-world-1 := 11741
TICKS_sweet-child-o-mine := 16735
TICKS_the-name-of-the-game := 12741
TICKS_the-ocean := 11777
TICKS_the-swing-of-things := 15402
TICKS_the-way-you-make-me-feel := 16497
TICKS_there-must-be-an-angel := 12046
TICKS_trojan-mashup := 14054
TICKS_wanna-be-startin-somethin := 21192
