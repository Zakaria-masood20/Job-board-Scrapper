from __future__ import annotations

import hashlib
import json
import re
from typing import Dict, List
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse

from apify import Actor
from playwright.async_api import async_playwright, Page
from bs4 import BeautifulSoup
from .data_enrichment import enrich_job_data
from .application_extractor import create_application_metadata
from .ats_scorer import ATSScorer, calculate_batch_ats_scores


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
        
        # Filter mode: 'strict', 'relaxed', or 'none'
        filter_mode = actor_input.get("filterMode", "relaxed")
        
        # Job filters
        min_salary = actor_input.get("minSalary", 0)
        max_salary = actor_input.get("maxSalary", 0)
        job_type = actor_input.get("jobType", "all")
        experience_level = actor_input.get("experienceLevel", "all")
        include_description = actor_input.get("includeDescription", True)
        
        # Advanced filtering options
        enable_filtering = actor_input.get("enableFiltering", True)
        match_percentage = actor_input.get("matchPercentage", 30)  # Min % of criteria to match
        
        # Handle jobTypes array (n8n sends as array)
        job_types_array = actor_input.get("jobTypes", [])
        if job_types_array and isinstance(job_types_array, list):
            job_type = job_types_array[0] if job_types_array else "all"
        
        # Parse keywords into skills list (only split by comma if it contains commas)
        if search_query and "," in search_query:
            required_skills = [s.strip() for s in search_query.split(",")]
        else:
            # Don't treat single search terms as required skills
            required_skills = []
        
        # Determine platform from URL - support many platforms
        platform_mapping = {
            "remoteok.com": "remoteok",
            "linkedin.com": "linkedin", 
            "indeed.com": "indeed",
            "glassdoor.com": "glassdoor",
            "monster.com": "monster",
            "ziprecruiter.com": "ziprecruiter",
            "dice.com": "dice",
            "angel.co": "angellist",
            "wellfound.com": "angellist",
            "stackoverflow.com/jobs": "stackoverflow",
            "weworkremotely.com": "weworkremotely",
            "flexjobs.com": "flexjobs",
            "upwork.com": "upwork",
            "freelancer.com": "freelancer",
            "simplyhired.com": "simplyhired",
            "careerbuilder.com": "careerbuilder",
            "seek.com": "seek",
            "naukri.com": "naukri",
            "jobstreet.com": "jobstreet"
        }
        
        platform = "generic"  # Default
        for domain, plat_name in platform_mapping.items():
            if domain in base_url.lower():
                platform = plat_name
                break
        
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
        # Use search keywords for filtering, but as OR not AND
        filter_keywords = [search_query] if search_query and not required_skills else required_skills
        locations = [location_pref] if location_pref else []
        
        # Handle job types - use the array from input or single value
        if job_types_array and isinstance(job_types_array, list):
            job_types = job_types_array
        else:
            job_types = [job_type] if job_type != "all" else []
            
        experience_levels = [experience_level] if experience_level != "all" else []
        
        # Performance settings
        max_concurrency = actor_input.get("maxConcurrency", 5)
        navigation_timeout = actor_input.get("navigationTimeout", 60000)
        retry_on_blocked = actor_input.get("retryOnBlocked", True)
        
        # Validation
        if not base_url:
            raise ValueError('Missing URL configuration!')
        
        Actor.log.info(f"Starting Universal Job Board Scraper")
        Actor.log.info(f"Platform: {platform} | URL: {base_url}")
        Actor.log.info(f"Search: '{search_query}' | Location: '{location_pref}' | Type: {job_type}")
        Actor.log.info(f"Filter Mode: {filter_mode} | Filtering: {enable_filtering}")
        if filter_mode == "relaxed":
            Actor.log.info(f"Match Threshold: {match_percentage}% of criteria")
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
        
        # Get proxy configuration from actor input
        proxy_config = actor_input.get("proxyConfiguration", {})
        
        # Start Playwright
        async with async_playwright() as p:
            # Prepare browser launch options
            browser_options = {
                'headless': True,
                'args': ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
            }
            
            # Setup Apify proxy if configured
            proxy_url = None
            if proxy_config.get("useApifyProxy"):
                # Get Apify proxy URL from environment or actor config
                try:
                    from apify import Actor
                    proxy_configuration = await Actor.create_proxy_configuration(
                        groups=proxy_config.get('apifyProxyGroups', ['RESIDENTIAL']),
                        country_code=proxy_config.get('apifyProxyCountry', 'US')
                    )
                    if proxy_configuration:
                        # Get the first proxy URL
                        proxy_urls = await proxy_configuration.new_urls(1)
                        if proxy_urls:
                            proxy_url = proxy_urls[0]
                            Actor.log.info(f"Using Apify proxy: {proxy_url.split('@')[1] if '@' in proxy_url else 'configured'}")
                except Exception as e:
                    Actor.log.warning(f"Failed to configure Apify proxy: {e}")
            
            # Launch browser with proxy if available
            if proxy_url:
                browser = await p.chromium.launch(
                    **browser_options,
                    proxy={'server': proxy_url}
                )
            else:
                browser = await p.chromium.launch(**browser_options)
            
            # Create browser context with appropriate settings
            context = await browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                # Add more realistic browser settings to avoid detection
                locale='en-US',
                timezone_id='America/New_York',
                permissions=['geolocation'],
                geolocation={'latitude': 40.7128, 'longitude': -74.0060},
                color_scheme='light',
                extra_http_headers={
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br',
                    'DNT': '1',
                    'Connection': 'keep-alive',
                    'Upgrade-Insecure-Requests': '1'
                }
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
                            # Different wait strategies for different platforms
                            if platform == "linkedin":
                                # LinkedIn needs special handling
                                await page.goto(page_url, wait_until='domcontentloaded', timeout=navigation_timeout)
                                # Wait for job cards to appear - updated selectors for LinkedIn
                                try:
                                    await page.wait_for_selector('div[data-job-id], ul.jobs-search__results-list li, .base-card, .job-card-container, section.jobs-search-results', timeout=15000)
                                except:
                                    Actor.log.warning("LinkedIn job selectors not found, checking for alternative selectors")
                                    # Try waiting for any job-related content
                                    try:
                                        await page.wait_for_selector('[class*="job"], [data-test*="job"]', timeout=5000)
                                    except:
                                        Actor.log.warning("No job content found on LinkedIn page")
                            elif platform == "indeed":
                                await page.goto(page_url, wait_until='networkidle', timeout=navigation_timeout)
                                # Wait for Indeed job cards
                                try:
                                    await page.wait_for_selector('.job_seen_beacon, .jobsearch-SerpJobCard, .result', timeout=10000)
                                except:
                                    pass
                            else:
                                await page.goto(page_url, wait_until='networkidle', timeout=navigation_timeout)
                            
                            # Additional wait for dynamic content
                            await page.wait_for_timeout(2000)
                            success = True
                            break
                        except Exception as e:
                            if retry < max_retries - 1:
                                Actor.log.warning(f"Navigation failed (attempt {retry + 1}/{max_retries}): {str(e)[:200]}")
                                await page.wait_for_timeout((retry + 1) * 3000)
                            else:
                                Actor.log.error(f"Failed after {max_retries} attempts: {str(e)[:200]}")
                                success = False
                                break
                    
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
                    
                    # Debug: Log filter configuration
                    if page_num == 1:
                        Actor.log.info(f"Filter config - Keywords: {filter_keywords}, Locations: {locations}, JobTypes: {job_types}, ExpLevels: {experience_levels}")
                    
                    # Process and filter jobs
                    for idx, job in enumerate(jobs):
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
                            
                            # Add application metadata
                            enriched_job["applicationMetadata"] = create_application_metadata(enriched_job, platform)
                            
                            # Debug first few jobs on first page
                            if page_num == 1 and idx < 3:
                                Actor.log.info(f"Job {idx+1} BEFORE filter: Title: {enriched_job.get('title')}, Company: {enriched_job.get('company')}, Location: {enriched_job.get('location')}, JobType: {enriched_job.get('jobType')}, ExpLevel: {enriched_job.get('experienceLevel')}")
                            
                            # Apply filters based on mode
                            filter_config = {
                                "filterByKeywords": filter_keywords,
                                "excludeKeywords": exclude_keywords,
                                "minSalary": min_salary,
                                "maxSalary": max_salary,
                                "locations": locations,
                                "jobTypes": job_types,
                                "experienceLevels": experience_levels,
                                "companySize": company_size,
                                "requiredSkills": required_skills,
                                "matchPercentage": match_percentage
                            }
                            
                            # Skip filtering entirely if disabled
                            if not enable_filtering:
                                pass  # Keep all jobs
                            elif not matches_enhanced_filters(enriched_job, filter_config, mode=filter_mode):
                                if page_num == 1 and idx < 3:
                                    Actor.log.info(f"Job {idx+1} FILTERED OUT (mode={filter_mode}): {enriched_job.get('title', 'Unknown')} at {enriched_job.get('company', 'Unknown')} - Location: {enriched_job.get('location', 'N/A')}, JobType: {enriched_job.get('jobType', 'N/A')}")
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
    
    # LinkedIn job card selectors - expanded list
    job_cards = soup.select('li.jobs-search-results__list-item') or \
                soup.select('div.job-card-container') or \
                soup.select('div.base-card') or \
                soup.select('div[data-job-id]') or \
                soup.select('ul.jobs-search__results-list li') or \
                soup.select('section.jobs-search-results article') or \
                soup.select('div.jobs-search-result-item') or \
                soup.select('li[data-occludable-job-id]')
    
    Actor.log.info(f"Found {len(job_cards)} potential job cards on LinkedIn")
    
    # If no cards found, log the page structure for debugging
    if not job_cards:
        Actor.log.warning("No job cards found. Page structure:")
        # Log main containers
        main_containers = soup.select('main, section, div[role="main"]')
        if main_containers:
            Actor.log.info(f"Found {len(main_containers)} main containers")
            for container in main_containers[:2]:  # Log first 2 containers
                Actor.log.debug(f"Container classes: {container.get('class', [])}")
        # Check if it's a different page type
        if soup.find(text=re.compile('no results|no jobs|not found', re.I)):
            Actor.log.info("Page indicates no jobs found for this search")
    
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
    """Extract jobs using adaptive generic selectors for any job board."""
    jobs = []
    parsed_url = urlparse(base_url)
    base = f"{parsed_url.scheme}://{parsed_url.netloc}"
    
    # Comprehensive selector strategies for any job board
    job_selectors = [
        # Common class patterns
        '.job-listing', '.job-card', '.job-item', '.job-post', '.job-result',
        '.job', '.listing', '.vacancy', '.opportunity', '.position',
        '[class*="job-"]', '[class*="listing-"]', '[class*="card-"]',
        
        # Semantic HTML
        'article.job', 'article[role="job"]', 'section.job',
        'li.job', 'div.job', 'tr.job',
        
        # Data attributes
        'div[data-job]', 'div[data-job-id]', '[data-jobid]', '[data-listing]',
        
        # Platform-specific but common
        '.jobsearch-result', '.job-search-result', '.search-result',
        '.job-tile', '.job-box', '.job-row',
        
        # Card-based layouts
        '.card', '.result-card', '.job-card-container',
        
        # List items
        'ul.jobs li', '.jobs-list li', '.results-list > *',
        
        # Table rows (some sites use tables)
        'table.jobs tr', 'tbody tr[class*="job"]'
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
            
            # Title extraction - adaptive for any field
            title_selectors = [
                'h1', 'h2', 'h3', 'h4',  # Headers
                '.job-title', '.title', '.position', '.position-title', '.job-name',
                '[class*="title"]', '[class*="position"]', '[class*="role"]',
                'a[class*="job"]', 'a[class*="title"]', 'a[class*="link"]',
                '[data-title]', '[title]',  # Data attributes
                '.heading', '.name', '.job-heading',
                # For non-tech jobs
                '.listing-title', '.opportunity-title', '.vacancy-title',
                # First link often contains title
                'a:first-of-type'
            ]
            for selector in title_selectors:
                elem = card.select_one(selector)
                if elem:
                    text = elem.get_text(strip=True)
                    # Skip if too short or too long (likely not a title)
                    if 5 < len(text) < 200:
                        job['title'] = text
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


def matches_filters_relaxed(job: Dict, filters: Dict) -> bool:
    """Relaxed filter matching - uses scoring system instead of strict matching."""
    score = 0
    total_criteria = 0
    
    # Keyword matching (partial match OK)
    if filters.get("filterByKeywords"):
        total_criteria += 1
        actual_keywords = [k for k in filters["filterByKeywords"] if k.strip()]
        if actual_keywords:
            job_text = f"{job.get('title', '')} {job.get('description', '')} {' '.join(job.get('tags', []))}".lower()
            matches = sum(1 for keyword in actual_keywords if keyword.lower() in job_text)
            if matches > 0:
                score += (matches / len(actual_keywords))
    
    # Location matching (flexible)
    if filters.get("locations") and filters["locations"]:
        total_criteria += 1
        location = job.get("location", "").lower()
        location_type = job.get("locationDetails", {}).get("type", "")
        
        for loc in filters["locations"]:
            if loc.lower() in location or loc.lower() == location_type or loc.lower() == "remote":
                score += 1
                break
    
    # Experience level matching (flexible)
    if filters.get("experienceLevels") and filters["experienceLevels"]:
        total_criteria += 1
        exp_level = job.get("experienceLevel", "").lower()
        job_title = job.get("title", "").lower()
        
        for exp in filters["experienceLevels"]:
            if exp.lower() in exp_level or exp.lower() in job_title:
                score += 0.7  # Partial credit
                break
            # Allow adjacent levels
            elif (exp.lower() == "senior" and exp_level in ["mid", "lead"]) or \
                 (exp.lower() == "mid" and exp_level in ["entry", "senior"]):
                score += 0.5
                break
    
    # Salary matching (range overlap)
    if filters.get("minSalary") and job.get("salaryMax"):
        total_criteria += 1
        if job["salaryMax"] >= filters["minSalary"]:
            score += 1
        elif job.get("salaryMin", 0) >= filters["minSalary"] * 0.8:  # 80% of min salary
            score += 0.5
    
    # Job type matching (flexible)
    if filters.get("jobTypes") and filters["jobTypes"]:
        total_criteria += 1
        job_type = job.get("jobType", "")
        if job_type in filters["jobTypes"] or "all" in filters["jobTypes"]:
            score += 1
        elif "remote" in filters["jobTypes"]:
            # Be lenient with remote matching
            score += 0.5
    
    # Calculate match percentage
    if total_criteria == 0:
        return True  # No criteria specified, accept all
    
    match_percentage = (score / total_criteria) * 100
    required_percentage = filters.get("matchPercentage", 30)
    
    return match_percentage >= required_percentage


def matches_filters(job: Dict, filters: Dict) -> bool:
    """Check if job matches all filters."""
    # Keyword inclusion (only filter if keywords exist and are non-empty)
    if filters.get("filterByKeywords"):
        # Skip if keywords is a list of empty strings
        actual_keywords = [k for k in filters["filterByKeywords"] if k.strip()]
        if actual_keywords:
            job_text = f"{job.get('title', '')} {job.get('description', '')} {' '.join(job.get('tags', []))}".lower()
            if not any(keyword.lower() in job_text for keyword in actual_keywords):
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
    
    # Location - be more lenient with location matching
    if filters.get("locations") and filters["locations"]:
        location = job.get("location", "").lower()
        location_type = job.get("locationDetails", {}).get("type", "")
        
        # If user specified "Remote", don't filter by location string
        has_remote_filter = any(loc.lower() == "remote" for loc in filters["locations"])
        if has_remote_filter:
            # For remote filter, only check if job_type filtering will handle it
            # Don't double-filter on location
            pass
        else:
            # For specific locations, check if any match
            if not any(loc.lower() in location or loc.lower() == location_type for loc in filters["locations"]):
                return False
    
    # Job type - make this a soft filter for LinkedIn
    if filters.get("jobTypes") and filters["jobTypes"]:
        # Check if job matches any of the specified types
        job_type = job.get("jobType", job.get("locationDetails", {}).get("type", ""))
        job_location = job.get("location", "").lower()
        
        # For remote filter, check multiple indicators but be lenient
        if "remote" in filters["jobTypes"]:
            # LinkedIn doesn't always mark remote jobs correctly
            # So we'll be more lenient here - just log a warning
            is_remote = (
                job_type == "remote" or
                "remote" in job_location or
                "worldwide" in job_location or
                "anywhere" in job_location or
                job.get("locationDetails", {}).get("type") == "remote"
            )
            # Don't filter out, just log
            if not is_remote:
                Actor.log.debug(f"Job may not be remote but keeping it: {job.get('title')} at {job.get('location')}")
        elif job_type not in filters["jobTypes"]:
            # For other job types, still filter
            return False
    
    # Experience level - be more flexible
    if filters.get("experienceLevels") and filters["experienceLevels"]:
        exp_level = job.get("experienceLevel", "").lower()
        job_title_lower = job.get("title", "").lower()
        job_desc_lower = job.get("description", "").lower()
        
        # Check if any experience level matches
        matches_exp = False
        for required_exp in filters["experienceLevels"]:
            required_exp_lower = required_exp.lower()
            
            # Be more flexible with experience matching
            if required_exp_lower == "senior":
                # Senior can include: senior, lead, principal, staff, architect
                senior_keywords = ["senior", "sr.", "lead", "principal", "staff", "architect", "expert"]
                if (exp_level in ["senior", "lead", "executive"] or
                    any(kw in job_title_lower for kw in senior_keywords)):
                    matches_exp = True
                    break
            elif required_exp_lower == "mid":
                # Mid can include mid or unspecified
                if exp_level in ["mid", "intermediate", ""] or exp_level == required_exp_lower:
                    matches_exp = True
                    break
            elif (exp_level == required_exp_lower or
                  required_exp_lower in job_title_lower or
                  required_exp_lower in job_desc_lower):
                matches_exp = True
                break
        
        # For senior filter, also accept mid-level jobs (they might consider senior candidates)
        if not matches_exp and "senior" in [e.lower() for e in filters["experienceLevels"]] and exp_level == "mid":
            Actor.log.debug(f"Including mid-level job for senior search: {job.get('title')}")
            matches_exp = True
        
        if not matches_exp:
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
        # Try different LinkedIn URL patterns based on location
        # For certain locations, LinkedIn might use a different URL structure
        if location and location.lower() in ['islamabad', 'karachi', 'lahore', 'pakistan']:
            # Try the direct jobs URL for better results
            url = f"https://www.linkedin.com/jobs/{search_query.replace(' ', '-').lower()}-jobs"
            if location:
                url += f"-{location.replace(' ', '-').lower()}"
            # Add pagination
            if page_num > 1:
                url += f"?start={(page_num - 1) * 25}"
            Actor.log.info(f"Using alternative LinkedIn URL format: {url}")
        else:
            # Standard LinkedIn search URL
            if "/jobs/search" not in base_url:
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
        # RemoteOK doesn't use URL-based search, it shows all jobs and filters client-side
        # We can only use pagination, the filtering will happen post-scraping
        url = base_url
        
        # Add pagination
        if page_num > 1:
            separator = "?" if "?" not in url else "&"
            url = f"{url}{separator}page={page_num}"
            
        # Log that we'll filter results post-scraping for RemoteOK
        if search_query or location:
            Actor.log.info(f"RemoteOK doesn't support URL-based search. Will filter for '{search_query}' and '{location}' after scraping.")
            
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


def matches_enhanced_filters(job: Dict, filters: Dict, mode: str = "relaxed") -> bool:
    """Enhanced filter matching with additional criteria and modes.
    
    Modes:
    - 'none': No filtering, return all jobs
    - 'relaxed': Flexible matching, partial criteria OK
    - 'strict': All criteria must match
    """
    # No filtering mode - accept all jobs
    if mode == "none":
        return True
    
    # Debug logging for first few jobs
    # Actor.log.debug(f"Checking filters for job: {job.get('title', 'Unknown')}")
    
    # For relaxed mode, use scoring system
    if mode == "relaxed":
        return matches_filters_relaxed(job, filters)
    
    # For strict mode, use original strict matching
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
        # Only filter if we actually have required skills
        if any(skill.strip() for skill in required_skills if skill.strip()):
            for skill in required_skills:
                if skill.strip() and skill.lower() not in job_text:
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
                # Handle various date formats
                from dateutil import parser
                posted_date = parser.parse(posted_date)
            if posted_date.replace(tzinfo=None) > datetime.now() - timedelta(days=7):
                score += 10  # Recent posting bonus
        except Exception as e:
            Actor.log.debug(f"Could not parse date '{posted_date}': {e}")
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