# Step 1: the owner's look

**Status: closed, 30 December 2026 (D-030).** The owner accepted the complete frontend after a visual walkthrough. The entry below was replaced by part 5.1. Kept as the record. Part of [S1, section 7](s1-demo-entry.md#7-accepted-when). About 15 minutes.

Everything here was already checked by an automatic browser test. This page is for your own eyes: does it look right, and does it read well?

## 1. Open the demo

Open Docker Desktop and wait until it is running. Then, in the project folder:

```powershell
.venv\Scripts\python.exe scripts/local_app.py demo
```

Open `http://127.0.0.1:4173` in Edge or Chrome. Use a private window, so the demo starts as a new visitor.

## 2. The four sizes

Press F12, then Ctrl+Shift+M, and type the size. For 200% zoom, close that tool, make the window full size and press Ctrl and + until it says 200%.

| Size | Look at | Findings |
|---|---|---|
| **1440 × 900** | One main button on the first screen. No pale strip around the page. Grey text is easy to read | P7, P8, B10 |
| **390 × 844** | Tap a case in the list. The case comes into view by itself | B1 |
| **320 × 844** | No step or tab is cut off. Nothing scrolls sideways | B9 |
| **200% zoom** | Small text can be read. Nothing overlaps | P9 |
| Any | The words are plain, and every demo screen says the payments are invented. Button names match what they do | P5, B11 |

At one size, do the whole journey: Start demo, decide both cases, reveal, finish, Start again. Refresh the page once in the middle.

## 3. A historical replay still opens

Press Ctrl+C in the demo window first. Then:

```powershell
.venv\Scripts\python.exe scripts/local_app.py run
```

Open the same address, open **Operator: open a prepared replay**, paste a replay ID that the command printed, and press **Open prepared run**. The screen must say "IEEE-CIS historical replay". Keep screenshots of this part out of Git: they show real dataset rows.

## 4. Record it

| Size | Date | Looks right? | Notes |
|---|---|---|---|
| 1440 × 900 | | | |
| 390 × 844 | | | |
| 320 × 844 | | | |
| 200% zoom | | | |
| Historical replay | | | |

**Already known, and planned for steps 3 and 5:** "0 explicitly missing" beside a field shown as missing, raw time stamps, a pale decision ID, and the text "Formula version: pending-p3-t5".

When all rows are right, say so. B1, B9 (entry), B10, B11 (open button), P5 (entry and queue), P7, P8 and P9 are then closed in [REQUIREMENTS.md](../REQUIREMENTS.md) with the date.
