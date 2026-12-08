import asyncio
import json
import re
from urllib.parse import urljoin, urlparse

import requests
from apify import Actor
from bs4 import BeautifulSoup

AI_BOTS = ["GPTBot", "ClaudeBot", "Google-Extended", "PerplexityBot"]


def build_pitch_summary(score: int, blocked_bots: list[str], has_schema: bool, has_llms: bool) -> str:
    if score >= 80:
        return (
            f"Strong AI readiness ({score}/100): AI search crawlers can access this site "
            "and structured data is present. Minor metadata refinements can further increase citations."
        )

    gaps = []
    if blocked_bots:
        gaps.append(f"blocks {', '.join(blocked_bots)} in robots.txt")
    if not has_schema:
        gaps.append("lacks JSON-LD structured data")
    if not has_llms:
        gaps.append("has no /llms.txt AI guide")
    if not gaps:
        gaps.append("has incomplete title, meta description, or H1 tags")

    gap_text = " and ".join(gaps[:2])
    return (
        f"Your website scores {score}/100 for AI search visibility—it currently {gap_text}, "
        "making it harder for ChatGPT, Gemini, and Perplexity to recommend your business."
    )


def audit_single_url(raw_url: str) -> dict:
    target_url = raw_url.strip()
    if not target_url.startswith(("http://", "https://")):
        target_url = f"https://{target_url}"

    parsed = urlparse(target_url)
    base_url = f"{parsed.scheme}://{parsed.netloc}"
    headers = {"User-Agent": "Mozilla/5.0 (compatible; AIReadinessAuditBot/1.0)"}

    try:
        resp = requests.get(target_url, headers=headers, timeout=12)
        soup = BeautifulSoup(resp.text, "html.parser")

        title = soup.title.string.strip() if soup.title and soup.title.string else ""
        meta_desc_tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        meta_desc = meta_desc_tag.get("content", "").strip() if meta_desc_tag else ""
        canonical_tag = soup.find("link", attrs={"rel": lambda x: x and "canonical" in x})
        h1_tags = [h.get_text(strip=True) for h in soup.find_all("h1")]

        # Extract JSON-LD structured data
        json_ld_scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
        schema_types = []
        for script in json_ld_scripts:
            try:
                data = json.loads(script.string or "{}")
                if isinstance(data, dict) and "@type" in data:
                    schema_types.append(str(data["@type"]))
                elif isinstance(data, list):
                    schema_types.extend(
                        str(item.get("@type"))
                        for item in data
                        if isinstance(item, dict) and "@type" in item
                    )
            except json.JSONDecodeError:
                continue

        # Check robots.txt
        robots_text = ""
        try:
            r_resp = requests.get(urljoin(base_url, "/robots.txt"), headers=headers, timeout=8)
            if r_resp.status_code == 200:
                robots_text = r_resp.text
        except requests.RequestException:
            pass

        # Check llms.txt
        llms_txt_exists = False
        try:
            l_resp = requests.get(urljoin(base_url, "/llms.txt"), headers=headers, timeout=8)
            llms_txt_exists = l_resp.status_code == 200 and len(l_resp.text.strip()) > 20
        except requests.RequestException:
            pass

        blocked_bots = []
        for bot in AI_BOTS:
            is_blocked = bool(
                re.search(
                    rf"User-agent:\s*{re.escape(bot)}[\s\S]*?Disallow:\s*/\s*$",
                    robots_text,
                    re.I | re.M,
                )
            )
            if is_blocked:
                blocked_bots.append(bot)

        # Calculate score out of 100
        score = 0
        issues = []

        if 15 <= len(title) <= 65:
            score += 20
        else:
            issues.append("Optimize title tag length (15-65 chars)")

        if 50 <= len(meta_desc) <= 160:
            score += 20
        else:
            issues.append("Add or resize meta description (50-160 chars)")

        if len(h1_tags) == 1:
            score += 15
        else:
            issues.append(f"Use exactly 1 H1 heading (found {len(h1_tags)})")

        if len(json_ld_scripts) > 0:
            score += 20
        else:
            issues.append("Add JSON-LD structured data for AI citations")

        if llms_txt_exists:
            score += 15
        else:
            issues.append("Create /llms.txt file for LLM guidance")

        if not blocked_bots:
            score += 10
        else:
            issues.append(f"Unblock AI crawlers in robots.txt: {', '.join(blocked_bots)}")

        grade = "Strong" if score >= 80 else ("Needs Work" if score >= 50 else "Poor")
        pitch = build_pitch_summary(score, blocked_bots, len(json_ld_scripts) > 0, llms_txt_exists)

        return {
            "url": target_url,
            "status_code": resp.status_code,
            "ai_readiness_score": score,
            "grade": grade,
            "title": title,
            "meta_description_present": bool(meta_desc),
            "canonical_present": bool(canonical_tag),
            "h1_count": len(h1_tags),
            "json_ld_present": len(json_ld_scripts) > 0,
            "schema_types": ", ".join(schema_types) if schema_types else "None",
            "robots_txt_found": bool(robots_text),
            "llms_txt_found": llms_txt_exists,
            "blocked_ai_bots": ", ".join(blocked_bots) if blocked_bots else "None",
            "pitch_summary": pitch,
            "recommended_fixes": " | ".join(issues) if issues else "None",
            "error": "",
        }

    except Exception as exc:
        return {
            "url": target_url,
            "status_code": 0,
            "ai_readiness_score": 0,
            "grade": "Error",
            "title": "",
            "meta_description_present": False,
            "canonical_present": False,
            "h1_count": 0,
            "json_ld_present": False,
            "schema_types": "None",
            "robots_txt_found": False,
            "llms_txt_found": False,
            "blocked_ai_bots": "Unknown",
            "pitch_summary": f"Audit failed: could not connect to {target_url}.",
            "recommended_fixes": "Verify domain is online and accessible.",
            "error": str(exc),
        }


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}
        raw_urls = actor_input.get("urls") or [
            "https://example.com",
            "https://www.python.org",
        ]
        max_concurrency = int(actor_input.get("maxConcurrency", 5))

        # Clean and deduplicate URLs
        seen = set()
        clean_urls = []
        for u in raw_urls:
            if isinstance(u, str) and u.strip() and u.strip() not in seen:
                seen.add(u.strip())
                clean_urls.append(u.strip())

        Actor.log.info(f"Starting AI readiness audit for {len(clean_urls)} URL(s)...")
        semaphore = asyncio.Semaphore(max(1, min(max_concurrency, 20)))

        async def process_url(url: str) -> dict:
            async with semaphore:
                result = await asyncio.to_thread(audit_single_url, url)
                await Actor.push_data(result)
                Actor.log.info(
                    f"Audited {result['url']} -> Score: {result['ai_readiness_score']}/100 ({result['grade']})"
                )
                return result

        results = await asyncio.gather(*(process_url(u) for u in clean_urls))
        Actor.log.info(f"Completed auditing {len(results)} websites.")


if __name__ == "__main__":
    asyncio.run(main())