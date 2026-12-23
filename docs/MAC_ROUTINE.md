# The day the Mac is on

Quit Unreal first (Cmd+Q; save if it asks). Then open Terminal and paste one line at a time.
Every line says at the end whether it worked. If one says STOPPED, do not go on: send Claude what it shows.

**1. Save** the project work that is only on this Mac. Changes nothing in the project folder. Makes a new branch and a copy in
`Playground-backups` in the home folder, says if it finds other unsent work, shows the list, then asks whether to send it. Unreal's binary files stay on the Mac. The repository is public, so look at the list and type `yes`.

```
cd ~/Projects/playground && git fetch origin && git show origin/claude/playground-best:tools/pg2_save_mac_work.sh > /tmp/pg2_save.sh && bash /tmp/pg2_save.sh
```

**2. Join** with the new files. Undoes itself if both sides changed the same file.

```
cd ~/Projects/playground && git show origin/claude/playground-best:tools/pg2_join.sh > /tmp/pg2_join.sh && bash /tmp/pg2_join.sh
```

**3. Test.** Copies Epic's pistol poses out of the installed Unreal, then plays by itself for about 10 minutes. Hands off mouse and keyboard.

```
cd ~/Projects/playground && ./tools/pg2_get_pistol_anims.sh; ./tools/pg2.sh test
```

Send Claude: the last line of each step. The pictures and the report go to the branch by themselves (`docs/shots/range2`).

**4. Speed**, when step 3 worked. Packages the game (the first time can take an hour), then starts it about 20 times for 15 to 25 minutes.
Plug the Mac in, close other programs, and leave the game window in front.

```
cd ~/Projects/playground && ./tools/pg2_speed.sh
```

**5. The soldier**, in a browser, whenever convenient: open the [Survivalist page](https://www.fab.com/listings/e1889c29-c104-4623-8239-4e11f8993215),
sign in with the Epic account, choose **Personal** (free), add to library. In Unreal: Window > Fab > My Library > Survivalist > Add to Project (version 5.4).

To play the new range by hand: `./tools/pg2.sh look`. (The test rebuilds it each time, so do not edit L_Range2 by hand.) The old level is still there: `./tools/pg.sh open`.
Wiring the arms and the sounds to the weapon is work for Claude, once step 1 has made the weapon code readable: `mac_join/README.md`.
