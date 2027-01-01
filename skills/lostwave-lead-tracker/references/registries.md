# Music Registries & Outreach Playbook

## 1. Registry Query Patterns

Always test both the **chorus hook** and **3–5 non-hook lyric title variants** (e.g., opening lines, proper nouns, distinctive metaphors) across registries:

| Registry / Archive | Best For | Query Tips |
| :--- | :--- | :--- |
| **US Copyright Office Public Catalog** (`cocatalog.loc.gov`) | Unpublished 1978+ demo cassettes (`PAu` = Performing Arts Unpublished; `SRu` = Sound Recording Unpublished) | Search `Title` with exact hook + alternate titles; filter by year range (`1978–1995`) and registration type `PAu` / `SRu`. Many demo tapes never pressed to vinyl exist *only* here. |
| **ASCAP / BMI / SOCAN / SESAC Repertory** | Registered songs, co-writers, and small publishing entities | Query by alternate titles; when a promising writer appears, inspect their full catalog + publisher city to see if era/region fit. |
| **Discogs & 45cat** | Self-released 7" singles, private-press LPs, indie compilation cassettes | Filter by `Year`, `Country`, `Style` (*Folk Rock*, *New Wave*, *Indie Pop*), and search tracklists (`track:"..."`) rather than release titles only. Throttle and cache Discogs API requests to respect Discogs rate limits. |
| **WorldRadioHistory** (`worldradiohistory.com`) | 1970s–1990s college radio, trade playlists (*CMJ*, *Gavin*, *R&R*, *Cash Box*) | Combine `site:worldradiohistory.com` with distinctive artist, label, or song-title fragments and decade/year bounds. |
| **Internet Archive & Regional Newspaper Archives** | College newspapers, local arts weeklies, community radio program guides | Search `"<city>" "<venue or studio>" "<genre/year>"` or exact lyric idioms when an audio clip mentions a local place or person. |

---

## 2. Respectful Outreach Guidelines

1. **Run `check-contact` first.** Never message someone who is already marked `contacted` or `debunked` in `leads.jsonl`.
2. **Keep it under 120 words.** Most former 1980s indie musicians, engineers, and DJs are private citizens with no obligation to respond.
3. **Lead with concrete provenance & link**, not internet-mystery hype.
4. **Offer an easy "no":** One polite follow-up after 2–3 weeks max if no reply; never scrape or message family members.

### Template A — Former Musician / Band Member
> Subject: Quick question about a 1980s demo track ("[Candidate Title]")
>
> Hi [Name],
>
> I'm researching an unidentified [circa-year] [genre/instrument] recording that shares a similar [region/label/studio] history to your work with [Band Name]. A small preservation group is trying to credit the original songwriter properly—nothing commercial.
>
> Could you spare 30 seconds to listen to a short clip ([link]) and let me know if it rings a bell (or if it's definitely not you)? Either way, thank you for your time!
>
> Best,  
> [Your Name]

### Template B — Studio Engineer / College Radio DJ
> Subject: 1980s [Station / Studio] track ID check?
>
> Hi [Name],
>
> Hope you're well. I'm trying to identify an uncredited [circa-year] recording likely recorded or aired around [City/Region] ([link], ~3 min). Given your work at [Studio/Station] in that era, does the vocal style, mix, or lyric motif (*"[short lyric]"*) sound familiar from local demos?
>
> Even a quick "never heard it" helps us narrow the search. Thanks very much!
>
> Best,  
> [Your Name]
