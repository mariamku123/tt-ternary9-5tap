# P9 5-tap what-if trial: steps for Ubuntu (WSL)

Roadmap: ▶️ 0 Start · 1 Copy · 2 Add kit · 3 Environment · 4 Run with final settings · 5 Run with density 60 · 6 (optional) 7 taps · 7 Send results

Your release folder `~/ccen621/ternary9` and the tag `p9-rc1` are NOT touched. Everything happens in a copy.
Paste in Ubuntu = right-click or Ctrl+Shift+V.

## 0. Start
Open Docker Desktop (wait until it says "running"), then open Ubuntu.

## 1. Make a copy of the project
`cp -r ~/ccen621/ternary9 ~/ccen621/ternary9_5tap`
Brief: copies the whole release folder (tt tools, tests, runs) into a new folder for the trial.

`cd ~/ccen621/ternary9_5tap`
Brief: go into the copy. All next commands run from here.

## 2. Add the 5-tap kit
Download `p9_5tap_kit.zip` from the chat to your Windows Downloads folder.

`unzip -o /mnt/c/Users/maria/Downloads/p9_5tap_kit.zip -d /tmp/kit && cp -r /tmp/kit/p9_5tap_kit/. .`
Brief: unpacks the kit and copies its files over the copy: src/project.v (TAPS = 5), test/test.py and test/test_bringup.py (handle 5 taps and 2 weight bytes), docs/info.md, info.yaml, and the trial scripts in labs/5tap/.

`git diff --stat`
Brief: shows what changed. Expect 5 files: docs/info.md, info.yaml, src/project.v, test/test.py, test/test_bringup.py.
📸 p9_5tap_01_diff.png

## 3. Environment
`source ~/ccen621/tt-env/bin/activate`
Brief: turns on your Python environment (cocotb, LibreLane).

`export PDK_ROOT=~/ccen621/pdk PDK=gf180mcuD LIBRELANE_TAG=3.0.14`
Brief: tells the tools where the GF180 PDK is and which LibreLane version to use.

## 4. Run with the final settings (density 45 %)
`bash labs/5tap/run_trial.sh 5 45`
Brief: runs RTL tests, then the full LibreLane flow, then GL tests, then prints a 3-tap vs 5-tap table. Takes about 5-15 minutes.
What to expect: RTL 10/10 and 2/2 pass. The flow will probably STOP at global placement with a message like
"GPL-0302 ... suggested target density 0.5x". Simple words: the 5-tap logic fills about half of the core,
so a 45 % packing target is too low; the placer refuses. That is an expected result, not a mistake.
If it does NOT stop and prints the table, skip step 5.
📸 p9_5tap_02_run_d45.png (the last lines on screen)

## 5. Run with density 60 %
`bash labs/5tap/run_trial.sh 5 60`
Brief: same run, with only PL_TARGET_DENSITY_PCT changed to 60 (the value you used before Lab 8). Prints the comparison table and a VERDICT line.
📸 p9_5tap_03_compare_d60.png (the whole table)

## 6. Optional: 7 taps (only if step 5 says CLEAN)
`bash labs/5tap/run_trial.sh 7 75`
Brief: tries 7 taps (estimated about 68 % utilization, so density 75). Each run writes its own folder labs/5tap/T7_d75/.
📸 p9_5tap_04_compare_7tap.png

## 7. Send the results
`cat labs/5tap/T5_d60/compare.txt`
Brief: prints the table again. Copy it into the chat (or send the screenshot).
If a run failed: `tail -40 labs/5tap/T5_d60/harden.log` and paste that.

Note: nothing here touches GitHub. If you later decide to tape out 5 taps, that is a separate step.
