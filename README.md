# Amar Passport - a multi-agent assistant for Bangladesh e-passports

## Watch the demo video

[Click here to watch the agents in action (Google Drive)](https://drive.google.com/file/d/1fQxH2a6nzUuNm_e7qjG-XshaUPYpfqZH/view?usp=sharing)

The video walks through the four agents running through one of the test scenarios in the terminal and producing the final bilingual passport readiness report.

---

A small CrewAI project. Four agents work together like a tiny virtual consular office: you give them an applicant's profile (age, profession, page count, delivery speed, etc.) and they produce a Passport Readiness Report in both English and Bangla.

## What it does

You describe an applicant in plain Python (or in plain English in the notebook). The crew figures out the rest.

- The Policy Guardian decides whether the applicant is even allowed the validity they asked for. A 15-year-old asking for a 10-year passport gets overridden to 5 years and a warning shows up in the final report.
- The Document Architect builds a checklist that actually matches the applicant. Government employees get an NOC, married women with name changes get the marriage certificate row, minors get the parents' NID row.
- The Fee Calculator looks up the 2026 fee for the chosen page count and delivery speed, adds 15% VAT, and prints both the base and total in BDT.
- The Consular Scribe takes the three outputs and writes the final report: a one-line summary, a Markdown table in English, then a mirrored table in formal Bangla.

The whole thing runs on Groq (free tier) using `llama-3.3-70b-versatile` via LiteLLM.

## The agents

I went with four because the assignment asks for a minimum of three and the Bangla translation works much cleaner as its own agent than as a post-processing step.

1. The Policy Guardian (eligibility expert)
2. The Document Architect (checklist specialist)
3. The Chancellor of the Exchequer (fee calculator with VAT)
4. The Consular Scribe (bilingual report writer)

The task delegation chain is sequential. The Fee Calculator gets the Policy Guardian's output as `context` so it can never pick a validity the rules forbid even if the applicant originally asked for one. The Scribe gets all three earlier outputs as context.

## Scraping with a fallback

The Fee Calculator's `passport_fee_lookup` tool tries the live `epassport.gov.bd/landing/fees` page first. If the page is unreachable, returns an error, or the layout doesn't match what we expect, it falls back to the local 2026 fee structure I hard-coded from the assignment. The tool's JSON output includes a `source` field that says `live_scrape` or `local_fallback` so you can see in the report which path was taken. In practice the official portal blocks automated requests, so the demo almost always uses the fallback. The terminal video makes this visible.

## The 2026 fee table

```
                Regular     Express     Super-Express
48 pages
  5 years        4,025       6,325        8,625
  10 years       5,750       8,050       10,350
64 pages
  5 years        6,325       8,625       12,075
  10 years       8,050      10,350       13,800
```

VAT of 15% is added on top of those base fees.

## How to run

You need Python 3.12. CrewAI 1.x does not support 3.14 yet.

1. Clone and enter the folder.

2. Make a virtual environment and install deps.

   ```
   py -3.12 -m venv venv
   venv\Scripts\activate            # Windows
   source venv/bin/activate          # macOS / Linux
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and paste your Groq key.

   ```
   GROQ_API_KEY=your_groq_key_here
   GROQ_MODEL=groq/llama-3.3-70b-versatile
   ```

4. Run the demo.

   ```
   python main.py            # runs all 4 scenarios in order
   python main.py --quick    # only the first (assignment example)
   python main.py --scenario 2   # just the 15-year-old inconsistency case
   ```

   Add `--quiet` if you want to skip the verbose agent reasoning and only see the final reports.

## Example output

For the assignment's example applicant (24-year-old private sector employee, 64 pages, express delivery), the crew produces:

| Validity | Delivery | Pages | Base Fee | VAT 15% | Total | Documents | ID | Warnings |
|----------|----------|-------|----------|---------|-------|-----------|-----|----------|
| 10 yr | Express | 64 | 10,350 | 1,552 | **11,902 BDT** | NID, Application Summary, Payment Slip, Profession Proof | NID | None |

followed by the same row in Bangla.

For the 15-year-old asking a 10-year passport, the Validity column reads 5, the ID column reads Birth Registration, the Documents column includes the parents' NID, and the Warnings column carries both policy violations spelled out.

## What was annoying to get right

A few things took longer than I expected:

- CrewAI 1.x marks every system message with a Anthropic-style `cache_breakpoint` flag and then forgets to strip it for non-Anthropic providers. Groq's API rejected every call with a `property 'cache_breakpoint' is unsupported` error until I wrapped `litellm.completion` to scrub the flag.
- Python 3.14 was the only version I had installed on this machine and CrewAI's wheels require <=3.13, so I had to install Python 3.12 side-by-side first.
- The Bangla `%` symbol kept showing up as `%%` because I had escaped it Python-style in the task description. Removed the double percent and it came out clean.
- Restricting the live scraper to a short timeout was important. The official portal often returns a 403 after a few seconds and you don't want the demo to hang during the video.

## Files

```
.
├── main.py              runs the crew with verbose=True (good for recording)
├── agents.py            the 4 Agent() definitions + the LiteLLM patch
├── tasks.py             the Task() chain with context= delegation
├── tools.py             fee scraper + eligibility + document checklist tools
├── local_db.py          2026 fee structure and policy rules
├── demo.ipynb           Colab-friendly notebook with all scenarios
├── requirements.txt
├── .env.example
└── .gitignore
```

## Author

Md. Shadman Sakib Rahman
