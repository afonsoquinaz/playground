# Recorded sounds: sources and licences

All files are real recordings, 48 kHz / 16-bit FLAC (lossless; plain git, no LFS), mono (wind: stereo loop). Pages checked 2026-12-23.
Every source file is the **original WAV** offered by the source; none is a lossy preview.
CC0 and public domain need no credit; this list is kept as proof of origin.
Rebuild: `python3 -I tools/make_recorded_sounds.py RAW_DIR` (the raw files are listed at the top of the script).

## Sources

| Key | Title, author | Page | Licence on the page |
|---|---|---|---|
| SNM | "The Free Firearm Sound Effects Library", Still North Media (Ben Jaszczak et al.), Walther PPQ 9 mm master tracks | https://archive.org/details/the-free-firearm-sound-effects-library-by-still-north-media | licence field: `https://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0). Uploaded by a third party; a second mirror, https://github.com/buddingmonkey/FreeFirearmsSFXLibrary, also carries CC0 1.0 |
| BUL | "SSE Library: BULLETS", USC Optical Sound Effects Library (Sunset Editorial), preserved by Craig Smith | https://archive.org/details/SSE_Library_BULLETS | licence field: `https://creativecommons.org/publicdomain/zero/1.0/` (CC0 1.0) |
| MET | "SSE Library: METAL", same collection | https://archive.org/details/SSE_Library_METAL | same, CC0 1.0 |
| WND | "Saurbær, Hvalfjarðarsveit, Western Region, Islande - Outdoor parking, wind and some footsteps", theo.albaric (radio aporee) | https://archive.org/details/aporee_69032_80101 | licence field: `https://creativecommons.org/publicdomain/mark/1.0/` (Public Domain Mark, chosen by the uploader) |

The script can also make boot steps with `--steps`, from "Red Library: Footsteps 2" (USC Optical Sound Effects Library, preserved by
Craig Smith, https://archive.org/details/Red_Library_Footsteps_2, CC0 1.0). They are not used and not kept here.

## Files

"Cut" = cut, start trimmed to the attack, high-pass, fades, peak normalised.
"Film" = cut + light FFT noise reduction (`afftdn`); the source is old 35 mm film sound with almost nothing above 8-10 kHz.

- `S_Pistol_Shot_01.flac`: SNM, `X_38.wav` "gunshot, behind shooter, stereo", shot 1; CC0 1.0; left channel, cut, tail raised by gain compression, -1 dBFS; original
- `S_Pistol_Shot_02.flac`: SNM, `X_38.wav` "gunshot, behind shooter, stereo", shot 2; CC0 1.0; left channel, cut, tail raised by gain compression, -1 dBFS; original
- `S_Pistol_Shot_03.flac`: SNM, `X_38.wav` "gunshot, behind shooter, stereo", shot 3; CC0 1.0; left channel, cut, tail raised by gain compression, -1 dBFS; original
- `S_Pistol_Shot_Front_01.flac`: SNM, `X_39.wav` "gunshot, near distance, front of shooter", shot 1; CC0 1.0; left channel, cut, tail raised by gain compression, -1 dBFS; original
- `S_Pistol_Shot_Front_02.flac`: SNM, `X_39.wav` "gunshot, near distance, front of shooter", shot 2; CC0 1.0; left channel, cut, tail raised by gain compression, -1 dBFS; original
- `S_Pistol_Shot_Front_03.flac`: SNM, `X_39.wav` "gunshot, near distance, front of shooter", shot 3; CC0 1.0; left channel, cut, tail raised by gain compression, -1 dBFS; original
- `S_Pistol_Slide_Rack_01.flac`: SNM, `X_21.wav` "Full cycle", take 1; CC0 1.0; cut, -3 dBFS; original
- `S_Pistol_Slide_Rack_02.flac`: SNM, `X_21.wav` "Full cycle", take 2; CC0 1.0; cut, -3 dBFS; original
- `S_Pistol_Slide_Release_01.flac`: SNM, `X_15.wav` "Drop slide"; CC0 1.0; cut, -3 dBFS; original
- `S_Pistol_Slide_Release_02.flac`: SNM, `X_16.wav` "Drop slide empty mag"; CC0 1.0; cut, -3 dBFS; original
- `S_Pistol_Mag_In_01.flac`: SNM, `X_4.wav` "Insert loaded mag", take 1; CC0 1.0; cut, -3 dBFS; original
- `S_Pistol_Mag_In_02.flac`: SNM, `X_4.wav` "Insert loaded mag", take 2; CC0 1.0; cut, -3 dBFS; original
- `S_Pistol_Mag_Out_01.flac`: SNM, `X_5.wav` "Detach loaded mag", take 1; CC0 1.0; cut, -3 dBFS; original
- `S_Pistol_Mag_Out_02.flac`: SNM, `X_5.wav` "Detach loaded mag", take 2; CC0 1.0; cut, -3 dBFS; original
- `S_Pistol_DryFire_01.flac`: SNM, `X_18.wav` "Dry fire from full trigger position"; CC0 1.0; cut, -3 dBFS; original
- `S_Pistol_DryFire_02.flac`: SNM, `X_19.wav` "Dry fire from reset trigger position"; CC0 1.0; cut, -3 dBFS; original
- `S_Steel_Hit_01.flac`: BUL, "Shooting gallery; hitting metal targets" at 8.4 s; CC0 1.0; film, -1 dBFS; original
- `S_Steel_Hit_02.flac`: BUL, "Shooting gallery; hitting metal targets" at 11.1 s; CC0 1.0; film, -1 dBFS; original
- `S_Steel_Hit_03.flac`: BUL, "Shooting gallery; hitting metal targets" at 17.0 s; CC0 1.0; film, -1 dBFS; original
- `S_Steel_Hit_04.flac`: BUL, "Shooting gallery; hitting metal targets" at 21.8 s; CC0 1.0; film, -1 dBFS; original
- `S_Steel_Hit_05.flac`: MET, "Shooting gallery or anvil" at 0.2 s (the archive itself is unsure which); CC0 1.0; film, -1 dBFS; original
- `S_Steel_Hit_06.flac`: MET, "Shooting gallery or anvil" at 3.8 s (the archive itself is unsure which); CC0 1.0; film, -1 dBFS; original
- `S_Steel_Hit_07.flac`: MET, "Shooting gallery or anvil" at 17.0 s (the archive itself is unsure which); CC0 1.0; film, -1 dBFS; original
- `S_Casing_01.flac`: BUL, "Ejecting shells from 357 magnum pistol" at 9.3 s (floor type not stated); CC0 1.0; film, -6 dBFS; original
- `S_Casing_02.flac`: BUL, "Ejecting shells from 357 magnum pistol" at 15.7 s (floor type not stated); CC0 1.0; film, -6 dBFS; original
- `S_Casing_03.flac`: BUL, "Ejecting shells from 357 magnum pistol" at 19.7 s (floor type not stated); CC0 1.0; film, -6 dBFS; original
- `S_Casing_04.flac`: BUL, "Ejecting shells from 357 magnum pistol" at 21.5 s (floor type not stated); CC0 1.0; film, -6 dBFS; original
- `S_Casing_05.flac`: BUL, "Ejecting shells from 357 magnum pistol" at 22.8 s (floor type not stated); CC0 1.0; film, -6 dBFS; original
- `S_Wind_Field_Loop.flac`: WND, `Egliseroute47.wav`, 2-29 s; Public Domain Mark 1.0; high-pass 40 Hz, 24 s seamless loop with a 3 s equal-power crossfade, -27 dBFS RMS; original
