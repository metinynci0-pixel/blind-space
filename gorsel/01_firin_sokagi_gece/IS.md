# Job 1: Firin Sokagi (Bakery Street) at night

The game: 3D, realistic, third person, Godot 4.7, compatibility renderer (OpenGL), runs on Android phones and Windows. Pictures in `bugun/`: 1 east, 2 west, 3 apartment door, 4 coffee shop, 5 south side, 6 east by day.

Goal: an old, lived-in city street at night, after rain: warm lamps, wet road, worn walls. Realistic, not cartoon.

What looks poor today: the road and the pavement are flat and clean; crossing stripes glow too white; the shop name is plain floating text; walls repeat; the night is a flat blue; there are no puddles, posters, dirt or lit windows.

Deliver in `teslim/`:
1. Seamless textures, JPG, 1024x1024, colour + normal (OpenGL, Y+) + roughness: worn asphalt, pavement slabs, old brick, stained plaster. Names: `asfalt_renk.jpg`, `asfalt_normal.jpg`, `asfalt_puruz.jpg`, and the same for `kaldirim`, `tugla`, `siva`.
2. Transparent PNG decals, 512x512: `su_birikintisi_1..3`, `catlak_1..3`, `yag_lekesi_1..2`, `rogar_kapagi`, `yipranmis_yaya_seridi`.
3. Shop signs, PNG 1024x256: `tabela_back_court_coffee.png`, `tabela_bike_works.png`, `tabela_firin.png` (text: "FIRIN"). Painted wood or enamel, lit from above.
4. Six torn street posters, PNG 512x768, `afis_1..6.png`, invented concerts, boxing nights, lost cat, for rent. Short correct Turkish or English text.
5. Lit window textures at night, PNG 512x512, `pencere_isikli_1..4.png` (curtain, lamp, silhouette-free).
6. One light Godot 4 spatial shader `islak_yol.gdshader` for the Compatibility renderer: wet asphalt with puddles from a mask. No screen-space reflection, no screen texture reads, at most 4 texture reads, must run on a mid-range phone.
7. `ortam_onerisi.md`: exact Godot Environment numbers for this night (ambient colour and energy, fog colour and density, tonemap, exposure, lamp colour, range and energy). No glow or SSAO unless it works on phones.
8. `rapor.md`: the ten things that hurt realism most in the pictures, most important first, one line each, with the fix.

Do not deliver: 3D characters, menus, game code other than the shader.
