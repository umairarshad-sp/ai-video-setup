# Instagram review, 10 Dec 2026 (28 reels, data in planning/analytics/2026-12-10_reels.xlsx)

## What the numbers say
- 24 of 28 reels stopped at 140-230 views: Instagram's first test batch, almost all non-followers.
  They did not pass the test, so they were not pushed further.
- The 4 that broke out were short and visual:

| Reel | Length | Views | Format |
|---|---|---|---|
| Water tank: which bucket fills first | 19 s | 2,318 | picture puzzle, pick 1/2/3, puzzle visible on frame 1 |
| 9 coins, 1 fake | 34 s | 709 | picture puzzle (coins + scale) |
| Who stole the painting? (English) | 24 s | 563 | short detective case |
| One match: what to light first | 22 s | 456 | trick riddle, 3 pictured options |

- Length is the clearest lever: under 30 s averaged 1,112 views; 30-40 s averaged 237; 40 s+ averaged 172.
- Long detective cases, "case answer" posts and English duplicates all sat around 150-200.
- Shares are almost zero (13 in total, 0 on the 2K reel), and only 5 follows came from reels (13
  followers). Shares and follows are what push a reel to new people and grow the account.
- Comments come only when the viewer picks a number: 3 Doors got 12 comments.

## Decisions
1. **Main format: "Picture puzzle, pick 1/2/3", 15-22 s.**
   - The puzzle is a picture on frame 1, the options are numbered, and there is at most one short voice line.
   - Then a 3-second countdown, the answer reveal, and a loop back to the start.
2. **Stop:** two-part cases, case-answer posts, English duplicates, and anything over 35 s.
3. **Short re-cuts** (20-25 s) of the good puzzles that ran long: matke, nadi, pehredaar, wit_001, bulb2, pul.
4. **Share and follow triggers:**
   - On-screen and in the caption: "Is dost ko bhejo jo galat jawab dega 😂" (send this to a friend who'd get it wrong).
   - A series name with a number ("Paheli #12") so people follow for the next one.
5. **Pin the top 3 reels** (tank, coins, match) on the profile. Bio: "Roz ek dimagi paheli 🧩 Urdu/Hindi · Comment karo 1, 2 ya 3".
6. **Still missing:** average watch time and skip rate. Instagram shows them only in the app; fill columns O-P of the sheet for the top 4 and 4 weak reels.

## Update: average watch time and skip rate (from the app)

| Reel | Length | Avg watch | Skip rate | Views |
|---|---|---|---|---|
| Who stole the painting? | 24 s | 12 s | **33.8%** | 563 |
| Water tank (Balti) | 19 s | 11 s | **34.9%** | 2,318 |
| 9 coins (Sikka) | 34 s | 14 s | **35.4%** | 709 |
| 3 doors | 38 s | 11 s | 42.3% | 330 |
| One match | 22 s | 9 s | 47.4% | 456 |
| Detective cases (avg of 9) | 34-53 s | 4-9 s | 50-66% | ~165 |
| Case answers (avg of 5) | 33-54 s | 8-13 s | 43-64% | ~185 |
| Sister's age | 30 s | 6 s | 59.7% | 168 |

- **Skip rate decides reach.** Every reel at 35% or below went past 500 views; everything at 42% or above
  stayed near the test batch. The target is a skip rate under 35%.
- **People watch about 10 s whatever the length** (4-14 s everywhere). A 19 s reel watched for 11 s is
  57% watched; a 50 s reel watched for 10 s is 20%. Instagram compares those percentages.
- **What the low-skip reels share on frame 1:** a big, simple picture of the puzzle (pipes, 9 coins, the
  painting scene) and a short hook. What the high-skip reels share: a character starts talking a story
  ("Seth Kareem ne...", "Jab main chhe saal ka tha...") with the puzzle small in a panel, or a dark room.

## Rules from now on (enforced in build_story.py --check)
1. **Frame 1 is the puzzle:** a big picture (at least about half the screen) with numbered options, plus a
   hook of six words or fewer. No character introduction first.
2. **The first spoken line is the question itself** ("Kaunsi balti pehle bharegi?"), not a setup.
3. **Timing:**
   - countdown starts by about 6 s
   - answer by about 10 s
   - total 15-22 s (picture puzzles), at most 25 s for anything else
