#!/usr/bin/env python3
"""
StoryScanner O&O 4.5 — NBC Newsroom Pipeline
Scans NBC O&O station websites, filters and grades stories for national potential.
"""

import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import pytz
import re
import urllib.parse
from typing import List, Dict, Optional, Tuple
import time
import google.generativeai as genai
import json
import os

# Configure Gemini Pro API
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', 'AIzaSyBzL93ruJCdNcx84eTF-34GPyT_fGO4m2s')
genai.configure(api_key=GEMINI_API_KEY)

# Allowed O&O stations
STATIONS = {
    'WNBC': {'domain': 'https://www.nbcnewyork.com', 'market': 'New York'},
    'WBTS': {'domain': 'https://www.nbcboston.com', 'market': 'Boston'},
    'WCAU': {'domain': 'https://www.nbcphiladelphia.com', 'market': 'Philadelphia'},
    'WRC': {'domain': 'https://www.nbcwashington.com', 'market': 'Washington DC'},
    'WVIT': {'domain': 'https://www.nbcconnecticut.com', 'market': 'Connecticut'},
    'WTVJ': {'domain': 'https://www.nbcmiami.com', 'market': 'Miami'},
    'WMAQ': {'domain': 'https://www.nbcchicago.com', 'market': 'Chicago'},
    'KXAS': {'domain': 'https://www.nbcdfw.com', 'market': 'Dallas-Fort Worth'},
    'KNTV': {'domain': 'https://www.nbcbayarea.com', 'market': 'Bay Area'},
    'KNSD': {'domain': 'https://www.nbcsandiego.com', 'market': 'San Diego'},
    'KNBC': {'domain': 'https://www.nbclosangeles.com', 'market': 'Los Angeles'},
}

# Stopwords for Google query generation
STOPWORDS = {
    'a', 'an', 'the', 'to', 'for', 'of', 'on', 'in', 'at', 'from', 'and', 'or', 'but',
    'with', 'as', 'by', 'about', 'into', 'after', 'before', 'over', 'under', 'between',
    'within', 'without', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'this',
    'that', 'these', 'those', 'it', 'its', 'their', 'his', 'her', 'has', 'have', 'had'
}


class Story:
    """Represents a news story from an NBC affiliate."""

    def __init__(self, station: str, market: str, url: str, title: str,
                 published: Optional[datetime], byline: str, section: str,
                 has_video: bool, video_duration: Optional[str], description: str):
        self.station = station
        self.market = market
        self.url = url
        self.title = title
        self.published = published
        self.byline = byline
        self.section = section
        self.has_video = has_video
        self.video_duration = video_duration
        self.description = description

        # Assessment scores
        self.national_appeal = 0
        self.exclusivity = "unclear"
        self.visual_strength = 0
        self.source_credibility = 0
        self.notes = ""
        self.stars = 1  # 1-5 star rating (replaces letter grade)
        self.grade = "F"  # Keep for backward compatibility, but use stars
        self.national_interest_reason = ""  # Why this matters nationally
        self.enhanced_summary = ""  # Richer story summary
        self.ai_analyzed = False  # Track if Gemini analyzed this story

    def is_within_hours(self, hours: int, now_et: datetime) -> bool:
        """Check if story is within specified hours."""
        if not self.published:
            return False
        return (now_et - self.published).total_seconds() <= hours * 3600


class StoryScanner:
    """Main scanner class for NBC O&O websites."""

    def __init__(self, max_rows: int = 50, min_distinct_stations: int = 7, timeline_hours: int = 48, story_types: List[str] = None):
        self.max_rows = max_rows
        self.min_distinct_stations = min_distinct_stations
        self.timeline_hours = timeline_hours  # Configurable timeline
        self.story_types = story_types or []  # Focused search categories (consumer, health, etc.)
        self.now_et = datetime.now(pytz.timezone('America/New_York'))
        self.stories: List[Story] = []

    def fetch_page(self, url: str, timeout: int = 10) -> Optional[BeautifulSoup]:
        """Fetch and parse a webpage."""
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            return BeautifulSoup(response.content, 'html.parser')
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None

    def extract_stories_from_station(self, station_code: str, station_info: Dict) -> List[Story]:
        """Extract recent stories from a station website."""
        stories = []
        domain = station_info['domain']
        market = station_info['market']

        print(f"Scanning {station_code} ({market})...")

        # Fetch both homepage AND news section for more coverage
        pages_to_scan = [domain, f"{domain}/news/"]
        all_links = set()

        for page_url in pages_to_scan:
            soup = self.fetch_page(page_url)
            if not soup:
                continue

            # Look for article links (common NBC local patterns)
            article_selectors = [
                'article a[href*="/news/"]',
                'a[href*="/news/"]',
                '.headline a',
                'h2 a', 'h3 a',
                '[class*="article"] a',
                '[class*="story"] a'
            ]

            for selector in article_selectors:
                elements = soup.select(selector)
                for elem in elements[:30]:  # Increased from 20
                    href = elem.get('href')
                    if href and '/news/' in href:
                        # Normalize URL
                        if href.startswith('/'):
                            href = domain + href
                        elif not href.startswith('http'):
                            href = domain + '/' + href

                        # Only add if from this domain and not already found
                        if domain.replace('https://', '').replace('www.', '') in href:
                            all_links.add(href)

        # Process found links - increased limit for better coverage
        max_links = min(30, len(all_links))  # Check up to 30 links per station
        for link in list(all_links)[:max_links]:
            story = self.extract_story_details(link, station_code, market, domain)
            if story:
                # Check age using configurable timeline
                if story.published and self.now_et - story.published <= timedelta(hours=self.timeline_hours):
                    stories.append(story)

                    # Stop early if we have enough for this station (but higher limit)
                    if len(stories) >= 15:  # Increased from 8 to 15
                        break

            time.sleep(0.08)  # Slightly faster rate limiting

        return stories

    def extract_story_details(self, url: str, station: str, market: str, domain: str) -> Optional[Story]:
        """Extract details from a story page."""
        soup = self.fetch_page(url)
        if not soup:
            return None

        # Extract title
        title = ""
        title_selectors = ['h1', 'meta[property="og:title"]', 'title']
        for selector in title_selectors:
            elem = soup.select_one(selector)
            if elem:
                title = elem.get('content') if elem.name == 'meta' else elem.get_text(strip=True)
                break

        if not title:
            return None

        # Extract description
        description = ""
        desc_selectors = [
            'meta[property="og:description"]',
            'meta[name="description"]',
            '.article-body p',
            'article p'
        ]
        for selector in desc_selectors:
            elem = soup.select_one(selector)
            if elem:
                description = elem.get('content') if elem.name == 'meta' else elem.get_text(strip=True)
                break

        # Extract published time
        published = None
        time_selectors = [
            'meta[property="article:published_time"]',
            'time[datetime]',
            '[class*="publish"] time',
            '[class*="date"]'
        ]
        for selector in time_selectors:
            elem = soup.select_one(selector)
            if elem:
                time_str = elem.get('content') or elem.get('datetime') or elem.get_text(strip=True)
                published = self.parse_datetime(time_str)
                break

        # Check for video - IMPROVED DETECTION
        has_video = False
        video_duration = None

        # Method 1: Check JSON-LD schema (most reliable for NBC sites)
        try:
            import json
            json_ld_scripts = soup.find_all('script', type='application/ld+json')
            for script in json_ld_scripts:
                try:
                    data = json.loads(script.string)
                    # Check if NewsArticle has video property
                    if isinstance(data, dict) and 'video' in data:
                        video_obj = data['video']
                        if isinstance(video_obj, dict) and video_obj.get('@type') == 'VideoObject':
                            has_video = True
                            # Extract duration (format: PT02M27S or PT43S)
                            duration_str = video_obj.get('duration', '')
                            if duration_str:
                                # Parse ISO 8601 duration format
                                import re
                                match = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', duration_str)
                                if match:
                                    hours = int(match.group(1) or 0)
                                    minutes = int(match.group(2) or 0)
                                    seconds = int(match.group(3) or 0)

                                    if hours > 0:
                                        video_duration = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                                    else:
                                        video_duration = f"{minutes:02d}:{seconds:02d}"
                            break
                except:
                    continue
        except:
            pass

        # Method 2: Fallback - check for video/iframe tags
        if not has_video:
            video_indicators = soup.find_all(['video', 'iframe'])
            if video_indicators or 'video' in url.lower():
                has_video = True

        # Extract byline
        byline = ""
        byline_selectors = ['[class*="byline"]', '[class*="author"]', 'meta[name="author"]']
        for selector in byline_selectors:
            elem = soup.select_one(selector)
            if elem:
                byline = elem.get('content') if elem.name == 'meta' else elem.get_text(strip=True)
                break

        # Extract section
        section = ""
        if '/news/' in url:
            section = 'news'

        return Story(
            station=station,
            market=market,
            url=url,
            title=title,
            published=published,
            byline=byline,
            section=section,
            has_video=has_video,
            video_duration=video_duration,
            description=description
        )

    def parse_datetime(self, time_str: str) -> Optional[datetime]:
        """Parse datetime string and convert to ET."""
        if not time_str:
            return None

        et_tz = pytz.timezone('America/New_York')

        # Try ISO format first
        try:
            dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
            return dt.astimezone(et_tz)
        except:
            pass

        # Try common formats
        formats = [
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%d',
            '%B %d, %Y',
            '%b %d, %Y'
        ]

        for fmt in formats:
            try:
                dt = datetime.strptime(time_str, fmt)
                dt = et_tz.localize(dt)
                return dt
            except:
                continue

        return None

    def should_exclude_story(self, story: Story) -> bool:
        """Check if story should be excluded - MINIMAL exclusions only."""
        title_lower = story.title.lower()
        desc_lower = story.description.lower()
        combined = title_lower + " " + desc_lower

        # Only exclude obvious non-news content
        # Exclude photo galleries
        if 'photo gallery' in combined or 'photos:' in title_lower:
            return True

        # Exclude routine weather forecasts only
        if 'forecast' in title_lower and ('today' in title_lower or 'tonight' in title_lower or 'weekend' in title_lower):
            return True

        # Exclude routine sports scores/recaps (but allow sports news)
        if ('recap' in title_lower or 'final score' in title_lower) and 'sport' in combined:
            return True

        return False

    def matches_story_types(self, story: Story) -> bool:
        """Check if story matches the requested story types for focused search."""
        combined = (story.title + " " + story.description).lower()

        # Define keywords for each story type
        type_keywords = {
            'consumer': ['scam', 'fraud', 'rip-off', 'recall', 'refund', 'consumer', 'overcharged',
                        'price', 'cost', 'expensive', 'settlement', 'class action', 'lawsuit',
                        'deceptive', 'misleading', 'warning', 'alert', 'ripped off'],
            'health': ['health', 'hospital', 'doctor', 'medical', 'disease', 'illness', 'outbreak',
                      'contaminated', 'toxic', 'poisoned', 'cancer', 'fda', 'cdc', 'vaccine',
                      'drug', 'treatment', 'patient', 'emergency room', 'mental health'],
            'investigative': ['investigation', 'investigates', 'exclusive', 'hidden camera',
                            'undercover', 'exposed', 'reveals', 'uncovers', 'special report'],
            'crime': ['murder', 'shooting', 'robbery', 'assault', 'crime', 'criminal', 'arrest',
                     'police', 'charges', 'suspect', 'victim', 'attack', 'violence'],
            'politics': ['election', 'mayor', 'governor', 'council', 'vote', 'voting', 'voter', 'legislation',
                        'political', 'campaign', 'ballot', 'democrat', 'republican', 'senator', 'congressman',
                        'congresswoman', 'representative', 'lawmaker', 'senate', 'congress', 'house',
                        'capitol', 'white house', 'president', 'bill', 'law', 'policy', 'executive order',
                        'state house', 'assembly', 'electoral', 'commissioner', 'delegate', 'alderman',
                        'supervisor', 'trustee', 'primary', 'caucus', 'debate', 'town hall', 'hearing',
                        'committee', 'subcommittee', 'veto', 'override', 'appropriations', 'budget',
                        'impeachment', 'confirmation', 'nomination', 'appointed', 'elected', 'sworn in',
                        'sworn-in', 'inauguration', 'term', 'office', 'administration', 'partisan',
                        'bipartisan', 'filibuster', 'amendment', 'resolution', 'ordinance', 'referendum'],
            'exclusive': ['exclusive', 'first on nbc', 'breaking news', 'just in', 'special report'],
            'other': []  # Catch-all, matches everything
        }

        # Check if story matches any of the selected types
        for story_type in self.story_types:
            if story_type == 'other':
                return True  # 'other' matches everything

            keywords = type_keywords.get(story_type, [])
            if any(keyword in combined for keyword in keywords):
                return True

        return False

    def assess_story_with_ai(self, story: Story):
        """Use Gemini Pro to assess story for national potential."""
        try:
            model = genai.GenerativeModel('gemini-pro')

            prompt = f"""You are a senior news editor at NBC News evaluating local affiliate stories for national potential. Think critically about what makes a story in one market matter to viewers across the country.

STORY DETAILS:
Station: {story.station} ({story.market})
Title: {story.title}
Description: {story.description[:500]}

EDITORIAL FRAMEWORK - Why would someone in NYC care about a LA story?

1. UNIVERSAL HUMAN EXPERIENCES
   - Does this affect basic human needs? (safety, health, money, family, justice)
   - "If it happened there, could it happen here?" factor
   - Relatable characters or situations viewers see themselves in
   - Emotional resonance: triumph, injustice, danger, inspiration

2. TREND INDICATORS & CANARY IN COAL MINE
   - Is this an early warning sign of something spreading nationally?
   - New scam/fraud pattern that could replicate elsewhere
   - Emerging health threat or contamination issue
   - Business practice that other companies might adopt
   - Policy change that other cities/states might follow
   - Tech issue affecting widespread products/services

3. "IT COULD BE YOU" FACTOR
   - Does this involve products/services people use everywhere?
   - National chains, apps, airlines, tech platforms
   - Common medications, food items, consumer goods
   - Widespread employer practices or workplace issues
   - Federal programs (SSI, Medicare, student loans)

4. SYSTEMIC FAILURES WITH BROADER IMPLICATIONS
   - Government accountability breakdown
   - Corporate malfeasance at national companies
   - Infrastructure failures (airports, power, water)
   - Education system issues
   - Healthcare access/cost problems
   - Law enforcement patterns

5. INJUSTICE & DAVID VS GOLIATH
   - Clear wrongdoing by powerful entity
   - Individual fighting large institution
   - Vulnerable populations being exploited
   - Rights violations
   - Stories that make viewers angry on behalf of victims

6. MONEY IN YOUR POCKET
   - Hidden fees, billing errors, overcharges
   - Tax implications, refunds, benefits
   - Housing costs, rent issues, real estate
   - Job market, wages, workplace rights
   - Retirement, savings, investments
   - Price gouging, inflation impact

7. SAFETY & SECURITY THREATS
   - Contaminated products in wide distribution
   - Data breaches, identity theft, hacking
   - Travel dangers, airline/road safety
   - Crime patterns using new methods
   - Environmental hazards (water, air, chemicals)
   - Child safety, school security

8. CULTURAL ZEITGEIST & VIRAL POTENTIAL
   - Connects to ongoing national conversation
   - Bizarre/unusual enough to be widely shared
   - Celebrity or high-profile connection
   - Visual/video element that travels on social
   - "Can you believe this?" factor

9. ASPIRATIONAL OR CAUTIONARY TALES
   - Innovative solutions other communities could adopt
   - Success stories demonstrating possibility
   - Cautionary tales preventing others from same fate
   - Life hacks, tips, solutions to common problems

10. INVESTIGATIVE/EXCLUSIVE VALUE
    - Information viewers can't get elsewhere
    - Hidden camera/undercover reveals
    - Data analysis showing patterns
    - Accountability journalism with documents/proof
    - First to expose something significant

EVALUATE WITH SENIOR EDITOR LENS:
- Would this story work on NBC Nightly News? TODAY show?
- Would viewers in other markets click/watch this?
- Does it answer "so what?" and "why should I care?"
- Is there a clear victim/antagonist/stakes?
- Can we localize this to other markets?
- Will this drive conversation/sharing?
Has Video: {'Yes' if story.has_video else 'No'}
Published: {story.published.strftime('%Y-%m-%d %H:%M') if story.published else 'Unknown'}

STAR RATING CRITERIA (be thoughtful and nuanced):

⭐⭐⭐⭐⭐ (5 STARS) - Reserve for truly exceptional stories:
- Affects millions of people directly (consumer products, health alerts, scams)
- Major accountability/investigative piece exposing systemic wrongdoing
- Emerging national threat/trend that's breaking here first
- Involves household-name companies/brands everyone uses
- Clear "this could happen to you anywhere" factor
- Strong emotional resonance + practical impact
- Example: Data breach at major bank, contaminated food recall, major airline safety issue

⭐⭐⭐⭐ (4 STARS) - Strong national interest:
- Affects specific demographic nationwide (seniors, parents, workers, etc.)
- Innovative solution or cautionary tale other communities need to know
- Exposes deceptive practice at regional/national business
- Part of documented national trend with local example
- Strong injustice angle that will resonate emotionally
- Could be localized to other markets easily
- Example: Nursing home abuse pattern, school safety innovation, workplace rights case

⭐⭐⭐ (3 STARS) - Decent story with some national hooks:
- Interesting human interest with broader relevance
- Local angle on national issue
- Consumer tip/warning that applies regionally
- Crime with unusual method/pattern
- Policy change that could spread to other cities
- Example: Local hero story, regional scam warning, unique crime method

⭐⭐ (2 STARS) - Mostly local significance:
- Standard local crime/accident (unless unusual method)
- City-specific policy without broader implications
- Local business/development without national chains
- Community events, local celebrations
- Example: Neighborhood crime, local road project, city council routine vote

⭐ (1 STAR) - Purely local, no national relevance:
- Routine local events with no broader meaning
- Stories that only matter to immediate community
- Weather forecasts, local sports recaps
- Purely procedural government actions
- Example: School calendar change, local parade announcement

KEY QUESTIONS TO ASK:
1. "If I lived in Seattle and saw this LA story, would I click?"
2. "Does this story have legs beyond the local market?"
3. "Would this make viewers check their own wallets/pantries/apps?"
4. "Is there a victim I can relate to or wrongdoer I want held accountable?"
5. "Does this story teach me something useful or make me feel something?"
6. "Could this same thing happen in my city/state?"

REQUIRED OUTPUT (JSON format only):
{{
    "stars": <1-5 integer>,
    "national_appeal": <1-10 integer>,
    "why_it_matters": "<Write a compelling 15-25 word explanation that answers: Why would someone outside this market care? What's the broader implication? Use language like 'This could happen anywhere' or 'Affects millions who...' or 'Exposes pattern of...' Be specific about WHO this affects and HOW.>",
    "story_type": "<investigative|consumer|health|breaking|human_interest|crime|politics|other>",
    "audience": "<Primary audience: consumers|parents|seniors|workers|travelers|voters|homeowners|patients|everyone|local_only>",
    "visual_quality": <1-10 if video present, else 3>,
    "cross_market_hook": "<One specific reason someone in a different city would click: 'I use that airline too' or 'That could be my grandmother' or 'I shop there' or 'Same thing happened here'>"
}}

IMPORTANT: Be critical and honest. Don't inflate ratings. Most local stories are genuinely 2-3 stars. Reserve 4-5 stars for stories with clear, demonstrable national impact. Your "why_it_matters" should be punchy and make the national angle crystal clear."""

            response = model.generate_content(prompt)
            result_text = response.text.strip()

            # Extract JSON from response
            if '```json' in result_text:
                result_text = result_text.split('```json')[1].split('```')[0]
            elif '```' in result_text:
                result_text = result_text.split('```')[1].split('```')[0]

            result = json.loads(result_text.strip())

            # Apply AI assessment
            story.stars = max(1, min(5, result.get('stars', 3)))
            story.national_appeal = max(1, min(10, result.get('national_appeal', 5)))
            story.national_interest_reason = result.get('why_it_matters', 'AI analysis pending')
            story.visual_strength = result.get('visual_quality', 3)
            story.ai_analyzed = True

            # Map stars to letter grades for compatibility
            star_to_grade = {5: 'A', 4: 'B', 3: 'C', 2: 'D', 1: 'F'}
            story.grade = star_to_grade.get(story.stars, 'C')

            print(f"  AI: {story.stars}⭐ - {story.title[:60]}...")

        except Exception as e:
            print(f"  AI analysis failed: {e}, using fallback")
            self.assess_story_fallback(story)

    def assess_story(self, story: Story):
        """Main assessment - routes to AI or fallback."""
        # Use AI assessment by default
        self.assess_story_with_ai(story)

    def assess_story_fallback(self, story: Story):
        """Fallback assessment if AI fails - uses rule-based system."""
        title_lower = story.title.lower()
        desc_lower = story.description.lower()
        combined = title_lower + " " + desc_lower

        story.national_appeal = 3  # Start lower - must earn points
        reasons = []  # Track why this story matters nationally

        # TIER 1: UNIVERSAL IMPACT - Stories that affect everyone (highest priority)
        universal_impact = {
            'scam': 'Consumer scam that could happen anywhere',
            'fraud': 'Fraud scheme that affects consumers nationwide',
            'recall': 'Product recall impacting customers everywhere',
            'data breach': 'Security breach affecting customer data',
            'settlement': 'Legal settlement with broader implications',
            'class action': 'Class action lawsuit with national relevance',
            'refund': 'Consumer refund story with lessons for others',
            'rip-off': 'Consumer protection issue',
            'overcharged': 'Pricing issue that resonates with consumers',
            'price increase': 'Cost of living impact',
            'housing crisis': 'Affordable housing challenges',
            'rent': 'Housing affordability issue',
            'eviction': 'Housing security concern',
        }

        for keyword, reason in universal_impact.items():
            if keyword in combined:
                story.national_appeal += 3
                reasons.append(reason)
                break  # Only count primary impact once

        # TIER 2: HEALTH & SAFETY - Stories about well-being
        health_safety = {
            'outbreak': 'Disease outbreak with potential spread',
            'contaminated': 'Food/water safety issue',
            'poisoned': 'Public health threat',
            'toxic': 'Environmental health hazard',
            'recalled drug': 'Medication safety alert',
            'cancer cluster': 'Environmental health concern',
            'dangerous': 'Public safety risk',
            'warning': 'Safety alert for consumers',
            'fda': 'Federal health/safety regulation',
            'cdc': 'National health guidance',
        }

        for keyword, reason in health_safety.items():
            if keyword in combined:
                story.national_appeal += 2.5
                reasons.append(reason)
                break

        # TIER 3: COMPELLING HUMAN STORIES - Emotional resonance
        human_interest = {
            'mother fighting': 'Parent advocacy story',
            'family speaks out': 'Personal story with broader impact',
            'exclusive interview': 'First-person account',
            'survivor': 'Resilience and survival story',
            'rescued': 'Dramatic rescue',
            'hero': 'Acts of courage',
            'reunited': 'Emotional reunion',
            'saved': 'Life-saving intervention',
            'battling': 'Personal struggle that resonates',
            'fighting for': 'Individual taking on system',
        }

        for keyword, reason in human_interest.items():
            if keyword in combined:
                story.national_appeal += 2
                reasons.append(reason)
                break

        # TIER 4: INVESTIGATION & ACCOUNTABILITY - Holding power accountable
        accountability = {
            'investigation': 'Investigative reporting',
            'exclusive': 'Exclusive reporting',
            'hidden camera': 'Undercover investigation',
            'exposed': 'Accountability journalism',
            'lawsuit': 'Legal action with implications',
            'charges filed': 'Criminal accountability',
            'fired': 'Consequences for wrongdoing',
            'resigned': 'Accountability for misconduct',
        }

        for keyword, reason in accountability.items():
            if keyword in combined:
                story.national_appeal += 1.5
                reasons.append(reason)
                break

        # TIER 5: TREND STORIES - Broader patterns
        trend_stories = {
            'nationwide': 'National trend',
            'across the country': 'Widespread phenomenon',
            'growing trend': 'Emerging pattern',
            'more and more': 'Increasing occurrence',
            'federal': 'Federal policy/action',
        }

        for keyword, reason in trend_stories.items():
            if keyword in combined:
                story.national_appeal += 1
                reasons.append(reason)
                break

        # BONUS: Video dramatically increases value
        if story.has_video:
            story.national_appeal += 2
            reasons.append('Strong visual storytelling')

        # Cap at 10
        story.national_appeal = min(10, story.national_appeal)

        # Generate national interest reason
        if reasons:
            story.national_interest_reason = reasons[0]  # Primary reason
        else:
            story.national_interest_reason = 'Local story with limited national appeal'

        # Enhanced summary combining description + national angle
        story.enhanced_summary = story.description

        # Exclusivity
        if 'exclusive' in combined or 'investigation' in combined:
            story.exclusivity = "exclusive"
        elif story.byline and 'nbc' in story.byline.lower():
            story.exclusivity = "strong original"
        else:
            story.exclusivity = "partial"

        # Visual strength
        story.visual_strength = 8 if story.has_video else 3

        # Source credibility
        story.source_credibility = 8  # NBC O&O stations have high credibility

        # GRADING - INTEREST BEATS RECENCY
        # A story from yesterday with high national appeal beats a fresh local story
        if story.national_appeal >= 8 and story.visual_strength >= 7:
            story.grade = "A"
            story.stars = 5
        elif story.national_appeal >= 7 or (story.has_video and story.national_appeal >= 6):
            story.grade = "B"
            story.stars = 4
        elif story.national_appeal >= 5:
            story.grade = "C"
            story.stars = 3
        elif story.national_appeal >= 3:
            story.grade = "D"
            story.stars = 2
        else:
            story.grade = "F"
            story.stars = 1

    def collect_stories(self):
        """Step 1: Collect stories from all stations."""
        distinct_stations = set()

        for station_code, station_info in STATIONS.items():
            # Keep collecting from all stations, don't stop early
            if len(self.stories) >= self.max_rows * 3:  # Collect 3x max to have more options
                break

            station_stories = self.extract_stories_from_station(station_code, station_info)

            for story in station_stories:
                if not self.should_exclude_story(story):
                    # If story types are specified, only include matching stories
                    if self.story_types:
                        if self.matches_story_types(story):
                            self.stories.append(story)
                            distinct_stations.add(station_code)
                    else:
                        self.stories.append(story)
                        distinct_stations.add(station_code)

        print(f"\nCollected {len(self.stories)} stories from {len(distinct_stations)} stations")
        if self.story_types:
            print(f"Focused search for: {', '.join(self.story_types)}")

    def filter_stories(self):
        """Step 2: Filter stories for national potential - PERMISSIVE MODE."""
        filtered = []

        for story in self.stories:
            # Use configurable timeline
            age_hours = (self.now_et - story.published).total_seconds() / 3600 if story.published else 999

            if age_hours > self.timeline_hours:  # Use configurable timeline
                continue

            # PERMISSIVE: Accept all stories that pass timeline check
            # Let the grading and user's frontend filters do the heavy lifting
            filtered.append(story)

        self.stories = filtered
        print(f"Filtered to {len(self.stories)} eligible stories (permissive mode)")

        # Deduplicate stories (same title appearing across multiple stations)
        self.deduplicate_stories()

    def deduplicate_stories(self):
        """Remove duplicate stories that appear on multiple NBC stations."""
        seen_titles = {}
        unique_stories = []

        for story in self.stories:
            # Normalize title for comparison (lowercase, remove extra spaces)
            normalized_title = ' '.join(story.title.lower().split())

            if normalized_title not in seen_titles:
                # First time seeing this title
                seen_titles[normalized_title] = story
                unique_stories.append(story)
            else:
                # Duplicate found - keep the one with better attributes
                existing = seen_titles[normalized_title]

                # Prefer story with video
                if story.has_video and not existing.has_video:
                    # Replace with video version
                    unique_stories.remove(existing)
                    unique_stories.append(story)
                    seen_titles[normalized_title] = story
                # If both have video or neither, keep the first one (already added)

        removed_count = len(self.stories) - len(unique_stories)
        if removed_count > 0:
            print(f"Removed {removed_count} duplicate stories")

        self.stories = unique_stories

    def assess_and_grade(self):
        """Step 3: Assess and grade stories."""
        for story in self.stories:
            self.assess_story(story)

    def select_and_format(self) -> List[Story]:
        """Step 4: Select best stories and format output."""
        # Sort by NATIONAL INTEREST first, then grade, then recency
        # This ensures compelling stories rise to top even if a day old
        grade_order = {'A': 0, 'B': 1, 'C': 2, 'D': 3, 'F': 4}
        self.stories.sort(
            key=lambda s: (
                -s.national_appeal,  # Higher appeal first (negative for descending)
                grade_order.get(s.grade, 5),  # Then by grade
                -(s.published.timestamp() if s.published else 0)  # Then by recency
            )
        )

        # Select stories with max 5 per station
        selected = []
        stations_included = set()
        station_counts = {}  # Track how many stories per station

        # Prioritize A and B
        for story in self.stories:
            if len(selected) >= self.max_rows:
                break
            station_count = station_counts.get(story.station, 0)
            if story.grade in ['A', 'B'] and station_count < 5:  # Max 5 per station
                selected.append(story)
                stations_included.add(story.station)
                station_counts[story.station] = station_count + 1

        # Add C sparingly
        for story in self.stories:
            if len(selected) >= self.max_rows:
                break
            station_count = station_counts.get(story.station, 0)
            if story.grade == 'C' and story not in selected and station_count < 5:
                selected.append(story)
                stations_included.add(story.station)
                station_counts[story.station] = station_count + 1

        # Add D only to reach station diversity
        for story in self.stories:
            if len(selected) >= self.max_rows:
                break
            station_count = station_counts.get(story.station, 0)
            if len(stations_included) < self.min_distinct_stations and story.grade == 'D' and story not in selected and station_count < 5:
                selected.append(story)
                stations_included.add(story.station)
                station_counts[story.station] = station_count + 1

        return selected[:self.max_rows]

    def generate_google_link(self, story: Story) -> str:
        """Generate Google search link from story summary."""
        # Use description for keywords
        text = story.description.lower()

        # Remove punctuation
        text = re.sub(r'[^\w\s]', ' ', text)

        # Split and remove stopwords
        words = [w for w in text.split() if w and w not in STOPWORDS]

        # Take 4-8 highest signal words (prioritize nouns, proper nouns)
        keywords = words[:6]

        # Build query
        domain = STATIONS[story.station]['domain'].replace('https://', '').replace('www.', '')
        query_parts = [f"site:{domain}"] + keywords
        query = '+'.join(query_parts)

        return f"https://www.google.com/search?q={query}"

    def format_video(self, story: Story) -> str:
        """Format video column."""
        if not story.has_video:
            return "NO"

        if story.video_duration:
            return f"YES / {story.video_duration}"

        return "YES / unknown"

    def format_published(self, story: Story) -> str:
        """Format published timestamp."""
        if not story.published:
            return "Unknown"

        return story.published.strftime('%Y-%m-%d %H:%M ET')

    def create_story_summary(self, story: Story) -> str:
        """Create 1-2 sentence story summary in broadcast style."""
        # Use first 200 chars of description
        summary = story.description[:200]
        if len(story.description) > 200:
            summary += "..."

        return summary

    def generate_markdown_table(self, stories: List[Story]) -> str:
        """Step 5: Generate final markdown table output."""
        lines = [
            "| Station / Market | Published (ET) | Story Summary (1–2 sentences) | Link | Video? | Grade |",
            "|------------------|----------------|-------------------------------|------|--------|-------|"
        ]

        for story in stories:
            station_market = f"{story.station} / {story.market}"
            published = self.format_published(story)
            summary = self.create_story_summary(story)

            # Try to use canonical URL, fall back to Google
            if story.url:
                link = f"[Link]({story.url})"
            else:
                google_url = self.generate_google_link(story)
                link = f"NO LINK | [Google?]({google_url})"

            video = self.format_video(story)
            grade = story.grade

            # Escape pipes in content
            summary = summary.replace('|', '\\|')

            line = f"| {station_market} | {published} | {summary} | {link} | {video} | {grade} |"
            lines.append(line)

        return '\n'.join(lines)

    def run(self) -> str:
        """Execute the full pipeline."""
        print(f"StoryScanner O&O 4.5 — Starting scan at {self.now_et.strftime('%Y-%m-%d %H:%M ET')}\n")

        # Step 1: Collect
        self.collect_stories()

        # Step 2: Filter
        self.filter_stories()

        # Step 3: Assess
        self.assess_and_grade()

        # Step 4 & 5: Select and format
        selected_stories = self.select_and_format()

        print(f"\nFinal selection: {len(selected_stories)} stories")
        print(f"Grade distribution: A={sum(1 for s in selected_stories if s.grade=='A')}, "
              f"B={sum(1 for s in selected_stories if s.grade=='B')}, "
              f"C={sum(1 for s in selected_stories if s.grade=='C')}, "
              f"D={sum(1 for s in selected_stories if s.grade=='D')}\n")

        return self.generate_markdown_table(selected_stories)


def generate_html_output(scanner, stories):
    """Generate HTML file for browser viewing."""
    html_header = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>NBC O&O Story Scanner Results</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
            max-width: 1400px;
            margin: 40px auto;
            padding: 20px;
            background-color: #f5f5f5;
        }
        h1 {
            color: #333;
            border-bottom: 3px solid #0078d4;
            padding-bottom: 10px;
        }
        .meta {
            color: #666;
            font-size: 14px;
            margin-bottom: 30px;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            background-color: white;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        th {
            background-color: #0078d4;
            color: white;
            padding: 12px;
            text-align: left;
            font-weight: 600;
            position: sticky;
            top: 0;
        }
        td {
            padding: 12px;
            border-bottom: 1px solid #ddd;
            vertical-align: top;
        }
        tr:hover {
            background-color: #f9f9f9;
        }
        a {
            color: #0078d4;
            text-decoration: none;
        }
        a:hover {
            text-decoration: underline;
        }
        .grade-A {
            background-color: #28a745;
            color: white;
            padding: 4px 8px;
            border-radius: 4px;
            font-weight: bold;
        }
        .grade-B {
            background-color: #17a2b8;
            color: white;
            padding: 4px 8px;
            border-radius: 4px;
            font-weight: bold;
        }
        .grade-C {
            background-color: #ffc107;
            color: #333;
            padding: 4px 8px;
            border-radius: 4px;
            font-weight: bold;
        }
        .grade-D {
            background-color: #dc3545;
            color: white;
            padding: 4px 8px;
            border-radius: 4px;
            font-weight: bold;
        }
        .station {
            font-weight: 600;
            color: #333;
        }
        .published {
            font-size: 13px;
            color: #666;
        }
        .video-yes {
            color: #28a745;
            font-weight: 600;
        }
        .video-no {
            color: #999;
        }
    </style>
</head>
<body>
    <h1>NBC O&O Story Scanner Results</h1>
    <div class="meta">Generated: {timestamp}</div>

    <table>
        <thead>
            <tr>
                <th>Station / Market</th>
                <th>Published (ET)</th>
                <th>Story Summary</th>
                <th>Link</th>
                <th>Video?</th>
                <th>Grade</th>
            </tr>
        </thead>
        <tbody>
"""

    html_footer = """        </tbody>
    </table>
</body>
</html>"""

    # Generate table rows
    rows = []
    for story in stories:
        video_class = "video-yes" if story.has_video else "video-no"
        video_text = scanner.format_video(story)

        row = f"""            <tr>
                <td class="station">{story.station} / {story.market}</td>
                <td class="published">{scanner.format_published(story)}</td>
                <td>{scanner.create_story_summary(story)}</td>
                <td><a href="{story.url}" target="_blank">Link</a></td>
                <td class="{video_class}">{video_text}</td>
                <td><span class="grade-{story.grade}">{story.grade}</span></td>
            </tr>"""
        rows.append(row)

    html = html_header.format(timestamp=scanner.now_et.strftime('%Y-%m-%d %H:%M ET'))
    html += '\n'.join(rows)
    html += '\n' + html_footer

    return html


def main():
    """Main entry point."""
    scanner = StoryScanner(max_rows=50, min_distinct_stations=7)
    table = scanner.run()
    print("\n" + "="*80)
    print("FINAL OUTPUT")
    print("="*80 + "\n")
    print(table)

    # Save markdown file
    with open('story_scanner_output.md', 'w') as f:
        f.write(f"# NBC O&O Story Scanner Results\n")
        f.write(f"Generated: {scanner.now_et.strftime('%Y-%m-%d %H:%M ET')}\n\n")
        f.write(table)

    # Save HTML file
    selected_stories = scanner.select_and_format()
    html_output = generate_html_output(scanner, selected_stories)
    with open('story_scanner_output.html', 'w') as f:
        f.write(html_output)

    print(f"\n\nResults saved to:")
    print(f"  - story_scanner_output.md (markdown)")
    print(f"  - story_scanner_output.html (open in browser)")


if __name__ == '__main__':
    main()
