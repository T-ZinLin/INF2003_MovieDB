# MovieDB | Five-person speaking script

**Planned running time 9:15.** The spoken text is about 1,068 words. At 130 words per minute it takes about 8:13, leaving 1:02 for pauses, clicks and handoffs. Some clicks happen during narration. Only the paragraphs below the italic cues are spoken. Show the named speaker on screen throughout each segment, including when the browser fills the frame. Use a single shared screen recording so the audience sees the same search before and after the dashboard.

> Current presentation scope: 1,000+ votes and release date through 24 November 2026; Top Rated uses 10,000+. Earlier Stage 4E timings and database comparisons are historical evidence, not benchmarks of the filtered queries. Use the current [policy evidence](catalogue_policy.md) and retake UI stills.

## 1 · MovieDB | Lim Xin Chian | 0:00–0:38

*Open on the homepage and its dataset snapshot (1,499,494 movies), then reveal the eligible Inception result. Pause for the audience to read the IDs.*

Our source snapshot contains several titles beginning with Inception. Our filtered catalogue shows the widely rated 2010 film. How do we connect it to its full profile? And if you want to know how many Action films came out in a particular year, how do you count each film once?

We’re Group 16. We built MovieDB to answer both questions from a single snapshot of about one and a half million movies. Before either question had a reliable answer, we had to decide what counted as one movie.

## 2 · Preparing the movie catalogue | Lim Xin Chian | 0:38–1:42

*Follow the reconciliation from left to right. Pause on the final count, then reveal the company example.*

Our TMDB file from Kaggle had just over one and a half million rows and 24 columns. Some movie IDs occurred several times, sometimes with conflicting values. For each repeated ID, we scored the usable fields and kept one whole record. Vote count, popularity and finally source order broke ties. That gave us a decision we could reproduce.

We removed 1,364 extra occurrences and rejected 25 selected records with no usable title. That left 1,499,494 movies. A zero budget became unknown, while a genuine zero rating stayed zero. We also kept the source text for 596 ambiguous company rows. A comma inside a company name can look exactly like a separator.

Jun Yang, where does a cleaned movie ID go when someone uses the site?

## 3 · Where a request goes | Ng Jun Yang | 1:42–2:18

*Trace the two catalogue arrows. Point once to the separate demo stores.*

Flask sends a title search to MySQL. Each result links to a TMDB ID. When you click it, Flask uses that ID to fetch the movie’s profile from MongoDB. The five research dashboards also read MySQL.

Editing has its own workspace. On the same MySQL server we use a separate demo schema, and its MongoDB documents live on a separate authenticated process. Justin, how do the catalogue tables represent a film with several genres?

## 4 · Modelling a film with several genres | Justin Tan | 2:18–3:12

*Highlight the three boxes for the genre relationship in the ERD.*

Take Inception. We store the film once. A genre has its own row, and a junction table links the two IDs. Its composite primary key prevents a second copy of the same movie–genre pair. Foreign keys ensure that both the movie and the genre exist.

We use the same pattern for companies, countries and languages. That gives us nine tables. Keeping the relationships separate matters for analytics. Inception has three genres and three companies. Joining both sets on the movie ID would produce nine combinations. For a genre count, we follow only the genre links. Now let’s find that film through the application.

## 5 · Finding the 2010 Inception | Justin Tan | 3:12–4:05

*At 3:19 open tab A, type Inception and select **Search** (it briefly reads **Running…**). Hold on the 15 Jul 2010 row, then show the saved plan excerpt. Keep tab A open.*

I’ll search for Inception. The application treats what I type as a literal title prefix and returns up to twenty results. The 1,000-vote catalogue filter leaves this result. The release date and the TMDB ID distinguish the 2010 film. Its ID is 27205.

The saved MySQL query plan shows the title index serving this prefix search. Results are ordered by title and then by ID, so films with the same title have a stable order. The Top Rated list answers a different question and requires at least ten thousand votes. I’ll leave our film here while Thaw shows what we can learn across films.

## 6 · How many Action films came out in 2019? | Thaw Zin Lin | 4:05–4:57

*At 4:11 use tab B. Show Action, 2019 in **From year (included)** and 2020 in **Before year (excluded)**, then select **Run analysis**. Let the bars grow in, select **View the figures ↓** and hold on the 2019 row under **Detailed figures**.*

For this report I’ve chosen Action. The start year is included and the end year is excluded, so these controls select just 2019. I’ll run it once. The chart and its table show 42 eligible releases.

Each accepted movie–genre link contributes once to that genre’s count. For the average rating, we use films with a known rating and at least ten thousand votes. The table shows how many qualify. The other four reports cover production companies, finances, countries and spoken languages. Chun, let’s go back to the 2010 film and see what a single document contains.

## 7 · Inside Inception’s MongoDB profile | Chun Jin Xiang | 4:57–5:55

*At 5:02 return to tab A. Click the title on row 27205. Hold on the profile header: poster, rating meter and genre chips. Hover the rating to show the stored 8.364, then scroll to **Production** for the companies, countries and languages.*

I’m opening the same row Justin found. The profile route uses the ID as the MongoDB document key. This one lookup gives us the synopsis, ratings, financial fields and four groups of relationships. You can see the rating, 8.4 out of 10, stored as 8.364, and the genres Action, Adventure and Science Fiction. The same document carries three companies, two production countries and four spoken languages.

The collection validator checks the document structure and field types. During loading we also checked that the association IDs resolved and that an ID appeared only once within its group. That gives us a way to check the profile against SQL.

## 8 · Checking two representations of one film | Chun Jin Xiang | 5:55–6:51

*Align the SQL rows with the three embedded genre entries. Reveal the top-20 comparison.*

Here are Inception’s genres side by side. In SQL we follow the junction to the genre names. In MongoDB the names and IDs sit together inside the film. All four relationship groups agreed. Embedding makes a profile convenient to read, but correcting a shared label would mean finding every document that contains it.

We also implemented standalone MongoDB pipelines. The genre pipeline filters the movies, expands their genre arrays, then filters again so an Action film’s other genres don’t enter the Action total. For the equivalent top-rated queries, both databases returned the same twenty films, values and order. Jun Yang, what happens when someone changes a demo movie?

## 9 · What survives a demo edit? | Ng Jun Yang | 6:51–8:05

*Show the three-step diagram. At 7:07 submit the prepared new form. At 7:19 edit its rating. At 7:37 confirm deletion. After each operation point to the on-page steps **Saved in MySQL → Projected to MongoDB → Acknowledged** and to the revision in the MongoDB panel; after deletion open **← Demo movie list** to show revision 3 acknowledged.*

MySQL owns the edit. A restricted procedure commits the movie and its revision together. The application then projects that revision into MongoDB and records a separate acknowledgement in SQL.

I’ll create our temporary movie. All three steps are done, and the MongoDB panel shows revision one. I’ll change the rating and save. Now it shows revision two. An older edit form would be rejected because it carries the previous revision. The write forms also check a CSRF token.

I’ll confirm deletion. The active movie is gone, and the deletion marker retains revision three. Each database commits independently. If the MongoDB write succeeds and the acknowledgement is interrupted, retry can verify the saved revision and finish the acknowledgement. Thaw, how did we test that recovery path?

## 10 · What the verification established | Thaw Zin Lin | 8:05–9:15

*Point separately to the live and disposable evidence. Leave the final frame visible through 9:15.*

We checked ordinary use on the populated deployment and injected failures on disposable services. In the live run, all five dashboards matched their saved tables and chart data. We followed discovery results into real profiles and back. Our temporary edit ended with an acknowledged deletion. Before and after the write sequence, the exact SQL movie count and MongoDB’s collection metadata count both read 1,499,494.

In isolation we could interrupt MongoDB, race acknowledgements and discard a SQL commit reply. Those tests checked whether recovery preserved the intended revision. The current Python suite has 166 passes and one opt-in live test skipped. We also checked the expected indexes. The timing runs used different conditions, so they don’t establish a speed ranking between engines.

That brings us back to Inception. SQL found the eligible film. A shared ID opened the right film in MongoDB. And a separate, recoverable write path let us edit a demo movie while preserving that catalogue. Thank you.

## Rehearsal notes

Keep the slides moving on the published clock. If a result is slow, the screen operator substitutes the corresponding capture and the speaker says “In the verified run…” before describing it. Use past tense for each pictured revision. If time is tight, drop the Top Rated aside on slide 5 or use the three verified revision states on slide 9. Retain all five speakers, the profile lookup and the explanation of independent commits. [Detailed cues and fallback actions](presentation_demo_plan.md)
