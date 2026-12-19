# JobPilot AI 1.6

A single-user desktop workflow for job applications. It runs a FastAPI server on this computer and opens a local dashboard in your browser. Start with sample roles, then switch to your private workspace. The main workflow works without Gmail, an OpenAI key, a LinkedIn login or an external database.

**Keep the downloaded archive private.** The personalised edition includes an editable résumé seed in **private/profile.json**. Its professional history is separate from the demo and ignored by Git. The project source can be shared by following the instructions under *Data and backups*.

## Quick start for v1.6 on Windows

1. Install Python 3.11 or newer, preferably 3.12. Extract the entire ZIP into a fresh writable folder. Close your previous server and pause its local daily task if you have one. Back up the old private folder.
2. Double-click **First-Run.cmd**. It installs the project dependencies. If you saved jobs in an older version, choose **Y** on the migration question and supply the old project folder. Choose **N** for a fresh database. Do this before starting the dashboard for the first time.
3. The second prompt offers a local daily run at **09:00**. It will use the saved personal settings, even if the dashboard is closed or set to Demo. It will leave any existing Windows task untouched. To move an old task, see the upgrade section. Choosing **N** lets you try the workflow manually.
4. On **Today**, choose **Run demo workflow** to import three sample replies, analyse fictional roles and prepare a practice batch. The demo never opens a real job, mailbox or AI service. **Employers** compares listings. **Results** shows conversions and recent runs.
5. Switch to **My workspace**. Check your profile and confirm it before exporting any application documents. Verify contact details, work history, language levels, technical experience, relocation and sponsorship. You can leave unknown details blank. Open **Sources**, check the enabled boards, filters and workflow settings, and save. Under **Today** choose **Run full workflow**. Use **Start-JobPilot.cmd** on subsequent launches.

### What runs automatically

| Step | Action |
| --- | --- |
| Local intake | Reads .csv and .eml files saved in **private/inbox**. Each file is limited to 3 MB. File contents are fingerprinted so unchanged copies are skipped. Source files remain in place. |
| Discovery | Syncs configured public employer feeds and optionally LinkedIn alert emails. Only a live run reads network sources. An error on one source leaves the rest of the workflow available. |
| Triage | Checks location, sponsorship, experience, skills, age, duplicates and current stage. Priorities apply inside each decision group. Unresolved requirements stay in Review. |
| Preparation | Reads available public screening questions on configured Greenhouse roles. Picks a résumé, orders work examples, drafts a cover letter, matches approved answers and prepares a private interview guide. The batch has up to ten eligible jobs. |
| Tracking | Offers optional Gmail reply checks and plans one local reminder per application. A recorded Applied stage starts the default seven-day timer. Existing applications also get checked at the next run. |
| Delivery | Updates **private/daily/JobPilot-Today.html**, **JobPilot-Reminders.ics** and **JobPilot-Packets.zip**. Demo uses **private/practice**. An empty shortlist removes the previous generated packet ZIP on the next successful export. Check the run time before using files. |

Save a downloaded JobPilot report CSV under **private/inbox** to import it at the next run. A separate, initially disabled setting reads **JobPilot*.csv** in the user home Downloads folder. Enable it only if you trust files matching that name. The app never reads your ChatGPT account or fetches CSVs from a chat on its own. A matching CSV can complete an untouched LinkedIn email placeholder with the same job ID. Edits and tracked roles stay intact. An existing title keyword filter survives migration. Add AI-related terms such as agentic, ai engineer, llm, genai and confluent if needed.

**The generated files are private snapshots.** Do not edit the generated files in place. Move any copies you want to retain. The ZIP contains private practice notes and answers. Upload only individual requested employer documents. The ICS export contains planned dates with employer and role, without mail subjects. Import it manually if desired. Re-import behaviour depends on your calendar. There is no calendar synchronisation or automatic invitation. Changes are immediately available through the dashboard. Run the workflow again to refresh disk snapshots.

### Reading the plan

* **Match** measures job fit under your existing profile rules. Within each group, an optional bonus favours enterprise AI (+12), streaming (+6), financial services (+6), Java or Spring (+5), explicit relocation (+5) and English indicators (+2). Bonuses do not change the displayed fit or minimum score. A specialist AI requirement prompts a separate experience check.
* **Visa evidence** scores the strength of affirmative wording. 3 means explicit in the saved listing, 2 conditional, 1 company-level only and 0 no usable offer, restrictions or a conflict. Relocation is assessed separately. If sponsorship is required, only an explicit positive statement can qualify a role for automatic preparation. Read the quoted source and confirm with the employer. This is a keyword-based triage tool and cannot establish eligibility or predict approval.
* **Résumé evidence** compares recognised core terms against the selected summary, skills and employment bullets. The checklist distinguishes a mention from a project example. Optional terms are separate. Inspect the evidence before making any change. A missing term does not prove a missing skill.
* **Employers** groups saved openings by normalised employer name and shows locations, common skills, hiring process excerpts and the source role. Support on one listing is never assigned to another listing.
* **Results** counts applications by first recorded application date and historical transitions to interview or offer. Choose all time, 30 or 90 calendar days. A later closure retains earlier achievements. An application is counted once per recorded job. An offer without a logged interview does not add an interview. Small samples are descriptive. The last 14 workflow summaries stay local.
* The optional **Review AI requests** dialog combines employer research and interview preparation for up to three shortlisted roles. Select the requests individually, check the input previews and confirm. Existing results are skipped. The daily task never uses a paid AI service. Local exercises and document creation work without a key.

## Upgrading from v1.0, v1.2, v1.3, v1.4 or v1.5

If you have saved jobs, stop the old server and pause its scheduled task. Back up your old private folder. Extract v1.6 to a different folder. Install Python 3.11 or newer and run **Upgrade-JobPilot.cmd before the first launch**. Enter the full path of the old project folder. The script makes a SQLite backup of private/live.sqlite3 and checks it. It refuses to overwrite a destination database. Your existing saved profile, history, stages, notes, settings and edits take priority over the bundled profile. The old project remains intact. Open the new version, check Profile and run Prepare saved jobs to refresh any outdated packets.

Google OAuth files and the virtual environment stay in the old folder. Repeat Gmail setup if needed. Check the saved sources before scheduling. With an upgraded database, add the new boards manually in Sources as needed. If an old JobPilot task already exists, remove it with Schedule-Daily.ps1 -Remove before enabling the new one. The name is shared to prevent accidental duplicate scheduling.

## Start on Windows

1. **Extract all** into a local writable folder such as Documents\JobPilot-AI-1.6. Running directly from the ZIP will fail.
2. Install [Python for Windows](https://www.python.org/downloads/windows/). Python 3.12 is recommended. Include the Python launcher or add Python to PATH.
3. Double-click **Start-JobPilot.cmd**. The first launch creates .venv and downloads the Python packages. Later launches reuse this environment. Keep the console open.
4. Open [the local dashboard](http://127.0.0.1:8765/) if it did not open automatically. Press Ctrl+C in the console when finished.

If the default port is busy, open PowerShell in the project folder after setup and run

    .\.venv\Scripts\python.exe -m jobpilot --port 8790

## Follow-ups

Try **Demo → Follow-ups → Load sample emails**. This creates three fictional messages locally. Check the suggested role and date on the Blue Peak interview. Choose **Review item**, set the reminder to **Planned** and choose **Save next step**. Leave the application stage unchanged. Open **Due now** to see it. **Mark done** moves the reminder to **Archive**.

* **Activity → Plan follow-up** starts a reminder for the selected role with an editable date seven calendar days from today. **Follow-ups → Add reminder** also accepts a task or email subject. New items start in Review. Verify the role and date before choosing Planned.
* The sidebar counts open items dated today or earlier when the dashboard loads. Dates use the local computer calendar. Refresh after midnight. There are no push notifications or calendar writes. Reschedule by editing the action date. For a separate action, create another reminder.
* **Draft follow-up** offers an editable, general status enquiry for a linked job. Adapt it to the actual message. **Copy draft** uses the clipboard. Nothing is sent. Edits to the draft are temporary.
* **Review item → Optional application stage** can change the tracker after explicit confirmation. Importing, linking, dismissing or completing a reminder alone leaves the stage unchanged. Review dates and verify the sender in your email client. A subject is never proof of an interview, decision or offer.
* **Archive** holds dismissed and completed items. Reopen one with Edit. Delete removes the local item and its duplicate check. A later import can bring the email back. Linked job history stays in place.

### Optional application email check

In your personal workspace, set up the read-only Gmail connection below. Choose **Follow-ups → Check Gmail** and confirm each check. The alert-sync checkbox controls the separate job discovery process. To run checks automatically after Gmail setup, enable the separate application email setting in **Sources → Workflow settings** and save.

The check searches the inbox for selected English and German application-related subject terms over the past 10 days, including read and unread mail. It takes one page of up to 40 matches. Only message IDs, sender and subject headers are requested. The local database stores the sender, subject, hashed message ID, classification and reminder details. The read-only OAuth permission itself covers the mailbox. No email body, attachment or link is opened. Application email headers are not sent to AI. Scheduled email checks require the separate opt-in.

Matches are suggestions. Employer names must match whole words. If multiple jobs match the same employer, a unique title can resolve the suggestion. A single ISO date (YYYY-MM-DD) or German date (DD.MM.YYYY) in the subject can supply a proposed action date. Missing, invalid and multiple dates need your review. Relative deadlines, time zones and times of day require manual checking. Mail with unrelated subject lines can be missed. Use **Add reminder** for those items. Keep access codes and private interview links out of manually entered subjects.

## Application review

Open **Application kit** on a role that you have yet to apply for. Save any edits first.

| Button | When to use it | What happens |
| --- | --- | --- |
| Try practice form | Demo workspace | Rehearse three pages with fictional data. Works without Playwright or accounts. |
| Review application | Recognised employer form | Review the destination and each suggested field before filling. Requires your verified profile, permission and the optional browser setup. |
| Manual application review | LinkedIn Easy Apply or a custom employer website | Keep the job, copyable answers and individual résumé and letter downloads together while you apply yourself. |

**Nothing is selected by default.** A page may transmit text or upload a document as soon as it is filled. Check each document and the employer before giving approval. You control navigation, declarations, submission and the application tracker. The daily task cannot interact with employer forms.

## Career library and application kit

| Where to go | What you can do |
| --- | --- |
| Career library → Experience | Search profile examples by employer, skill or keyword. Save private practice stories with tags. |
| Career library → Résumés | Compare five role profiles and export all five in editable Word and PDF formats. |
| Application kit → Change | Override the selected résumé for one role, or go back to automatic selection. |
| Application kit → Approve for reuse | Approve a general experience answer for an employer or for broader use. |
| Career library → Answers | Recheck saved answers, update them or revoke approval. |
| Career library → Skill gaps | See recurring core skills absent from your profile and open the relevant roles. |
| Interview | Read the company context, add source notes, practise questions and download a private guide. |

### First five minutes

1. Launch the app in Demo and select **Career library → Experience**. Search for Kafka. The demo uses a fictional profile.
2. Select **Résumés → All five · PDF & Word**. You get ten files. The five targets cover Java backend development, technical leadership, Kafka and event-driven systems, cloud architecture and AI-enabled enterprise engineering.
3. Select **Opportunities → Senior Backend Engineer → Application kit**. Change the résumé focus, inspect the highlighted experience and try **Approve for reuse** on a general experience question.
4. Open **Interview**. Add a source note and try a question aloud before expanding its guide. **Private guide** downloads a PDF for you. Never upload this file to an employer.
5. Switch to **My workspace** and check **Profile** before generating your own documents. Contact details, salary, notice period, years and work authorisation should come from you. Check each custom summary. The sample and personal workspaces are separate.

### How tailoring works

Title keywords take priority over description terms. The chosen variant sets the target role and summary, emphasises selected skills and reorders bullets within each employer. Actual positions and dates retain their original order. The cover letter uses matching examples. Choosing a different focus leaves a saved custom letter intact. **Rebuild locally** replaces a saved letter after confirmation.

Edit **Profile → Custom summaries for the five résumé variants** to control the introduction. A blank field uses the main profile summary. When upgrading, the personal edition can offer **Fill empty summaries from this release** if your saved profile has the same name as the included profile and no existing tailored summaries. This only populates empty form fields. Review and save explicitly. The source edition starts with a blank personal profile and still supports all five variants.

### Reuse and privacy

* Approve only accurate, general answers to employer questions you have reviewed. Approval defaults to the current employer. Use cross-employer approval only for company-independent answers. Common questions about pay, sponsorship, legal declarations, identity and other sensitive topics are excluded by keyword rules. The rules cannot identify every sensitive question.
* An exact match ignores case, spacing and trailing periods or question marks. An individually saved response takes precedence. Similar questions show **Compare saved** and require a deliberate selection. All reused responses remain drafts.
* A profile change pauses reuse until you review the answer under **Career library → Answers**. Revocation stops future reuse. Earlier individually saved answers and downloaded files remain. Creating or changing an approval or private story clears prepared packet caches. Run preparation again.
* Experience search covers the current summary, employment bullets and personal stories. A story can appear in private interview notes when its text or tags match skills from the listing. Stories do not become résumé claims, external form fields or automatic model inputs. Keep confidential identifiers out of free text.
* A skill gap means a listing mentions a term absent from your profile. It does not prove that you lack that skill. An entry marked **Needs an example** appears in your skill list with no supporting mention in the main summary or work bullets. Review the original job before deciding how to address it.

### Company research and interview practice

The local guide combines extracts from the saved listing, source notes, skill drills, profile examples, a design question and follow-ups. **Add source notes** stores your text and an optional public HTTPS link. The server does not fetch that link.

The following buttons appear in the personal workspace after configuring the optional OpenAI API integration described below. Each action requires your confirmation. Neither runs in the daily task.

| Action | What leaves your computer | Result |
| --- | --- | --- |
| Research company | The saved employer name, sent to OpenAI with a public web search request | A dated overview with clickable citations. Check identity and verify claims against the sources. |
| Generate 4 AI questions | Employer, role, listing text, role focus, skill gap terms and the displayed examples from your profile | Four practice questions with answer guidance, follow-ups and links to the selected evidence when applicable. |

Use a model enabled for Responses API web search and structured outputs, or use only the supported feature. These actions may incur API charges. Dedicated contact, salary and private story fields are excluded. Check free text for sensitive content. The AI guide is practice material. It cannot predict interview questions or confirm employer policy. New research replaces the old result only after basic citation checks pass. A change to the job, focus or profile hides outdated AI practice. Clear saved results from **Interview** at any time.


### Try an application without sending anything

In Demo, select **Daily queue → Prepare saved jobs → Download batch**. A fresh demo prepares two fictional roles. No public boards, accounts or AI calls are involved. The batch contains a private index and one folder per job. After 48 hours the sample listings age out of the default shortlist. You can still open an individual kit.

Open **Application kit** on a sample role. Select **Download all** to get résumé and letter PDFs, editable Word versions and a private answer sheet and a private PDF interview guide. Select **Try practice form** to rehearse the full process.

1. Choose **Select contact details**, review the values, check the approval box and select **Fill selected fields**. The prefilled location should remain unchanged. Select **Next practice page**.
2. Check **Attach Resume.pdf**. The optional cover letter uses Word on this sample page. Approve and fill, then verify the file names. Use **Next practice page**.
3. Inspect the screening questions. Salary, visa and agreement fields are yours to complete. Try **Save this question in the local kit** on the delivery challenge and **Save questions to kit**. Write a fictional answer and choose **Approve for reuse**. Reopen the practice form and repeat the first two pages to see the approved suggestion.
4. Choose **Record practice application** to add a local receipt under **Activity**. This marks the demo role as applied. It never contacts an employer. You can use another sample role for more practice.

### Use your own profile

1. Choose **Use my profile** or **My workspace**, then **Review profile**. Check employer names, dates, technical claims, certifications and relocation preferences. Enter contact information. Verify your own years of experience, work authorisation, notice period and salary. Unconfirmed fields may stay blank. Confirm the checkbox and save to enable downloads.
2. Choose **Add job**. Paste the original job URL, employer, title, location and full job description. Include screening questions on separate lines. A duplicate URL opens the existing record. Use **Edit job** to complete a partial record. A URL is the job identity and cannot be changed in place.
3. Review matched skills and visa evidence on **Overview**. A role can fit technically while requiring local work rights. Ask the recruiter when in doubt. The score combines evidence from up to six factors. Check the reasons and hard requirements even when the score is high.
4. In **Application kit**, review the cover letter, edit the answers, save changes, and download. The résumé puts relevant skills and work bullets first within each role. It preserves job order. The local cover letter uses your summary and selected achievements. Review all drafts before use.
5. For LinkedIn, select **Open LinkedIn**, click Easy Apply yourself, upload only the requested documents and use the copy buttons beside the appropriate answers. JobPilot never logs into LinkedIn, scrapes job pages, operates Easy Apply or automatically clicks Submit.
6. For supported external portals see *Assisted fill*. Other portals open as regular links. You decide when and where to submit.
7. Once you have submitted, choose **Mark applied**, then keep interview updates and notes in **Applications**. Recording a stage never contacts the employer. **Export CSV** contains all saved listings and notes. The full application ZIP includes your private screening answers and interview notes. Never upload the ZIP to an employer.

## Daily routine

1. In **Profile**, confirm your details. Set English and German CEFR levels if known. The optional minimum gross annual pay in euros is only a filter. The salary expectation used in your answers is a separate field.
2. In **Sources**, choose employers, location and title keywords, age limit, minimum score and maximum packets. Save changes. Try the defaults of 48 hours, 80% and 10 roles, then tune them. A short queue is preferable to filling it with uncertain listings.
3. Select **Daily queue → Sync & prepare**. This reads enabled sources, checks for duplicate listings, fetches public screening questions for selected Greenhouse roles when enabled, and builds packets in SQLite. **Prepare saved jobs** skips network activity. You can use **Run-Daily.cmd** and **Prepare-Offline.cmd** from Windows for the same actions after setup.
4. **Download batch** returns current drafts. Each role gets a résumé and cover letter in Word and PDF plus a private answer sheet and a private PDF interview guide. Only attach the individual employer-requested files. If you edit a letter or profile, save and prepare again. The batch omits outdated, already applied, closed and unmatched entries. Shortlisting and preparing never mark a job as submitted.
5. Open **To review** for listings that need details, unclear sponsorship, language checks, location or other requirements. **Possible repeats** preserves both original links. Use **Open #** to compare the other entry and **Separate opening** for a false positive. **Opportunities** includes older jobs, exclusions and filters for every decision.

**Freshness.** Published uses an employer-supplied timestamp when available. An undated role is labelled First seen. Turn off the fallback to require a real publication date in a dated window. Unknown dates, first imports and reposts can include older roles. Publication fields accept ISO 8601, such as 2026-12-17T09:00:00+01:00. A date entered without a timezone uses UTC. The limit applies to the current shortlist. Previously prepared eligible jobs can carry over.

**When the queue is empty.** Review all decisions under Opportunities. Verify your email and profile to enable downloads. Use a wider time window or add more employer boards. An explicit visa offer is needed for automatic preparation when sponsorship is required. Relocation assistance alone remains a review item. You can prepare an individual application manually after checking the facts.

## Finding jobs

| Source | Setup | Behaviour |
| --- | --- | --- |
| Individual listings | **Add job** | Paste a public HTTPS link and the listing text. No link is fetched. |
| LinkedIn job alerts | Download a message in .eml format, then **Import** | Extracts direct LinkedIn job IDs and available anchor text. Confirm title, employer and location. Tracking redirects and shortened links are ignored. |
| CSV | **Import** a UTF-8 file with url, title and company. Optional location, description, questions and published | Up to 500 records, 3 MB. Look at examples/jobs.csv. An invalid row rejects the batch. |
| Greenhouse | **Sources** → enter company and board token | The token is the first path segment of the board URL. Parloa and Solaris are editable starting examples and may change. |
| Lever | **Sources** → Lever or Lever EU | Use the first path segment after jobs.lever.co or jobs.eu.lever.co. Only named public boards are queried. |
| Ashby | Use the company slug from jobs.ashbyhq.com | A new installation includes GetYourGuide. Only listed roles are considered. |
| SmartRecruiters | Use the company identifier from jobs.smartrecruiters.com | A new installation includes scalablegmbh. Public pages only. A single run reads up to 30 pages and requests up to 30 matching detail records per company. |
| Gmail | Follow the optional setup below | Up to 50 recent alert messages from jobs-noreply or jobalerts-noreply at linkedin.com within 10 days. No email is sent or marked read. |

Save your source changes before pressing **Sync saved sources**. Title and location use case-insensitive, comma-separated substring filters. A posting needs a match in both groups unless a group is blank. Filters apply to boards only. With default settings, discovery targets software roles in Germany. The first sync can include older open jobs. A clean board refresh can update an untouched listing. The app holds conflicting updates for review when you have edited the record. One missing scan triggers review. Two complete scans missing the same job mark it inactive. A network failure or incomplete response cannot count as a disappearance. No entries are automatically deleted. Check the listing before applying.

## Optional integrations

### Assisted fill

Use this feature only on forms that permit it. Run **Setup-Browser.cmd** once to install Playwright and Chromium. Restart JobPilot and verify the saved profile.

1. In **Application kit**, check the résumé focus, download and inspect any documents you plan to attach, then save edits. Choose **Review application**. Verify the job address and permission before choosing **Open employer window**. Opening the page does not enter personal data.
2. Navigate to the form in the new Chromium window. Stay in the original tab. Return to JobPilot and choose **Scan page**. A local rules engine recognises common English and German contact labels, file inputs, cover letter text and previously approved answers. It reads labels and field metadata. It does not send the page to an AI service.
3. Compare the proposed text with the actual page. Pick individual values or **Select contact details**. Select each file separately. JobPilot suggests the current role’s résumé and cover letter. It prefers PDF when accepted, or DOCX if required. Private preparation files and arbitrary local files are excluded.
4. To keep an unfamiliar eligible question, select **Save this question in the local kit** and **Save questions to kit**. Saving clears the current preview without filling anything. Write and approve an answer in the kit, reopen the review and scan again. Only an exact match with a current approval for this employer or all employers is eligible. Similar answers are for manual comparison.
5. Tick the approval box and choose **Fill selected fields**. Recheck the actual entries and attachments in Chromium. A field count only confirms the local input changed. The employer may still reject an upload. Choose **Next** in Chromium yourself and repeat from **Scan page**. Every preview is single-use and expires after five minutes. Changing selections clears confirmation.
6. Complete any remaining decisions yourself. Verify the final page and submit directly with the employer if you choose. Save the confirmation, then choose **End session & close window**. Return to the tracker and choose **Mark applied** once you have submitted.

**Supported address patterns** include hosted Greenhouse and Lever postings, Ashby application pages, Workable job links and SmartRecruiters postings or direct OneClick publication links. Add Workable links manually. Custom domains, embedded forms, new tabs and redirects to another host or job ID require manual entry. A SmartRecruiters listing can lead to a different publication ID. In that case continue manually. Recognising an address does not verify that the employer permits assistance or that its current form will work.

**When to rescan** includes a changed page, a new step, an expired preview or a revised profile, job or approval. Review any partial result before retrying. Occupied fields, conflicting labels, checkboxes, menus and common sensitive prompts are skipped. Keep salary, sponsorship, work rights, identity and other declarations under your control. Keyword rules cannot detect every sensitive question.

**Session limits** allow one employer window at a time. **Back to kit** keeps the window open for the same job and dashboard tab. The window closes after 30 minutes without a scan or fill from JobPilot, even if you are typing on the employer site. Save work before leaving. If you closed the dashboard tab, finish or close the original employer window manually before starting over.

For LinkedIn, use **Manual application review**. Sign in and operate Easy Apply yourself. This feature never reads or fills LinkedIn, handles sign-in challenges, clicks through employer pages or submits an application.

### Read-only Gmail alerts

1. In a Google Cloud project enable the Gmail API and set up your OAuth consent screen. Create an OAuth client of type **Desktop app**. If testing, add your own email as a test user. See the [Google Python quickstart](https://developers.google.com/workspace/gmail/api/quickstart/python).
2. Save that client configuration as **private/credentials.json**. Run **Setup-Gmail.cmd** and complete the Google sign-in yourself.
3. Under **Sources**, check **Include Gmail alerts**, save and sync. The requested scope grants read access to the mailbox. Job discovery queries the listed alert senders. Application follow-ups use a separate subject search. Disable both settings to stop scheduled Gmail checks.
4. To disconnect, uncheck both Gmail options, save, revoke access in your Google account and remove private/token.json. If consent expires, reconnect via the setup script. Saved .eml import needs no Gmail authorisation.

### Optional AI drafting

The local drafts use templates. AI calls are separate opt-in actions in your live application kit. They require API access and can incur charges. Use a model available to your account that supports the [Responses API](https://developers.openai.com/api/docs/quickstart) and structured outputs for screening drafts. No SDK or model key is bundled.

After first launch, close the server and run the following in PowerShell from this folder. Paste your API key only into the masked prompt.

    $credential = Read-Host 'OpenAI API key' -AsSecureString
    $env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $credential).Password
    $env:JOBPILOT_MODEL = Read-Host 'Model ID available to your API project'
    try {
        .\.venv\Scripts\python.exe -m jobpilot
    } finally {
        Remove-Item Env:OPENAI_API_KEY, Env:JOBPILOT_MODEL -ErrorAction SilentlyContinue
    }

**Draft with AI** sends the role, company, description, summary, skills, work history, relocation and sponsorship preferences. **Suggest answer** is available for added questions after profile confirmation. It sends the individual question, role, company, summary and work history. Dedicated contact, salary and notes fields are excluded. Remove any sensitive material from all free text first. Requests use store=false. Provider data policies still apply.

The app requires an exact excerpt of your profile for an AI screening draft and blocks common sensitive question types. An excerpt does not prove that every claim in a draft is true. Verify wording, numbers and implications. No AI answer is saved automatically or sent to a recruiter.

### Daily preparation on Windows

After a successful manual run, double-click **Enable-Daily.cmd** and confirm to schedule 09:00 local time. For another time, run the first command below in PowerShell with your chosen time. Registration is optional and only affects your own signed-in Windows account. The PC needs network access. The time uses your system clock. No job will be submitted.

    .\Schedule-Daily.ps1 -At '09:00'
    .\Schedule-Daily.ps1 -Remove

The second command removes the task. If local policy restricts PowerShell scripts, create a basic daily task in Windows Task Scheduler with program **.venv\Scripts\python.exe** using its absolute path, arguments **-m jobpilot daily**, and **Start in** set to the extracted project folder. Run only when logged in. Check the run report in Daily queue and the import summary in Sources. Refresh the dashboard after a scheduled run.

## Data and backups

* The app listens on 127.0.0.1 only. The dashboard has no account password. Use a trusted single-user computer. Do not expose the port to the network.
* Personal data is unencrypted in the private folder. Protect it with OS permissions and disk encryption. The live and demo databases are separate. Downloads live wherever your browser saves files.
* The private profile JSON seeds a new live database once. Edit the profile in the dashboard from then on. For a backup, stop the server and copy **private/live.sqlite3** to secure storage. Use the SQLite file for a full backup.
* Before sharing, exclude **private/**, **.venv/**, exported files, tokens, logs and personal examples. A clean source ZIP can be created with **python scripts/package.py**. It excludes the personalised seed by default.
* JOBPILOT_HOME may point to another private data directory. The first launch in an empty directory creates a blank personal profile. Use the same setting for scheduled runs.

## Developers

Open the extracted folder in VS Code and select the .venv interpreter. The backend uses Python, FastAPI and SQLite. The dashboard uses plain JavaScript and CSS with no frontend build. The entry point is jobpilot/__main__.py. See [implementation notes](docs/architecture.md).

On macOS or Linux, from the project root run

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python -m jobpilot

To test on Windows use **Run-Tests.cmd**. This installs test dependencies and Chromium. For individual checks on other systems use the project interpreter.

    python -m pip install -r requirements-test.txt
    python -m unittest tests.test_core tests.test_queue tests.test_career tests.test_review tests.test_followups tests.test_automation -v
    node --test tests/views.test.cjs tests/forms.test.cjs
    python -m playwright install chromium
    python -m unittest tests.test_browser -v

Node 20+ is optional for the JavaScript tests. The Python tests use separate temporary data. External integrations use fixtures. The browser suite exercises a local practice form and intercepts off-site requests. It does not apply to any real vacancy.

## Command reference

| Command | Action |
| --- | --- |
| python -m jobpilot | Start the dashboard on this computer |
| python -m jobpilot sync | Import configured sources only |
| python -m jobpilot prepare | Build packets from saved personal jobs without network calls |
| python -m jobpilot daily | Run the entire saved personal workflow |
| python -m jobpilot demo | Run the complete offline demo using sample data |
| python -m jobpilot.migrate | Copy an existing v1.0, v1.2, v1.3, v1.4 or v1.5 tracker before first launch |

The scheduled process never uses an AI API key, opens an employer form, sends an email or submits an application. Refresh the browser to see changes made by command-line runs. If a source reports an error the process may return a failure code even when other sources succeeded. Check the report before retrying.
