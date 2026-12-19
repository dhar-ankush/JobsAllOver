# JobPilot implementation notes

## Runtime

The Python process owns a loopback socket. The frontend has no external fonts, scripts, analytics or CDN dependencies. A same-origin JSON API handles the dashboard. Python also provides CLI commands for optional Google authorisation and one-off job imports.

| Module | Responsibility |
| --- | --- |
| jobpilot/career.py | Track selection, experience retrieval, local practice and gap analysis |
| jobpilot/career_api.py | Variant exports, approval scope, stories and preparation endpoints |
| jobpilot/research.py | On-demand cited company research and structured AI practice |
| jobpilot/web/career.js | Library, evidence cards, interview view and approval dialogs |
| jobpilot/domain.py | Input validation, job identity, local drafts |
| jobpilot/matching.py | Weighted ranking, language and visa evidence, core and optional skills |
| jobpilot/queue.py | Age filtering, duplicate suppression, packet cache and batch export |
| jobpilot/migrate.py | Read-only backup from an earlier install with no destination overwrite |
| jobpilot/storage.py | SQLite transactions, configuration, activity history and first-run seeding |
| jobpilot/sources.py | Alert and CSV parsing, read-only board fetches, optional read-only Gmail adapter |
| jobpilot/documents.py | Shared résumé and letter blocks, PDF, DOCX and optional OpenAI responses |
| jobpilot/portals.py | Hosted job routes and same-posting URL checks |
| jobpilot/formplan.py | English and German field classification, exact answer matching, document selection and generation |
| jobpilot/review.py | Per-job review session, scan expiry, question import and one-use approval |
| jobpilot/assist.py | Separate Chromium context and a synchronous Playwright worker queue |
| jobpilot/web/review.js | Practice pages, assisted review and manual copy and download panel |
| jobpilot/web/fill.js | Shared practice and real fill logic with no submit action |
| jobpilot/app.py | FastAPI routes, origin and host checks, input limits, consent gates and exports |
| jobpilot/web/app.js | Dashboard, local state, filters, job review and application editor |

## State and ranking

Job data, overrides, notes, stage and the first applied timestamp live in the jobs table. The URL is unique within one workspace. Common LinkedIn job links become a canonical job ID URL. Recognised hosted board links lose query parameters. Other URLs preserve non-tracking query parameters. The same role on two different sites may still appear twice.

Opening the application kit generates a local draft unless a custom letter is present. Saving overrides stores only edited answers. Saved answers and custom letters may become stale after editing the profile. Revisit them. A job marked Applied, Interview or Offer has an applied timestamp. Moving it back to an earlier stage preserves that history and keeps assisted fill disabled to reduce duplicate applications.

## Ranking model

| Evidence | Maximum points |
| --- | ---: |
| Core skill overlap | 30 |
| Stated minimum experience compared to profile | 20 |
| Visa support and mobility | 20 |
| Seniority in the title | 15 |
| Explicit language requirements | 10 |
| Comparable euro pay ceiling | 5 |

Divide earned points by the sum of known weights. A role that matches all 65 measurable points receives 100% on that evidence, not a probability of acceptance. Missing pay, years or language data are shown separately. Core skills come from a dictionary plus the profile. English and German patterns distinguish optional skills in common clauses and sections. Work rights, target country, missing explicit requirements and contradictory statements are gates. A description shorter than 50 characters remains unscored. Explicit sponsorship conflicts and junior roles are excluded and capped at 49%. Other unresolved checks cap the result at 79% and override any lower custom threshold. Language proficiency described without a comparable level can require manual review. This parser can miss unusual wording, industry-specific skills, compound German words and complex conditions.

## Queue and storage

The same canonical URL never creates a second row. Cross-site matches use normalised employer, title and city. Similar descriptions provide additional evidence. Applied records take priority, then closed and explicitly selected roles. Possible repeats are suppressed in automatic preparation without destructive merging. The distinct_jobs table records manual exceptions.

The listings table stores the feed identity, external posting ID, last observation, change flag and consecutive misses. An incomplete scan or an outage skips absence checks. Successful refreshes preserve application history, saved answers and custom letters. A change to an edited record requires another look. A missing listing can return. Manual listings and alerts are never assumed closed from a board scan.

Only verified profiles can produce packets. The packets table stores the current batch of at most ten archives. The content signature covers profile, listing, answers and custom letter. A new run reuses matching archives, replaces outdated ones and prunes discarded ones in one transaction. The download checks eligibility, stage, time and signatures again. Batches and individual files contain personal information. SQLite and downloaded files are unencrypted. The shortlist uses current candidates and may change when an application is marked or the cutoff passes.

## Version 1.3 data and review flow

The release adds three tables automatically on first connection. The stories table stores private practice material. Profile bullets are indexed from the current profile in memory, so a profile edit appears on the next read. The approved_answers table stores normalised questions, the explicit answer, scope, approval timestamp and a profile fingerprint. The preparation table holds the per-job variant override, company source notes, sourced research and generated interview set. Each SQLite workspace is independent. Migration copies a source database in read-only mode and refuses an existing destination.

A new document signature prevents reuse of v1.2 packet files. Profile, story and approved-answer changes invalidate the packet cache. Variant, research and practice changes invalidate the corresponding job. A saved AI interview is bound to the job, profile and variant. A company change hides research for the former employer. User notes and AI interview guides are private artifacts. Eligible attachments are limited to the selected résumé and cover letter in PDF or DOCX.

The five tracks are independent of the eligibility score. Direct title matches are checked in order of AI, streaming, cloud, leadership and backend. Otherwise a term count selects the closest track with a backend fallback. The per-job override supersedes the recommendation. A verified profile supplies all printed employment claims. The target line identifies the desired role. The app does not verify the truth of your career claims.

When a new question matches a current approved answer, an employer-scoped approval wins over a general one. A manual job-specific edit wins over either. Keyword similarity can show a related answer, but never fills it automatically. The profile fingerprint includes all fields, so even changing a phone number will pause approval reuse. Duplicate questions with the same scope update a single record.

## Version 1.4 application review

The review API uses POST under `/api/{mode}/jobs/{id}/review/`. The modes have separate in-memory sessions and locks. The browser tab stores a live session key in session storage. Live session and revision identifiers travel in request bodies. A server restart invalidates outstanding approvals. No new database schema is required. The existing v1.3 document cache format is unchanged.

| Operation | Checks and effect |
| --- | --- |
| `start` | Verify the profile, job and host. For live assistance, check the confirmed destination, application history, duplicate flags and missing listings before opening an isolated Chromium window. |
| `scan` | Invalidate the previous revision. Read metadata from the original top-level tab. Only the demo accepts controls from the client. Recompute suggestions locally and return a five-minute revision. |
| `questions` | Consume the revision and recheck selected, eligible question labels. Append them to the kit in a transaction. Invalidate the cached packet and record a count. No page changes. |
| `fill` | Require confirmation, distinct field indices and matching attachment indices. Consume the revision, recheck profile, job, approval scope and form state, then generate the selected values on the server. |
| `close` | Invalidate the review and stop its browser worker. A closed tab or expired session also ends the review. |

The worker stores a page-side object with references to the captured elements. Its preflight checks the URL, field order, element and form identity, action, metadata and occupied state before receiving the writes. The same checks run again on the page. If a previous change causes a re-render, changed targets are skipped. A partial write is never retried automatically. Pages can send values immediately and might reject any input or file. The worker performs no clicks or submissions. A 30-minute period without a browser command closes the window.

The live activity history records counts for each successful fill attempt. It stores no field contents from the scan. Explicitly imported questions become part of the job. The approval screen shows manual decisions and related answers for comparison. A generated résumé or letter is the only possible attachment. All uploads still require a selection and confirmation. The demo uses a fictional profile and the same capture function in a local form. Only its receipt endpoint simulates a submission.

## Version 1.5 follow-ups

Each SQLite workspace adds a followups table on first connection. The POST import endpoint uses fictional records in Demo and an explicit confirmation for Gmail. Gmail uses a bounded list request followed by metadata requests for From and Subject. The subject classifier and employer matcher run locally. Fingerprints use the source plus the Gmail message ID or the exact validated manual entry. A unique key prevents duplicate imports. Sender and subject are plain text in the local database. Deleting a reminder removes the fingerprint.

The dashboard loads the count of open dated items due today or earlier. The Follow-ups page loads records separately. A suggestion is computed on read and becomes a job link only after saving. Reminder edits and optional stage updates share a single transaction. A revision check prevents overwriting a concurrent change. A separate stage confirmation and expected current status guard tracker changes. Event history contains status and date only. Draft text is generated in the dashboard without a network request.

## Version 1.6 daily workflow

The dashboard and Windows scheduler call the same workflow.run function. A separate SQLite file takes an immediate transaction as a per-workspace process lock. Stages handle failures independently and the dashboard records the most recent 14 runs. The HTML brief is static, the calendar uses only planned tasks and the generated files are replaced individually. A failure can leave an older file in place. Check the latest run and timestamp.

The imports table stores content hashes. A file and its fingerprint commit together. The reminder_log table tracks once-only reminders, including ones a user has since deleted. A stage change retires untouched generated follow-ups when leaving Applied. Manual items and user revisions remain. Review pending replies before acting on a reminder.

The mobility and priority modules extend matching. The insights module compares the selected résumé sections with recognised core and optional skills. The today API reads a consistent snapshot for the shortlist, technical review list, employer comparison and historical outcomes. The workflow has no dependency on a browser or paid model. The optional AI review invokes existing explicit generation actions with a context fingerprint to reject outdated input. The packet signature is bumped for new private interview materials. User edits and application history are retained.

## Trust boundaries

* Jobs and emails are untrusted. Text is escaped in templates. Email HTML is parsed locally. The importer never opens job links, fetches tracking pixels or follows redirects.
* Board requests use fixed API hosts and restricted alphanumeric tokens. A failed board is recorded separately so other sources can complete. The public feeds are import-only. There is no credential for an employer submission API.
* Writes require the local application header. Requests from foreign origins and arbitrary Host headers are rejected. No CORS access is enabled. There is no local user authentication. Access from other processes on the same machine is possible.
* Live assisted fill requires a reviewed profile, explicit approval for a single job and one matching HTTPS job URL. The script checks the destination again in the top-level form. LinkedIn is excluded. The helper may expose data to the selected portal immediately. Attachments require a separate choice. Check each employer's rules before use.
* The demo receipt endpoint exists only in the demo namespace. The real tracker only records user-reported events. Nothing in the scheduler launches a browser, generates AI calls or submits an application.
* Only the employer research request enables the hosted web search tool. The other AI requests have no tools. The model has no direct access to the database, application files or local browser. Drafts are returned as plain text. The caller reviews each answer. In particular, a matching excerpt alone cannot ensure factual accuracy.

## Testing and limitations

The core suite checks import, isolation, deduplication, profile checks, answer persistence, application history, PDF extraction, Word structure, packet content and outbound request boundaries. It supplies simulated responses for networked integrations. The review tests exercise a simulated Playwright worker, current approvals, route changes, expiry, question import and document selection. The Node tests check templates, selection, permission resets and form changes with in-memory DOM objects. The additional Playwright suite requires a Chromium installation. Run those checks on the Windows machine before relying on browser-assisted fill.

This is a personal local application. There is no cloud deployment, automated recruiter communication, automatic detection of employer confirmations, or unattended submission. It does not solve CAPTCHAs, fetch arbitrary listing URLs, guarantee that a posting is still open or interpret every employer requirement. Form layouts can change. New adapters should use explicit origin and path checks, a representative local fixture, tests for missing and prefilled fields, and a manual fallback.

## Integration references

* [Greenhouse Job Board API](https://developers.greenhouse.io/job-board.html)
* [Ashby public postings](https://developers.ashbyhq.com/docs/public-job-posting-api)
* [SmartRecruiters public postings](https://developers.smartrecruiters.com/reference/v1listpostings)
* [Lever Postings API](https://github.com/lever/postings-api)
* [Gmail message retrieval](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/get)
* [OpenAI web search](https://developers.openai.com/api/docs/guides/tools-web-search)
* [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
* [LinkedIn guidance on automated activity](https://www.linkedin.com/help/linkedin/answer/a1341387/)
