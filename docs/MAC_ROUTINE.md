# The day the Mac is on

1. Quit Unreal (Cmd+Q; save if it asks). Leave the Mac plugged in.
2. Open Terminal, paste this line, press Enter:

```
cd ~/Projects/playground && git fetch origin +refs/heads/claude/playground-best:refs/remotes/origin/claude/playground-best && git show origin/claude/playground-best:tools/pg2_day.sh > /tmp/pg2_day.sh && bash /tmp/pg2_day.sh || echo "NOT DONE. Copy this to Claude."
```

3. It first makes a safe copy of the work, then shows a list and asks **one question**: may this go to the public repository? Type `yes` or `no`.
   With `no`, everything still runs, but only on this Mac.
4. Then hands off mouse and keyboard for about 10 minutes (longer the first time). At the end a page with all pictures opens.

It ends with **DONE** or **STOPPED**. If it stops, nothing is lost: send Claude what it shows. The same line can be pasted again at any time;
it goes on where it stopped. Please do not use the old `./tools/pg.sh test` any more: it sends its results without asking.

## Later, on another day

**Speed.** Packages the game (the first time can take an hour), then starts it about 20 times for 15 to 25 minutes. Close other programs.

```
cd ~/Projects/playground && ./tools/pg2_speed.sh
```

**The soldier**, in a browser: open the [Survivalist page](https://www.fab.com/listings/e1889c29-c104-4623-8239-4e11f8993215), sign in with the Epic account
and read its licence. "Personal" is free for people with under $100,000 a year in revenue. If that is fine, add it to the library, then in Unreal:
Window > Fab > My Library > Survivalist > Add to Project (version 5.4).

**Play the new range by hand:** `./tools/pg2.sh look`. The test builds L_Range2 again each time, so changes made in it by hand are lost. The old level: `./tools/pg.sh open`.

## What the line does

- **Keeps** all work twice before anything else: a copy in `Playground-backups` in the home folder, and a branch `mac/full-...` that is never sent.
- **Sends**, after a `yes`, one new commit that holds exactly the list shown: C++ code, project file, scripts, documents. Unreal's own files, settings, anything large,
  and files with an e-mail address, a home folder or something like a password stay on the Mac and are listed.
- **Joins** the new files, and undoes that if both sides changed the same file.
- **Tests.** Results: `docs/shots/range2`. Connecting the arms and sounds to the weapon is then work for Claude: `mac_join/README.md`.
