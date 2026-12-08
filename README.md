# Bulk SEO & AI Search Readiness Auditor (GEO Checker)

Audit hundreds of websites in bulk to measure how easily **ChatGPT, Perplexity, Gemini, and Google AI Overviews** can crawl, understand, and recommend a brand.

## What This Tool Checks
- **AI Crawler Access (`/robots.txt`):** Detects whether `GPTBot`, `ClaudeBot`, `Google-Extended`, or `PerplexityBot` are accidentally blocked.
- **LLM Indexing Guide (`/llms.txt`):** Verifies whether the domain publishes an `/llms.txt` file.
- **Structured Data (`JSON-LD`):** Extracts Schema.org types (`Organization`, `Product`, `FAQPage`, `LocalBusiness`) that AI answer engines rely on for citations.
- **Core On-Page SEO:** Checks title length, meta description length, canonical tags, and H1 structure.
- **Agency Sales Pitch Summary:** Generates a plain-English diagnosis for every URL so SEO and marketing agencies can export results directly to CSV or Google Sheets for client outreach.

## Use Cases
- **SEO & GEO Agencies:** Audit 500 prospect domains overnight and filter for businesses scoring below 50/100.
- **n8n / Make.com Workflows:** Connect via Apify API to automatically score leads before sending personalized outreach emails.
- **Brand Owners:** Benchmark your domain's AI visibility against top competitors.