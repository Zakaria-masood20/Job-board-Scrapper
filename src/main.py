from __future__ import annotations

import hashlib
import json
from typing import Dict, List
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse

from apify import Actor
from playwright.async_api import async_playwright, Page
from bs4 import BeautifulSoup
from .data_enrichment import enrich_job_data


async def main() -> None:
    """Enhanced Job Board Scraper Actor with Playwright for dynamic content."""
    async with Actor:
        # Get input with comprehensive defaults
        actor_input = await Actor.get_input() or {}
        
        # Core configuration
        base_url = actor_input.get("startUrl", "https://remoteok.com")
        search_query = actor_input.get("searchKeywords", "")
        location_pref = actor_input.get("location", "")
        max_pages = actor_input.get("maxPages", 5)
        
        # Job filters
        min_salary = actor_input.get("minSalary", 0)
        max_salary = actor_input.get("maxSalary", 0)
        job_type = actor_input.get("jobType", "all")
        experience_level = actor_input.get("experienceLevel", "all")
        include_description = actor_input.get("includeDescription", True)
        
        # Parse keywords into skills list
        required_skills = [s.strip() for s in search_query.split(",")] if search_query else []
        
        # Determine platform from URL
        if "remoteok.com" in base_url:
            platform = "remoteok"
        elif "linkedin.com" in base_url:
            platform = "linkedin"
        elif "indeed.com" in base_url:
            platform = "indeed"
        else:
            platform = "generic"
        
        # Fixed configuration
        max_jobs = 1000  # Internal limit
        delay_between_pages = 2000
        company_size = "any"
        exclude_keywords = []
        
        # Fixed settings for data inclusion
        include_company_details = True
        include_salary = True
        include_requirements = True
        include_benefits = False
        
        # Output settings
        enrich_data = True
        calculate_relevance = bool(required_skills)
        sort_by = "relevance" if calculate_relevance else "date"
        
        # Disable notifications for now
        enable_notifications = False
        notification_threshold = 80
        webhook_url = ""
        
        # Prepare filtering parameters
        filter_keywords = required_skills
        locations = [location_pref] if location_pref else []
        job_types = [job_type] if job_type != "all" else []
        experience_levels = [experience_level] if experience_level != "all" else []
        
        # Performance settings
        max_concurrency = actor_input.get("maxConcurrency", 5)
        navigation_timeout = actor_input.get("navigationTimeout", 60000)
        retry_on_blocked = actor_input.get("retryOnBlocked", True)
        
        # Validation
        if not base_url:
            raise ValueError('Missing URL configuration!')
        
        Actor.log.info(f"Starting Job Board Scraper")
        Actor.log.info(f"URL: {base_url}")
        Actor.log.info(f"Search: '{search_query}' | Location: '{location_pref}' | Type: {job_type}")
        Actor.log.info(f"Max Pages: {max_pages}")
        if min_salary or max_salary:
            Actor.log.info(f"Salary Range: ${min_salary} - ${max_salary if max_salary else 'unlimited'}")
        
        # Initialize storage
        all_jobs = []
        seen_job_ids = set()
        stats = {
            "totalJobs": 0,
            "totalErrors": 0,
            "uniqueCompanies": set(),
            "jobsByLocation": {},
            "jobsByType": {},
            "salaryData": [],
            "crawlStartTime": datetime.now().isoformat()
        }
        
        # Start Playwright
        async with async_playwright() as p:
            # Launch browser with Apify-compatible settings
            browser = await p.chromium.launch(
                headless=True,
                args=['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
            )
            
            # Create browser context with appropriate settings
            context = await browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            )
            
            # Create page
            page = await context.new_page()
            
            # Set timeout
            page.set_default_timeout(navigation_timeout)
            
            jobs_collected = 0
            
            for page_num in range(1, max_pages + 1):
                # Check if we've reached max jobs limit
                if max_jobs > 0 and jobs_collected >= max_jobs:
                    Actor.log.info(f"Reached maximum jobs limit ({max_jobs})")
                    break
                    
                try:
                    # Construct page URL with search parameters
                    page_url = construct_search_url(base_url, platform, page_num, search_query, location_pref, job_type)
                    
                    # Add delay between pages (except first page)
                    if page_num > 1:
                        await page.wait_for_timeout(delay_between_pages)
                    
                    Actor.log.info(f"Fetching page {page_num}/{max_pages}: {page_url}")
                    
                    # Navigate with retry logic
                    max_retries = 3 if retry_on_blocked else 1
                    success = False
                    
                    for retry in range(max_retries):
                        try:
                            await page.goto(page_url, wait_until='networkidle')
                            # Wait for content to load
                            await page.wait_for_timeout(2000)
                            success = True
                            break
                        except Exception as e:
                            if retry < max_retries - 1:
                                Actor.log.warning(f"Navigation failed, retrying: {e}")
                                await page.wait_for_timeout(2 ** retry * 1000)
                            else:
                                raise
                    
                    if not success:
                        Actor.log.error(f"Failed to fetch page {page_num}")
                        stats["totalErrors"] += 1
                        continue
                    
                    # Get page content
                    content = await page.content()
                    soup = BeautifulSoup(content, "lxml")
                    
                    # Extract jobs based on the platform
                    if platform == "remoteok":
                        jobs = await extract_remoteok_jobs(page, soup, base_url, include_description)
                    elif platform == "linkedin":
                        jobs = await extract_linkedin_jobs(page, soup, base_url, include_description)
                    elif platform == "indeed":
                        jobs = await extract_indeed_jobs(page, soup, base_url, include_description)
                    else:
                        jobs = await extract_generic_jobs(soup, base_url, include_description)
                    
                    if not jobs:
                        Actor.log.info(f"No jobs found on page {page_num}, stopping pagination")
                        break
                    
                    Actor.log.info(f"Found {len(jobs)} jobs on page {page_num}")
                    
                    # Process and filter jobs
                    for job in jobs:
                        try:
                            # Generate unique ID
                            job_id = generate_job_id(job)
                            if job_id in seen_job_ids:
                                Actor.log.debug(f"Skipping duplicate job: {job.get('title', 'Unknown')}")
                                continue
                            seen_job_ids.add(job_id)
                            
                            # Enrich job data if enabled
                            if enrich_data:
                                enriched_job = enrich_job_data(job)
                            else:
                                enriched_job = job.copy()
                            
                            # Apply filters
                            if not matches_enhanced_filters(enriched_job, {
                                "filterByKeywords": filter_keywords,
                                "excludeKeywords": exclude_keywords,
                                "minSalary": min_salary,
                                "maxSalary": max_salary,
                                "locations": locations,
                                "jobTypes": job_types,
                                "experienceLevels": experience_levels,
                                "companySize": company_size,
                                "requiredSkills": required_skills
                            }):
                                Actor.log.debug(f"Job filtered out: {enriched_job.get('title', 'Unknown')}")
                                continue
                            
                            # Check max jobs limit
                            if max_jobs > 0 and jobs_collected >= max_jobs:
                                break
                            
                            # Add metadata
                            enriched_job.update({
                                "jobId": job_id,
                                "scrapedAt": datetime.now().isoformat(),
                                "sourceUrl": page_url,
                                "pageNumber": page_num
                            })
                            
                            # Calculate relevance score if enabled
                            if calculate_relevance and filter_keywords:
                                enriched_job["relevanceScore"] = calculate_enhanced_relevance_score(
                                    enriched_job, filter_keywords, required_skills, job_type, experience_level
                                )
                            
                            # Check for high-relevance notifications
                            if (enable_notifications and 
                                enriched_job.get("relevanceScore", 0) >= notification_threshold):
                                await send_notification(enriched_job, webhook_url)
                            
                            # Update statistics
                            stats["uniqueCompanies"].add(enriched_job.get("company", "Unknown"))
                            location_type = enriched_job.get("locationDetails", {}).get("type", "unknown")
                            stats["jobsByType"][location_type] = stats["jobsByType"].get(location_type, 0) + 1
                            
                            if enriched_job.get("salaryMin"):
                                stats["salaryData"].append({
                                    "min": enriched_job["salaryMin"],
                                    "max": enriched_job.get("salaryMax", enriched_job["salaryMin"])
                                })
                            
                            # Store job
                            all_jobs.append(enriched_job)
                            stats["totalJobs"] += 1
                            jobs_collected += 1
                            
                            Actor.log.info(f"Stored job {jobs_collected}: {enriched_job['title']} at {enriched_job['company']} (Score: {enriched_job.get('relevanceScore', 'N/A')})")
                            
                        except Exception as e:
                            Actor.log.warning(f"Error processing job: {e}")
                            stats["totalErrors"] += 1
                    
                    # Save batch to dataset
                    if len(all_jobs) > 0 and len(all_jobs) % 50 == 0:
                        await Actor.push_data(all_jobs[-50:])
                        Actor.log.info(f"Saved batch of 50 jobs to dataset")
                    
                except Exception as e:
                    Actor.log.error(f"Error processing page {page_num}: {e}")
                    stats["totalErrors"] += 1
                    continue
            
            # Close browser
            await browser.close()
        
        # Save remaining jobs
        if all_jobs:
            remaining = len(all_jobs) % 50
            if remaining > 0:
                await Actor.push_data(all_jobs[-remaining:])
        
        # Sort results by relevance or date
        if all_jobs:
            all_jobs = sort_jobs(all_jobs, sort_by)
        
        # Calculate final statistics
        stats["uniqueCompanies"] = len(stats["uniqueCompanies"])
        stats["crawlEndTime"] = datetime.now().isoformat()
        stats["searchCriteria"] = {
            "url": base_url,
            "keywords": search_query,
            "location": location_pref,
            "jobType": job_type,
            "experienceLevel": experience_level,
            "salaryRange": f"${min_salary} - ${max_salary if max_salary else 'unlimited'}"
        }
        
        if stats["salaryData"]:
            avg_salary = sum((s["min"] + s["max"]) / 2 for s in stats["salaryData"]) / len(stats["salaryData"])
            stats["averageSalary"] = round(avg_salary)
        
        # Store statistics
        await Actor.set_value("STATS", stats)
        
        # Log final results
        Actor.log.info("=" * 50)
        Actor.log.info("Scraping completed successfully!")
        Actor.log.info(f"Total jobs scraped: {stats['totalJobs']}")
        Actor.log.info(f"Unique companies: {stats['uniqueCompanies']}")
        Actor.log.info(f"Total errors: {stats['totalErrors']}")
        Actor.log.info(f"Jobs by type: {json.dumps(stats['jobsByType'], indent=2)}")
        if "averageSalary" in stats:
            Actor.log.info(f"Average salary: ${stats['averageSalary']:,}")
        Actor.log.info("=" * 50)


async def extract_remoteok_jobs(page: Page, soup: BeautifulSoup, base_url: str, include_description: bool) -> List[Dict]:
    """Extract jobs specifically from RemoteOK site."""
    jobs = []
    parsed_url = urlparse(base_url)
    base = f"{parsed_url.scheme}://{parsed_url.netloc}"
    
    # RemoteOK stores jobs in table rows with specific attributes
    # Look for job rows (skip header/filter rows)
    job_rows = soup.select('tr[data-url]')
    
    if not job_rows:
        # Try alternate selectors
        job_rows = soup.select('tr.job')
    
    if not job_rows:
        # Try to find jobs in the main container
        job_rows = soup.select('table#jobsboard tr')
        # Filter out non-job rows
        job_rows = [row for row in job_rows if row.get('data-id') or 'job' in row.get('class', [])]
    
    Actor.log.debug(f"Found {len(job_rows)} potential job rows on RemoteOK")
    
    for row in job_rows:
        try:
            # Skip non-job rows
            if 'thead' in str(row.get('class', [])) or row.find('th'):
                continue
            
            # Extract job data from RemoteOK's specific structure
            job = {}
            
            # Title - RemoteOK puts this in h2 within td.company_and_position
            title_elem = row.select_one('td.company_and_position h2')
            if title_elem:
                job['title'] = title_elem.get_text(strip=True)
            
            # Company - in h3 or span within td.company_and_position
            company_elem = row.select_one('td.company_and_position h3')
            if not company_elem:
                company_elem = row.select_one('td.company_and_position .companyLink')
            if company_elem:
                job['company'] = company_elem.get_text(strip=True)
            
            # URL - from data-url attribute or anchor tag
            job_url = row.get('data-url')
            if job_url:
                job['url'] = urljoin(base, job_url)
            else:
                link_elem = row.select_one('a[href*="/remote-jobs/"]')
                if link_elem:
                    job['url'] = urljoin(base, link_elem['href'])
            
            # Salary - often in a dedicated cell
            salary_elem = row.select_one('td.salary') or row.select_one('.salary')
            if salary_elem:
                job['salary'] = salary_elem.get_text(strip=True)
            
            # Tags/Technologies
            tags = []
            tag_elems = row.select('.tag') or row.select('div.tags a')
            for tag in tag_elems:
                tag_text = tag.get_text(strip=True)
                if tag_text:
                    tags.append(tag_text)
            job['tags'] = tags
            
            # Location - RemoteOK is primarily remote
            location_elem = row.select_one('.location')
            if location_elem:
                job['location'] = location_elem.get_text(strip=True)
            else:
                job['location'] = 'Remote'  # Default for RemoteOK
            
            # Posted date
            time_elem = row.select_one('time') or row.select_one('.time')
            if time_elem:
                job['postedDate'] = time_elem.get('datetime', time_elem.get_text(strip=True))
            
            # Description if requested
            if include_description:
                desc_elem = row.select_one('div.description') or row.select_one('.expandContents')
                if desc_elem:
                    job['description'] = desc_elem.get_text(strip=True)
            
            # Only add job if we have at least a title
            if job.get('title'):
                jobs.append(job)
                Actor.log.debug(f"Extracted job: {job.get('title')} at {job.get('company', 'Unknown')}")
            
        except Exception as e:
            Actor.log.debug(f"Failed to parse RemoteOK job row: {e}")
            continue
    
    return jobs


async def extract_linkedin_jobs(page: Page, soup: BeautifulSoup, base_url: str, include_description: bool) -> List[Dict]:
    """Extract jobs specifically from LinkedIn."""
    jobs = []
    parsed_url = urlparse(base_url)
    base = f"{parsed_url.scheme}://{parsed_url.netloc}"
    
    # LinkedIn job card selectors
    job_cards = soup.select('li.jobs-search-results__list-item') or \
                soup.select('div.job-card-container') or \
                soup.select('div.base-card')
    
    Actor.log.debug(f"Found {len(job_cards)} potential job cards on LinkedIn")
    
    for card in job_cards:
        try:
            job = {}
            
            # Title
            title_elem = card.select_one('h3.base-search-card__title') or \
                        card.select_one('a.job-card-container__link') or \
                        card.select_one('h3.job-card-list__title')
            if title_elem:
                job['title'] = title_elem.get_text(strip=True)
            
            # Company
            company_elem = card.select_one('h4.base-search-card__subtitle') or \
                          card.select_one('a.job-card-container__company-name') or \
                          card.select_one('div.job-card-container__company-name')
            if company_elem:
                job['company'] = company_elem.get_text(strip=True)
            
            # Location
            location_elem = card.select_one('span.job-search-card__location') or \
                           card.select_one('div.job-card-container__metadata-wrapper')
            if location_elem:
                job['location'] = location_elem.get_text(strip=True)
            
            # URL
            link_elem = card.select_one('a.base-card__full-link') or \
                       card.select_one('a[href*="/jobs/view/"]')
            if link_elem and link_elem.get('href'):
                job['url'] = urljoin(base, link_elem['href'])
            
            # Posted date
            time_elem = card.select_one('time') or card.select_one('span.job-card-container__listed-time')
            if time_elem:
                job['postedDate'] = time_elem.get('datetime', time_elem.get_text(strip=True))
            
            # Only add if we have at least a title
            if job.get('title'):
                jobs.append(job)
                Actor.log.debug(f"Extracted LinkedIn job: {job.get('title')} at {job.get('company', 'Unknown')}")
                
        except Exception as e:
            Actor.log.debug(f"Failed to parse LinkedIn job card: {e}")
            continue
    
    return jobs


async def extract_indeed_jobs(page: Page, soup: BeautifulSoup, base_url: str, include_description: bool) -> List[Dict]:
    """Extract jobs specifically from Indeed."""
    jobs = []
    parsed_url = urlparse(base_url)
    base = f"{parsed_url.scheme}://{parsed_url.netloc}"
    
    # Indeed job card selectors
    job_cards = soup.select('div.job_seen_beacon') or \
                soup.select('div.jobsearch-SerpJobCard') or \
                soup.select('div.result')
    
    Actor.log.debug(f"Found {len(job_cards)} potential job cards on Indeed")
    
    for card in job_cards:
        try:
            job = {}
            
            # Title
            title_elem = card.select_one('h2.jobTitle span[title]') or \
                        card.select_one('a.jobtitle') or \
                        card.select_one('h2.jobTitle')
            if title_elem:
                job['title'] = title_elem.get_text(strip=True)
            
            # Company
            company_elem = card.select_one('span.companyName') or \
                          card.select_one('div.companyName') or \
                          card.select_one('a[data-testid="company-name"]')
            if company_elem:
                job['company'] = company_elem.get_text(strip=True)
            
            # Location
            location_elem = card.select_one('div.companyLocation') or \
                           card.select_one('div.locationsContainer')
            if location_elem:
                job['location'] = location_elem.get_text(strip=True)
            
            # Salary
            salary_elem = card.select_one('div.salary-snippet') or \
                         card.select_one('span.salary-snippet')
            if salary_elem:
                job['salary'] = salary_elem.get_text(strip=True)
            
            # URL
            link_elem = card.select_one('a[href*="/viewjob"]') or \
                       card.select_one('h2.jobTitle a')
            if link_elem and link_elem.get('href'):
                href = link_elem['href']
                job['url'] = urljoin(base, href) if not href.startswith('http') else href
            
            # Posted date
            date_elem = card.select_one('span.date') or card.select_one('span.visually-hidden')
            if date_elem:
                job['postedDate'] = date_elem.get_text(strip=True)
            
            # Only add if we have at least a title
            if job.get('title'):
                jobs.append(job)
                Actor.log.debug(f"Extracted Indeed job: {job.get('title')} at {job.get('company', 'Unknown')}")
                
        except Exception as e:
            Actor.log.debug(f"Failed to parse Indeed job card: {e}")
            continue
    
    return jobs


async def extract_generic_jobs(soup: BeautifulSoup, base_url: str, include_description: bool) -> List[Dict]:
    """Extract jobs using generic selectors for various job boards."""
    jobs = []
    parsed_url = urlparse(base_url)
    base = f"{parsed_url.scheme}://{parsed_url.netloc}"
    
    # Try multiple selector strategies
    job_selectors = [
        '.job-listing',
        '.job-card', 
        'article.job',
        'div.job-item',
        'li.job',
        '.job-post',
        '[class*="job-"]',
        'div[data-job]',
        'div[data-job-id]'
    ]
    
    job_cards = []
    for selector in job_selectors:
        found = soup.select(selector)
        if found:
            job_cards = found
            Actor.log.debug(f"Found {len(found)} jobs using selector: {selector}")
            break
    
    for card in job_cards:
        try:
            job = {}
            
            # Title extraction
            title_selectors = ['h2', 'h3', '.job-title', '.title', 'a.job-link', '[class*="title"]']
            for selector in title_selectors:
                elem = card.select_one(selector)
                if elem:
                    job['title'] = elem.get_text(strip=True)
                    break
            
            # Company extraction
            company_selectors = ['.company', '.company-name', '.employer', 'span.company', '[class*="company"]']
            for selector in company_selectors:
                elem = card.select_one(selector)
                if elem:
                    job['company'] = elem.get_text(strip=True)
                    break
            
            # URL extraction
            url_elem = card.select_one('a[href]')
            if url_elem and url_elem.get('href'):
                href = url_elem['href']
                job['url'] = urljoin(base, href) if not href.startswith('http') else href
            
            # Location
            location_selectors = ['.location', '.job-location', '.place', '[class*="location"]']
            for selector in location_selectors:
                elem = card.select_one(selector)
                if elem:
                    job['location'] = elem.get_text(strip=True)
                    break
            if not job.get('location'):
                job['location'] = 'Remote'
            
            # Salary
            salary_selectors = ['.salary', '.compensation', '.pay', '[class*="salary"]']
            for selector in salary_selectors:
                elem = card.select_one(selector)
                if elem:
                    job['salary'] = elem.get_text(strip=True)
                    break
            
            # Tags
            tags = []
            tag_selectors = ['.tag', '.skill', '.badge', '[class*="tag"]']
            for selector in tag_selectors:
                elems = card.select(selector)
                for elem in elems:
                    tag_text = elem.get_text(strip=True)
                    if tag_text and len(tag_text) < 50:
                        tags.append(tag_text)
            job['tags'] = tags
            
            # Description if requested
            if include_description:
                desc_selectors = ['.description', '.summary', '.job-description', '[class*="description"]']
                for selector in desc_selectors:
                    elem = card.select_one(selector)
                    if elem:
                        job['description'] = elem.get_text(strip=True)
                        break
            
            # Only add if we have a title
            if job.get('title'):
                jobs.append(job)
                
        except Exception as e:
            Actor.log.debug(f"Failed to parse job card: {e}")
            continue
    
    return jobs


def generate_job_id(job: Dict) -> str:
    """Generate unique job ID."""
    data = f"{job.get('title', '')}-{job.get('company', '')}-{job.get('location', '')}"
    return hashlib.md5(data.encode()).hexdigest()


def matches_filters(job: Dict, filters: Dict) -> bool:
    """Check if job matches all filters."""
    # Keyword inclusion
    if filters.get("filterByKeywords"):
        job_text = f"{job.get('title', '')} {job.get('description', '')} {' '.join(job.get('tags', []))}".lower()
        if not any(keyword.lower() in job_text for keyword in filters["filterByKeywords"]):
            return False
    
    # Keyword exclusion
    if filters.get("excludeKeywords"):
        job_text = f"{job.get('title', '')} {job.get('description', '')}".lower()
        if any(keyword.lower() in job_text for keyword in filters["excludeKeywords"]):
            return False
    
    # Salary range
    if filters.get("minSalary") and job.get("salaryMax"):
        if job["salaryMax"] < filters["minSalary"]:
            return False
    
    if filters.get("maxSalary") and job.get("salaryMin"):
        if job["salaryMin"] > filters["maxSalary"]:
            return False
    
    # Location
    if filters.get("locations"):
        location = job.get("location", "").lower()
        location_type = job.get("locationDetails", {}).get("type", "")
        if not any(loc.lower() in location or loc.lower() == location_type for loc in filters["locations"]):
            return False
    
    # Job type
    if filters.get("jobTypes"):
        job_type = job.get("jobType", job.get("locationDetails", {}).get("type", ""))
        if job_type not in filters["jobTypes"]:
            return False
    
    # Experience level
    if filters.get("experienceLevels"):
        exp_level = job.get("experienceLevel", "")
        if exp_level not in filters["experienceLevels"]:
            return False
    
    return True


def calculate_match_score(job: Dict, keywords: List[str]) -> int:
    """Calculate relevance score for job."""
    score = 0
    job_text = f"{job.get('title', '')} {job.get('description', '')} {' '.join(job.get('tags', []))}".lower()
    
    for keyword in keywords:
        if keyword.lower() in job_text:
            score += 20
            # Bonus if in title
            if keyword.lower() in job.get("title", "").lower():
                score += 10
    
    # Cap at 100
    return min(100, score)


def construct_search_url(base_url: str, platform: str, page_num: int, search_query: str = "", location: str = "", job_type: str = "") -> str:
    """Construct search URL with parameters based on platform."""
    
    # LinkedIn specific
    if "linkedin.com" in base_url:
        # Convert base URL to jobs search URL
        if "/jobs" not in base_url:
            url = "https://www.linkedin.com/jobs/search/"
        else:
            url = base_url
        
        params = []
        if search_query:
            params.append(f"keywords={search_query.replace(' ', '%20').replace(',', '%20')}")
        if location:
            params.append(f"location={location.replace(' ', '%20')}")
        if job_type == "remote":
            params.append("f_WT=2")  # LinkedIn remote work filter
        
        # LinkedIn uses start parameter for pagination (0, 25, 50, etc.)
        if page_num > 1:
            params.append(f"start={(page_num - 1) * 25}")
            
        if params:
            url = f"{url}?{'&'.join(params)}"
            
    # RemoteOK specific
    elif platform == "remoteok" or "remoteok.com" in base_url:
        url = base_url
        if search_query:
            # RemoteOK uses URL structure like: https://remoteok.com/remote-dev-jobs
            search_terms = search_query.lower().replace(" ", "-").replace(",", "-")
            url = f"{base_url}/remote-{search_terms}-jobs"
        
        # Add pagination
        if page_num > 1:
            separator = "?" if "?" not in url else "&"
            url = f"{url}{separator}page={page_num}"
            
    # Indeed specific
    elif "indeed.com" in base_url:
        if "/jobs" not in base_url:
            url = base_url + "/jobs"
        else:
            url = base_url
            
        params = []
        if search_query:
            params.append(f"q={search_query.replace(' ', '+')}")
        if location:
            params.append(f"l={location.replace(' ', '+')}")
        if page_num > 1:
            params.append(f"start={(page_num - 1) * 10}")
            
        if params:
            url = f"{url}?{'&'.join(params)}"
            
    # Generic job board
    else:
        url = base_url
        params = []
        
        if search_query:
            params.append(f"q={search_query.replace(' ', '+')}")
        if location:
            params.append(f"location={location.replace(' ', '+')}")
        if job_type != "all" and job_type != "":
            params.append(f"type={job_type}")
        if page_num > 1:
            params.append(f"page={page_num}")
            
        if params:
            separator = "?" if "?" not in url else "&"
            url = f"{url}{separator}{'&'.join(params)}"
    
    return url


def matches_enhanced_filters(job: Dict, filters: Dict) -> bool:
    """Enhanced filter matching with additional criteria."""
    # Use existing filter function as base
    if not matches_filters(job, filters):
        return False
    
    # Company size filtering
    company_size = filters.get("companySize")
    if company_size and company_size != "any":
        # This would require company size data - placeholder for now
        pass
    
    # Required skills filtering (must have ALL skills)
    required_skills = filters.get("requiredSkills", [])
    if required_skills:
        job_text = f"{job.get('title', '')} {job.get('description', '')} {' '.join(job.get('tags', []))}".lower()
        for skill in required_skills:
            if skill.lower() not in job_text:
                return False
    
    return True


def calculate_enhanced_relevance_score(job: Dict, keywords: List[str], skills: List[str], job_type: str, experience_level: str) -> int:
    """Calculate enhanced relevance score based on multiple criteria."""
    score = 0
    job_text = f"{job.get('title', '')} {job.get('description', '')} {' '.join(job.get('tags', []))}".lower()
    job_title = job.get('title', '').lower()
    
    # Keyword matching (base score)
    for keyword in keywords:
        if keyword.lower() in job_text:
            score += 15
            if keyword.lower() in job_title:
                score += 10  # Title bonus
    
    # Skills matching (higher weight)
    for skill in skills:
        if skill.lower() in job_text:
            score += 20
            if skill.lower() in job_title:
                score += 15  # Title bonus
    
    # Job type matching
    if job_type != "any":
        job_location_type = job.get("locationDetails", {}).get("type", "")
        if job_type.lower() == job_location_type.lower():
            score += 10
    
    # Experience level matching
    if experience_level != "any":
        job_exp_level = job.get("experienceLevel", "").lower()
        if experience_level.lower() in job_exp_level:
            score += 15
    
    # Salary bonus (if salary info available)
    if job.get("salaryMin"):
        score += 5
    
    # Recent posting bonus
    posted_date = job.get("postedDate")
    if posted_date:
        try:
            if isinstance(posted_date, str):
                posted_date = datetime.fromisoformat(posted_date.replace("Z", "+00:00"))
            if posted_date > datetime.now() - timedelta(days=7):
                score += 10  # Recent posting bonus
        except:
            pass
    
    return min(100, score)


def sort_jobs(jobs: List[Dict], sort_by: str) -> List[Dict]:
    """Sort jobs by specified criteria."""
    try:
        if sort_by == "relevance":
            return sorted(jobs, key=lambda x: x.get("relevanceScore", 0), reverse=True)
        elif sort_by == "salary":
            return sorted(jobs, key=lambda x: x.get("salaryMax", x.get("salaryMin", 0)), reverse=True)
        elif sort_by == "posted_date":
            def date_key(job):
                try:
                    date_str = job.get("postedDate", "")
                    if date_str:
                        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                    return datetime.min
                except:
                    return datetime.min
            return sorted(jobs, key=date_key, reverse=True)
        elif sort_by == "company":
            return sorted(jobs, key=lambda x: x.get("company", "").lower())
    except Exception as e:
        Actor.log.warning(f"Failed to sort jobs by {sort_by}: {e}")
    
    return jobs


async def send_notification(job: Dict, webhook_url: str = "") -> None:
    """Send notification for high-relevance job."""
    try:
        if webhook_url:
            import aiohttp
            notification_data = {
                "title": f"High-relevance job found!",
                "job": {
                    "title": job.get("title"),
                    "company": job.get("company"),
                    "url": job.get("url"),
                    "relevanceScore": job.get("relevanceScore"),
                    "salary": job.get("salary", "Not specified")
                },
                "timestamp": datetime.now().isoformat()
            }
            
            async with aiohttp.ClientSession() as session:
                await session.post(webhook_url, json=notification_data)
                Actor.log.info(f"Sent notification for job: {job.get('title')}")
        else:
            Actor.log.info(f"High-relevance job found: {job.get('title')} at {job.get('company')} (Score: {job.get('relevanceScore')})")
    except Exception as e:
        Actor.log.warning(f"Failed to send notification: {e}")