"""Data enrichment utilities for job scraping."""

import re
import hashlib
from typing import Dict, List, Optional, Tuple
from datetime import datetime


def extract_salary(text: Optional[str]) -> Dict:
    """Extract salary information from text."""
    if not text:
        return {"salaryMin": None, "salaryMax": None, "salaryText": None}
    
    # Common salary patterns
    patterns = [
        r'\$?([\d,]+)k?\s*-\s*\$?([\d,]+)k?',  # $50k - $80k or 50000-80000
        r'\$?([\d,]+)k?\s*to\s*\$?([\d,]+)k?',  # $50k to $80k
        r'\$?([\d,]+)k?\s*-\s*\$?([\d,]+)',     # $50,000 - $80,000
        r'([\d,]+)\s*-\s*([\d,]+)\s*(?:USD|usd|dollars?)',  # 50000 - 80000 USD
        r'\$?([\d,]+)k?(?:\s*(?:per|\/)\s*(?:year|annum|yr))?',  # $50k per year
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            groups = match.groups()
            if len(groups) >= 2:
                # Range salary
                min_val = float(groups[0].replace(',', ''))
                max_val = float(groups[1].replace(',', ''))
                
                # Check if 'k' notation is used
                if 'k' in match.group(0).lower():
                    min_val *= 1000
                    max_val *= 1000
                elif min_val < 1000:  # Likely in thousands
                    min_val *= 1000
                    max_val *= 1000
                
                return {
                    "salaryMin": int(min_val),
                    "salaryMax": int(max_val),
                    "salaryText": match.group(0)
                }
            elif len(groups) == 1:
                # Single salary value
                val = float(groups[0].replace(',', ''))
                if 'k' in match.group(0).lower():
                    val *= 1000
                elif val < 1000:
                    val *= 1000
                
                return {
                    "salaryMin": int(val),
                    "salaryMax": int(val),
                    "salaryText": match.group(0)
                }
    
    return {"salaryMin": None, "salaryMax": None, "salaryText": None}


def determine_experience_level(title: str, description: str = "") -> str:
    """Determine experience level from job title and description."""
    text = f"{title} {description}".lower()
    
    # Senior/Lead indicators
    senior_keywords = [
        'senior', 'sr.', 'sr ', 'lead', 'principal', 'staff', 'architect',
        'head of', 'director', 'vp ', 'vice president', 'chief'
    ]
    
    # Junior/Entry indicators
    junior_keywords = [
        'junior', 'jr.', 'jr ', 'entry', 'graduate', 'intern', 'trainee',
        'apprentice', 'associate', 'freshman', 'newcomer'
    ]
    
    # Mid-level indicators
    mid_keywords = ['mid-level', 'mid level', 'intermediate', 'regular']
    
    # Executive indicators
    exec_keywords = ['executive', 'ceo', 'cto', 'cfo', 'coo', 'president', 'c-level']
    
    # Check patterns
    for keyword in exec_keywords:
        if keyword in text:
            return 'executive'
    
    for keyword in senior_keywords:
        if keyword in text:
            return 'senior'
    
    for keyword in junior_keywords:
        if keyword in text:
            return 'entry'
    
    for keyword in mid_keywords:
        if keyword in text:
            return 'mid'
    
    # Check years of experience if mentioned
    exp_match = re.search(r'(\d+)\+?\s*(?:years?|yrs?)\s*(?:of\s*)?experience', text)
    if exp_match:
        years = int(exp_match.group(1))
        if years <= 2:
            return 'entry'
        elif years <= 5:
            return 'mid'
        else:
            return 'senior'
    
    return 'mid'  # Default to mid-level


def extract_skills(text: str) -> List[Dict[str, str]]:
    """Extract technical skills from job description."""
    if not text:
        return []
    
    skills_db = {
        "programming": [
            "javascript", "typescript", "python", "java", "c++", "c#", "ruby", "go", 
            "rust", "php", "swift", "kotlin", "scala", "r", "matlab", "perl", "bash",
            "shell", "powershell", "objective-c", "dart", "elixir", "clojure", "haskell"
        ],
        "frontend": [
            "react", "angular", "vue", "svelte", "next.js", "nuxt", "gatsby", "ember",
            "html", "css", "sass", "less", "tailwind", "bootstrap", "material-ui",
            "webpack", "babel", "vite", "parcel", "rollup", "jquery", "redux", "mobx"
        ],
        "backend": [
            "node.js", "express", "nestjs", "django", "flask", "fastapi", "rails",
            "spring", "spring boot", ".net", "asp.net", "laravel", "symfony",
            "gin", "echo", "fiber", "phoenix", "sinatra", "koa", "fastify"
        ],
        "database": [
            "sql", "mysql", "postgresql", "mongodb", "redis", "elasticsearch",
            "cassandra", "dynamodb", "firebase", "supabase", "prisma", "sequelize",
            "oracle", "sql server", "mariadb", "couchdb", "neo4j", "influxdb"
        ],
        "cloud": [
            "aws", "azure", "google cloud", "gcp", "docker", "kubernetes", "terraform",
            "ansible", "jenkins", "circleci", "github actions", "gitlab ci", "travis ci",
            "cloudflare", "vercel", "netlify", "heroku", "digitalocean", "linode"
        ],
        "mobile": [
            "ios", "android", "react native", "flutter", "xamarin", "ionic",
            "swift", "swiftui", "kotlin", "java", "objective-c", "cordova"
        ],
        "data": [
            "pandas", "numpy", "scikit-learn", "tensorflow", "pytorch", "keras",
            "spark", "hadoop", "kafka", "airflow", "tableau", "power bi", "looker",
            "jupyter", "matplotlib", "seaborn", "plotly", "d3.js"
        ],
        "devops": [
            "ci/cd", "devops", "docker", "kubernetes", "terraform", "ansible",
            "puppet", "chef", "vagrant", "prometheus", "grafana", "elk", "datadog",
            "new relic", "splunk", "nagios", "zabbix"
        ],
        "testing": [
            "jest", "mocha", "jasmine", "karma", "cypress", "selenium", "puppeteer",
            "playwright", "junit", "pytest", "unittest", "rspec", "cucumber",
            "testng", "postman", "jmeter", "loadrunner"
        ],
        "tools": [
            "git", "github", "gitlab", "bitbucket", "jira", "confluence", "slack",
            "vscode", "intellij", "eclipse", "vim", "emacs", "postman", "figma",
            "sketch", "adobe xd", "photoshop", "illustrator"
        ]
    }
    
    found_skills = []
    seen = set()
    text_lower = text.lower()
    
    for category, skills_list in skills_db.items():
        for skill in skills_list:
            # Use word boundaries for accurate matching
            pattern = r'\b' + re.escape(skill) + r'\b'
            if re.search(pattern, text_lower) and skill not in seen:
                found_skills.append({
                    "name": skill,
                    "category": category
                })
                seen.add(skill)
    
    return found_skills


def categorize_job(job: Dict) -> List[str]:
    """Categorize job into industry/domain categories."""
    text = f"{job.get('title', '')} {job.get('description', '')} {job.get('company', '')}".lower()
    
    categories_map = {
        'Software Development': ['software', 'developer', 'engineer', 'programming', 'coding', 'full stack', 'fullstack'],
        'Frontend Development': ['frontend', 'front-end', 'ui developer', 'react developer', 'angular developer'],
        'Backend Development': ['backend', 'back-end', 'api developer', 'server', 'microservices'],
        'Data Science': ['data scientist', 'machine learning', 'ml engineer', 'ai', 'artificial intelligence', 'deep learning'],
        'Data Engineering': ['data engineer', 'etl', 'data pipeline', 'big data', 'spark', 'hadoop'],
        'DevOps': ['devops', 'devsecops', 'site reliability', 'sre', 'infrastructure', 'cloud engineer', 'platform engineer'],
        'Security': ['security', 'cybersecurity', 'infosec', 'penetration', 'security analyst', 'security engineer'],
        'Mobile Development': ['ios', 'android', 'mobile', 'react native', 'flutter', 'mobile developer'],
        'QA/Testing': ['qa', 'quality assurance', 'test', 'testing', 'quality engineer', 'sdet', 'automation engineer'],
        'Design': ['designer', 'ux', 'ui', 'user experience', 'user interface', 'product design', 'visual design'],
        'Product Management': ['product manager', 'product owner', 'pm', 'product lead', 'product strategist'],
        'Project Management': ['project manager', 'scrum master', 'agile coach', 'delivery manager'],
        'Marketing': ['marketing', 'seo', 'sem', 'content', 'growth', 'acquisition', 'digital marketing'],
        'Sales': ['sales', 'account executive', 'business development', 'bdr', 'sdr', 'sales engineer'],
        'Support': ['support', 'customer success', 'customer service', 'help desk', 'technical support'],
        'Management': ['manager', 'director', 'vp', 'head of', 'lead', 'chief', 'supervisor'],
        'Blockchain': ['blockchain', 'web3', 'crypto', 'defi', 'smart contract', 'solidity', 'ethereum']
    }
    
    job_categories = []
    for category, keywords in categories_map.items():
        if any(keyword in text for keyword in keywords):
            job_categories.append(category)
    
    return job_categories if job_categories else ['Other']


def normalize_company_name(name: Optional[str]) -> str:
    """Normalize company name for consistency."""
    if not name:
        return "Unknown"
    
    # Remove common suffixes
    suffixes = [
        r'\s+Inc\.?$', r'\s+LLC\.?$', r'\s+Ltd\.?$', r'\s+Corp\.?$',
        r'\s+Corporation$', r'\s+Company$', r'\s+Co\.?$', r'\s+GmbH$',
        r'\s+AG$', r'\s+SA$', r'\s+PLC$', r'\s+Pty\.?\s*Ltd\.?$'
    ]
    
    normalized = name.strip()
    for suffix in suffixes:
        normalized = re.sub(suffix, '', normalized, flags=re.IGNORECASE)
    
    # Standardize casing (but preserve acronyms)
    if not normalized.isupper():
        words = []
        for word in normalized.split():
            if word.isupper() and len(word) > 1:
                words.append(word)  # Keep acronyms
            else:
                words.append(word.capitalize())
        normalized = ' '.join(words)
    
    return normalized.strip()


def parse_location(location_str: Optional[str]) -> Dict:
    """Parse location string into structured format."""
    if not location_str:
        return {
            "type": "remote",
            "country": None,
            "city": None,
            "state": None,
            "formatted": "Remote"
        }
    
    location_lower = location_str.lower()
    
    # Check for remote
    if any(term in location_lower for term in ['remote', 'anywhere', 'worldwide', 'distributed']):
        return {
            "type": "remote",
            "country": None,
            "city": None,
            "state": None,
            "formatted": "Remote"
        }
    
    # Check for hybrid
    if 'hybrid' in location_lower:
        return {
            "type": "hybrid",
            "country": extract_country(location_str),
            "city": extract_city(location_str),
            "state": extract_state(location_str),
            "formatted": location_str.strip()
        }
    
    # Otherwise onsite
    return {
        "type": "onsite",
        "country": extract_country(location_str),
        "city": extract_city(location_str),
        "state": extract_state(location_str),
        "formatted": location_str.strip()
    }


def extract_country(location: str) -> Optional[str]:
    """Extract country from location string."""
    countries = {
        'usa': 'United States', 'us': 'United States', 'united states': 'United States', 'america': 'United States',
        'uk': 'United Kingdom', 'united kingdom': 'United Kingdom', 'england': 'United Kingdom', 'britain': 'United Kingdom',
        'canada': 'Canada', 'germany': 'Germany', 'france': 'France', 'spain': 'Spain',
        'italy': 'Italy', 'netherlands': 'Netherlands', 'poland': 'Poland', 'sweden': 'Sweden',
        'india': 'India', 'australia': 'Australia', 'singapore': 'Singapore', 'japan': 'Japan',
        'china': 'China', 'brazil': 'Brazil', 'mexico': 'Mexico', 'ireland': 'Ireland'
    }
    
    location_lower = location.lower()
    for key, value in countries.items():
        if key in location_lower:
            return value
    return None


def extract_city(location: str) -> Optional[str]:
    """Extract city from location string."""
    major_cities = [
        'New York', 'San Francisco', 'Los Angeles', 'Chicago', 'Boston', 'Seattle',
        'Austin', 'Denver', 'Portland', 'Miami', 'Atlanta', 'Dallas', 'Houston',
        'London', 'Paris', 'Berlin', 'Amsterdam', 'Barcelona', 'Madrid', 'Munich',
        'Tokyo', 'Singapore', 'Sydney', 'Toronto', 'Vancouver', 'Montreal',
        'Dublin', 'Edinburgh', 'Manchester', 'Stockholm', 'Copenhagen', 'Oslo'
    ]
    
    location_lower = location.lower()
    for city in major_cities:
        if city.lower() in location_lower:
            return city
    return None


def extract_state(location: str) -> Optional[str]:
    """Extract US state from location string."""
    states = {
        'california': 'CA', 'ca': 'CA', 'new york': 'NY', 'ny': 'NY',
        'texas': 'TX', 'tx': 'TX', 'florida': 'FL', 'fl': 'FL',
        'washington': 'WA', 'wa': 'WA', 'massachusetts': 'MA', 'ma': 'MA',
        'illinois': 'IL', 'il': 'IL', 'colorado': 'CO', 'co': 'CO',
        'oregon': 'OR', 'or': 'OR', 'georgia': 'GA', 'ga': 'GA',
        'virginia': 'VA', 'va': 'VA', 'pennsylvania': 'PA', 'pa': 'PA',
        'arizona': 'AZ', 'az': 'AZ', 'michigan': 'MI', 'mi': 'MI'
    }
    
    location_lower = location.lower()
    for key, value in states.items():
        # Use word boundaries to avoid false matches
        pattern = r'\b' + re.escape(key) + r'\b'
        if re.search(pattern, location_lower):
            return value
    return None


def enrich_job_data(job: Dict) -> Dict:
    """Enrich job data with extracted information."""
    enriched = job.copy()
    
    # Extract salary if present
    if job.get("salary"):
        salary_info = extract_salary(job["salary"])
        enriched.update(salary_info)
    
    # Normalize company name
    enriched["company"] = normalize_company_name(job.get("company"))
    
    # Parse location
    enriched["locationDetails"] = parse_location(job.get("location"))
    
    # Determine job type if not set
    if "jobType" not in enriched:
        enriched["jobType"] = enriched["locationDetails"]["type"]
    
    # Extract skills from description and tags
    text_for_skills = f"{job.get('description', '')} {' '.join(job.get('tags', []))}"
    enriched["skills"] = extract_skills(text_for_skills)
    
    # Determine experience level
    enriched["experienceLevel"] = determine_experience_level(
        job.get("title", ""),
        job.get("description", "")
    )
    
    # Categorize job
    enriched["categories"] = categorize_job(job)
    
    # Add enrichment timestamp
    enriched["enrichedAt"] = datetime.now().isoformat()
    
    return enriched


def calculate_relevance_score(job: Dict, preferences: Dict) -> int:
    """Calculate job relevance score based on user preferences."""
    score = 0
    weights = {
        "title_match": 30,
        "skill_match": 25,
        "salary_match": 20,
        "location_match": 15,
        "experience_match": 10
    }
    
    # Title match
    if preferences.get("desired_titles"):
        title_lower = job.get("title", "").lower()
        if any(title.lower() in title_lower for title in preferences["desired_titles"]):
            score += weights["title_match"]
    
    # Skill match
    if preferences.get("skills") and job.get("skills"):
        user_skills = set(s.lower() for s in preferences["skills"])
        job_skills = set(s["name"].lower() for s in job["skills"])
        if user_skills and job_skills:
            overlap = len(user_skills & job_skills)
            skill_score = (overlap / len(user_skills)) * weights["skill_match"]
            score += int(skill_score)
    
    # Salary match
    if preferences.get("min_salary") and job.get("salaryMin"):
        if job["salaryMin"] >= preferences["min_salary"]:
            score += weights["salary_match"]
        else:
            # Partial score based on how close it is
            ratio = job["salaryMin"] / preferences["min_salary"]
            score += int(weights["salary_match"] * ratio)
    
    # Location match
    if preferences.get("locations"):
        job_location = job.get("locationDetails", {})
        location_type = job_location.get("type", "")
        location_formatted = job_location.get("formatted", "").lower()
        
        for pref_loc in preferences["locations"]:
            pref_loc_lower = pref_loc.lower()
            if pref_loc_lower == location_type or pref_loc_lower in location_formatted:
                score += weights["location_match"]
                break
    
    # Experience match
    if preferences.get("experience_years"):
        # This would need more complex logic to extract required years from job
        # For now, simple level matching
        if preferences.get("experience_level") == job.get("experienceLevel"):
            score += weights["experience_match"]
    
    return min(100, score)  # Cap at 100