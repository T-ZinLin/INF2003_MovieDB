# MovieDB | Demonstration run sheet

**The four browser windows occupy 2:03 of the 9:15 presentation.** Narration continues while the operator clicks. The talk follows one search into a profile, with one SQL report in between. Use one operator and one browser session across all speakers. Change the visible speaker name when the voice changes.

## Before recording

- [ ] Start the existing MySQL service on 3306 and the established MongoDB instances on 27017 and 27018 using the [recovery runbook](live_integration_recovery.md#repeatable-powershell-startup). On the verified machine, start Flask from the repository root with `& '.\.venv\Scripts\python.exe' run_app.py --demo`. If a known MovieDB instance already serves the persistent demo, reuse it. [Startup and troubleshooting](user_manual.md)
- [ ] Open [Connection status](http://127.0.0.1:5000/health) and verify that both catalogue cards show **Connected**. Separately open [Demo movies](http://127.0.0.1:5000/demo-movies) and check that **+ Create movie** is available. The second check distinguishes enabled demo mode from a healthy read-only catalogue. Use port 5000 for this recording.
- [ ] Prepare tab A at [Search movies](http://127.0.0.1:5000/movies) with an empty search box. In tab B prepare [Genre Trends](http://127.0.0.1:5000/analytics) with **Action**, **From year (included)** **2019** and **Before year (excluded)** **2020**. Leave the report unsubmitted.
- [ ] In tab C open **+ Create movie** from the register. In the fresh form enter a distinctive title such as `Group 16 recording — take 1`, with vote average **8.125**. Leave optional date and budget blank. Submit on camera. Keep the returned record’s ID, shown in small type under its title, for the rest of the take. Each new rehearsal or take uses a fresh form and its own identifiable record.
- [ ] Queue verified stills offline, check that the TMDB ID, counts and revision numbers are legible in the recorded frame, and hide unrelated tabs and notifications. Set up full-name captions for the five speakers. Time one complete read-through at normal speed, including switches and final hold.

## Recording clock

Each row is an action inside its slide’s existing time allowance. Outside these windows the audience sees the slide or evidence still. Use the fallback column if a result cannot be shown by the end of its window.

| Clock | Seconds | Operator action | Expected evidence and meaning | Fallback |
| --- | ---: | --- | --- | --- |
| **3:19–3:30** | 11 | Tab A. Enter `Inception` and press **Search**. | A literal-prefix MySQL query opens [the result list](http://127.0.0.1:5000/movies?q=Inception). | Use the captured search result. |
| **3:30–3:43** | 13 | Point to the **15 Jul 2010** row and TMDB **27205**. Leave A open. | One eligible match in the filtered snapshot. The ID disambiguates the film. The later slide annotation identifies the title index used in the saved EXPLAIN. | Keep the saved row and plan excerpt visible. |
| **4:11–4:22** | 11 | Tab B. Show **Action**, **2019**, **2020** and click **Run analysis** once. The button reads **Running…** until the page loads. | The end year is exclusive. The SQL aggregation starts on submission. | Switch to the saved Action result if the request fails or is still waiting at the cue. |
| **4:22–4:38** | 16 | Point to 2019 in the chart, select **View the figures ↓**, then point to **42** in the **Detailed figures** table. | The count covers Action films with at least 1,000 votes; rating averages use known ratings within that population. Company, financial, country and language reports can be named over the slide. | If only the chart fails, use the table under **Detailed figures**. |
| **5:02–5:12** | 10 | Tab A. Click the title for **27205**. | The search opens the [MongoDB profile](http://127.0.0.1:5000/movies/27205) using the same TMDB ID. Clicking the result preserves its return context. | Pair the saved result with the verified profile capture. |
| **5:12–5:27** | 15 | Point to the rating **8.4 / 10** and hover it to show the stored **8.364**. Point to the three genre chips, then scroll to **Production**. | The document embeds the genre, company, country and language groups. Inception has three, three, two and four entries respectively. | Show the real profile and a cropped document excerpt. |
| **7:07–7:19** | 12 | Tab C. Submit **Create movie**. Note the new ID under the title and the steps **Saved in MySQL → Projected to MongoDB → Acknowledged**. | On successful sync all three steps read **Done**, the badge reads **Synchronised** and the MongoDB panel reads **Verified profile revision 1.** The form targets the isolated demo stores. | Show the recorded revision-1 values if the write cannot be confirmed. Check the reserved ID after the take. |
| **7:19–7:37** | 18 | On that ID’s detail page select **Edit movie**, change vote average to **0**, select **Save changes**. | The same ID reaches revision **2**: the MongoDB panel reads **Verified profile revision 2.** Zero is a known rating. The form carries the expected revision. | Show the verified revision-2 detail capture. |
| **7:37–7:54** | 17 | On the same detail page select **Delete movie**, tick **I confirm deletion of this movie.**, then submit **Delete movie**. Hold on **Deleted movie**, then open **← Demo movie list** and point to its row. | The register row shows **Revision 3** and **Acknowledged: 3**, so revision **3** is acknowledged. The active row is removed, and SQL state and the Mongo tombstone retain the retired ID. | Use the verified deletion capture. Record any outstanding cleanup for this take. |

**Clock check:** search 24 s + analytics 27 s + profile 25 s + CRUD 47 s = **123 s**. Slide 9 also includes 16 s for the commit diagram and 11 s for recovery and handoff. Closing time is **9:15**. Use the saved ranking evidence on slide 8 for comparison. A live ranking detour or a second report would displace the profile and recovery explanations.

## Captures and diagrams to queue

| Asset | What must be readable | Use |
| --- | --- | --- |
| Actual homepage and Inception search | MovieDB identity, one eligible match, date and TMDB 27205 | Opening, search fallback |
| Architecture and relational ERD | Imported stores, separate demo stores, movie key and genre junction | Adapt Figures 1 and 2 from the [report](final_report_draft.md). |
| Action report | Selected genre, 2019/2020 boundaries, chart and exact table row | Analytics fallback. A capture of Financial Analytics cannot substantiate the Action figure. |
| Inception profile, genre pairs and plan excerpt | Movie ID, rating and association labels; saved `idx_movie_title` plan for search | Open the profile or use the verified profile still. Pair it with the [read-only evidence](stage4e1_readonly_evidence.json) for slide annotations. |
| Demo revision evidence and sequence diagram | Synchronisation steps, **Verified profile revision** in the MongoDB panel, the register’s **Revision** and **Acknowledged** values, rating change and deletion state | Draw **SQL commit → Mongo apply/verify → SQL acknowledge**. Place “retry same ID and revision” between projection and acknowledgement. Use the [live CRUD evidence](stage4e2_final_verification.md) for all three values. |

The Stage 4E-2 local QA directory recorded in `%TEMP%\moviedb-stage4e2-current.txt` contained `live-inception-1440.png`, `live-demo-revision2-1440.png` and `live-tombstone-320.png` at planning time. The last image is a narrow mobile capture; crop or recapture the relevant detail at desktop size for video. Capture the search and Action results during rehearsal if usable stills are missing. For revision 1, use a rehearsal capture or a labelled evidence table from Stage 4E-2. Copy selected captures to the team’s recording folder before relying on them. These stills predate the catalogue policy and interface redesign (posters, profile hero, rating meter, synchronisation steps), so recapture each fallback from the current interface during rehearsal; an old still would not match the live screens.

## If a service or recording step fails

**Discovery or analytics.** If MySQL is unavailable, use the search and Action stills. If MongoDB is unavailable but MySQL succeeds, show the real SQL result, then the saved profile for the same ID. Say “This is the profile captured in the verified run.” Keep service recovery outside the recorded explanation.

**CRUD.** If editing is disabled, use the revision sequence from the verified run. If the commit response is uncertain, inspect the same ID before another submission. If the SQL revision is ahead of its acknowledgement, explain the pending state and switch to the verified still at the cue. After the take, restore access and use **Retry synchronisation** on that same record. For a stale form, reopen the latest revision. [Demo recovery guidance](user_manual.md#6-create-edit-synchronise-and-delete-a-demo-movie)

**Cleanup and timing.** After every take with a live write, reopen its ID. If it remains active, delete only that take’s temporary movie through the confirmation form. Check the acknowledged deletion revision and leave the tombstone in place. For a slow rehearsal, substitute the verified CRUD sequence within slide 9 and retain the independent-commit explanation. The final sign-off is a timed five-person take under ten minutes with every speaker identified.
