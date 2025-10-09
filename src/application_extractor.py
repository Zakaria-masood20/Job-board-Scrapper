"""Application details extraction module for job postings."""

import re
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse, parse_qs
from bs4 import BeautifulSoup
from playwright.async_api import Page


def detect_ats_system(url: str, html_content: str = "") -> str:
    """Detect which ATS system is being used."""
    url_lower = url.lower()
    content_lower = html_content.lower() if html_content else ""
    
    ats_patterns = {
        "workday": ["workday.com", "myworkdayjobs.com", "workday"],
        "greenhouse": ["greenhouse.io", "boards.greenhouse", "greenhouse"],
        "lever": ["lever.co", "jobs.lever.co", "lever"],
        "taleo": ["taleo.net", "taleo", "oracle.taleo"],
        "icims": ["icims.com", "icims"],
        "bamboohr": ["bamboohr.com", "bamboo"],
        "ashbyhq": ["ashbyhq.com", "ashby"],
        "smartrecruiters": ["smartrecruiters.com", "smartrecruiters"],
        "jobvite": ["jobvite.com", "jobvite"],
        "ultipro": ["ultipro.com", "ukg.com"],
        "successfactors": ["successfactors", "sap.com"],
        "linkedin": ["linkedin.com/jobs", "linkedin.com"],
        "indeed": ["indeed.com"],
        "angellist": ["angel.co", "wellfound.com"],
        "triplebyte": ["triplebyte.com"],
        "hired": ["hired.com"]
    }
    
    for ats_name, patterns in ats_patterns.items():
        if any(pattern in url_lower or pattern in content_lower for pattern in patterns):
            return ats_name
    
    return "unknown"


def extract_application_type(job_card: BeautifulSoup, platform: str) -> str:
    """Determine the application type from job posting."""
    
    if platform == "linkedin":
        # Check for Easy Apply button
        if job_card.find(class_=re.compile("easy-apply", re.I)):
            return "linkedin_easy_apply"
        elif job_card.find(text=re.compile("easy apply", re.I)):
            return "linkedin_easy_apply"
    
    # Check for external application indicators
    external_indicators = ["apply on company website", "external", "apply now", "view on"]
    card_text = job_card.get_text().lower() if job_card else ""
    
    for indicator in external_indicators:
        if indicator in card_text:
            return "external_redirect"
    
    # Check for email applications
    if re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', card_text):
        return "email"
    
    return "external_redirect"  # Default


def extract_application_url(job_card: BeautifulSoup, job_url: str, platform: str) -> Optional[str]:
    """Extract the actual application URL."""
    
    # Look for apply buttons/links
    apply_selectors = [
        'a[href*="apply"]',
        'a[href*="application"]',
        'button[onclick*="apply"]',
        'a.apply-button',
        '.apply-link',
        'a[class*="apply"]',
        'a[data-automation="job-apply"]'
    ]
    
    for selector in apply_selectors:
        apply_elem = job_card.select_one(selector)
        if apply_elem and apply_elem.get('href'):
            return apply_elem['href']
    
    # For LinkedIn, the job URL often is the application URL
    if platform == "linkedin":
        return job_url
    
    # Default to job URL
    return job_url


def extract_application_requirements(job_description: str) -> Dict:
    """Extract application requirements from job description."""
    
    requirements = {
        "resume": True,  # Almost always required
        "coverLetter": False,
        "portfolio": False,
        "references": False,
        "transcripts": False,
        "writingSamples": False,
        "certifications": False,
        "backgroundCheck": False,
        "assessments": False,
        "videoInterview": False,
        "customQuestions": []
    }
    
    description_lower = job_description.lower() if job_description else ""
    
    # Check for specific requirements
    if any(term in description_lower for term in ["cover letter", "covering letter"]):
        requirements["coverLetter"] = True
    
    if any(term in description_lower for term in ["portfolio", "work samples", "github"]):
        requirements["portfolio"] = True
    
    if "references" in description_lower:
        requirements["references"] = True
    
    if any(term in description_lower for term in ["transcript", "gpa", "academic record"]):
        requirements["transcripts"] = True
    
    if any(term in description_lower for term in ["writing sample", "writing example"]):
        requirements["writingSamples"] = True
    
    if any(term in description_lower for term in ["certification", "certified", "license"]):
        requirements["certifications"] = True
    
    if any(term in description_lower for term in ["background check", "security clearance"]):
        requirements["backgroundCheck"] = True
    
    if any(term in description_lower for term in ["assessment", "test", "evaluation"]):
        requirements["assessments"] = True
    
    if any(term in description_lower for term in ["video interview", "hirevue", "one-way interview"]):
        requirements["videoInterview"] = True
    
    # Extract custom questions if mentioned
    question_patterns = [
        r"please\s+answer\s+the\s+following",
        r"in\s+your\s+application\s+please",
        r"tell\s+us\s+about",
        r"why\s+do\s+you\s+want",
        r"what\s+makes\s+you"
    ]
    
    for pattern in question_patterns:
        if re.search(pattern, description_lower):
            # Try to extract the actual questions
            lines = job_description.split('\n')
            for i, line in enumerate(lines):
                if '?' in line and len(line) > 20:  # Likely a question
                    requirements["customQuestions"].append(line.strip())
    
    return requirements


def extract_deadline(job_description: str, posted_date: str = None) -> Optional[str]:
    """Extract application deadline from job description."""
    
    if not job_description:
        return None
    
    # Common deadline patterns
    deadline_patterns = [
        r'deadline[:\s]+([A-Za-z]+ \d+,? \d{4})',
        r'apply by[:\s]+([A-Za-z]+ \d+,? \d{4})',
        r'closing date[:\s]+([A-Za-z]+ \d+,? \d{4})',
        r'applications? close[:\s]+([A-Za-z]+ \d+,? \d{4})',
        r'until[:\s]+([A-Za-z]+ \d+,? \d{4})',
        r'by[:\s]+([A-Za-z]+ \d+,? \d{4})'
    ]
    
    for pattern in deadline_patterns:
        match = re.search(pattern, job_description, re.IGNORECASE)
        if match:
            return match.group(1)
    
    # If no explicit deadline, estimate based on posting date
    # Most jobs close within 30 days
    if posted_date:
        from datetime import datetime, timedelta
        try:
            from dateutil import parser
            posted = parser.parse(posted_date)
            deadline = posted + timedelta(days=30)
            return deadline.strftime("%Y-%m-%d")
        except:
            pass
    
    return None


def extract_required_experience_years(job_description: str) -> Optional[int]:
    """Extract minimum years of experience required."""
    
    if not job_description:
        return None
    
    # Patterns for years of experience
    patterns = [
        r'(\d+)\+?\s*years?\s*(?:of\s*)?experience',
        r'(\d+)\+?\s*years?\s*(?:of\s*)?professional',
        r'(\d+)\+?\s*yrs?\s*(?:of\s*)?experience',
        r'minimum\s*(?:of\s*)?(\d+)\s*years?',
        r'at\s*least\s*(\d+)\s*years?',
        r'(\d+)\s*to\s*\d+\s*years?'  # Take the lower bound
    ]
    
    for pattern in patterns:
        match = re.search(pattern, job_description.lower())
        if match:
            return int(match.group(1))
    
    return None


def extract_education_requirements(job_description: str) -> Dict:
    """Extract education requirements from job description."""
    
    requirements = {
        "level": None,
        "field": [],
        "required": False
    }
    
    if not job_description:
        return requirements
    
    description_lower = job_description.lower()
    
    # Education levels
    if any(term in description_lower for term in ["phd", "doctorate", "doctoral"]):
        requirements["level"] = "doctorate"
        requirements["required"] = True
    elif any(term in description_lower for term in ["master", "ms ", "msc", "ma ", "mba"]):
        requirements["level"] = "masters"
        requirements["required"] = True
    elif any(term in description_lower for term in ["bachelor", "bs ", "ba ", "bsc", "undergraduate"]):
        requirements["level"] = "bachelors"
        requirements["required"] = True
    elif any(term in description_lower for term in ["associate", "diploma"]):
        requirements["level"] = "associate"
        requirements["required"] = True
    
    # Common fields of study
    fields = {
        "computer science": ["computer science", "cs ", "computing"],
        "engineering": ["engineering", "engineer"],
        "mathematics": ["mathematics", "math ", "statistics"],
        "physics": ["physics"],
        "business": ["business", "mba", "management", "finance", "accounting"],
        "data science": ["data science", "analytics", "data analytics"],
        "information technology": ["information technology", "it ", "information systems"]
    }
    
    for field_name, keywords in fields.items():
        if any(kw in description_lower for kw in keywords):
            requirements["field"].append(field_name)
    
    # Check if education is preferred vs required
    if "preferred" in description_lower and "education" in description_lower:
        requirements["required"] = False
    
    return requirements


def calculate_ats_keywords(job_description: str, job_title: str) -> List[str]:
    """Extract ATS-critical keywords from job posting."""
    
    keywords = []
    text = f"{job_title} {job_description}".lower()
    
    # Technical skills and tools (high priority)
    tech_keywords = re.findall(r'\b(?:python|java|javascript|typescript|react|angular|vue|node\.?js|sql|aws|azure|gcp|docker|kubernetes|git|agile|scrum)\b', text)
    keywords.extend(tech_keywords)
    
    # Action verbs and competencies
    competency_keywords = re.findall(r'\b(?:manage|develop|design|implement|analyze|optimize|collaborate|lead|coordinate|deliver)\b', text)
    keywords.extend(competency_keywords)
    
    # Industry-specific terms
    industry_terms = re.findall(r'\b(?:saas|b2b|b2c|roi|kpi|api|rest|graphql|microservices|ci\/cd|devops|machine learning|ai|blockchain)\b', text)
    keywords.extend(industry_terms)
    
    # Remove duplicates and return top keywords
    seen = set()
    unique_keywords = []
    for kw in keywords:
        if kw not in seen:
            seen.add(kw)
            unique_keywords.append(kw)
    
    return unique_keywords[:20]  # Top 20 keywords


async def extract_application_form_fields(page: Page, application_url: str) -> List[Dict]:
    """Extract form fields from application page (if accessible)."""
    
    try:
        # Navigate to application page
        await page.goto(application_url, wait_until='domcontentloaded', timeout=10000)
        await page.wait_for_timeout(2000)
        
        # Find form inputs
        form_fields = await page.evaluate('''() => {
            const fields = [];
            const inputs = document.querySelectorAll('input, textarea, select');
            
            inputs.forEach(input => {
                if (input.type !== 'hidden' && input.type !== 'submit') {
                    fields.push({
                        name: input.name || input.id || '',
                        type: input.type || 'text',
                        required: input.required || input.hasAttribute('required'),
                        label: input.placeholder || input.getAttribute('aria-label') || '',
                        options: input.tagName === 'SELECT' ? 
                            Array.from(input.options).map(opt => opt.text) : []
                    });
                }
            });
            
            return fields;
        }''')
        
        return form_fields
    except Exception as e:
        # Can't access the form directly, return common fields
        return [
            {"name": "first_name", "type": "text", "required": True},
            {"name": "last_name", "type": "text", "required": True},
            {"name": "email", "type": "email", "required": True},
            {"name": "phone", "type": "tel", "required": False},
            {"name": "resume", "type": "file", "required": True},
            {"name": "cover_letter", "type": "file", "required": False}
        ]


def extract_salary_negotiable(job_description: str) -> bool:
    """Check if salary is negotiable."""
    
    if not job_description:
        return False
    
    negotiable_terms = [
        "negotiable", "competitive", "commensurate", "based on experience",
        "doe", "depends on experience", "flexible", "open to discussion"
    ]
    
    description_lower = job_description.lower()
    return any(term in description_lower for term in negotiable_terms)


def extract_visa_sponsorship(job_description: str) -> Optional[bool]:
    """Check if visa sponsorship is available."""
    
    if not job_description:
        return None
    
    description_lower = job_description.lower()
    
    # Positive indicators
    if any(term in description_lower for term in ["visa sponsorship available", "will sponsor", "h1b sponsor"]):
        return True
    
    # Negative indicators
    if any(term in description_lower for term in ["no visa sponsorship", "not sponsor", "citizen", "authorized to work"]):
        return False
    
    return None  # Unknown


def extract_remote_flexibility(job_description: str, location: str) -> Dict:
    """Extract remote work flexibility details."""
    
    flexibility = {
        "type": "unknown",
        "percentage": None,
        "timezone_requirement": None,
        "travel_requirement": None
    }
    
    text = f"{job_description} {location}".lower() if job_description else location.lower() if location else ""
    
    # Determine work type
    if any(term in text for term in ["100% remote", "fully remote", "remote only", "remote-first"]):
        flexibility["type"] = "fully_remote"
        flexibility["percentage"] = 100
    elif any(term in text for term in ["hybrid", "flexible", "remote/office"]):
        flexibility["type"] = "hybrid"
        # Try to extract percentage
        percent_match = re.search(r'(\d+)%?\s*remote', text)
        if percent_match:
            flexibility["percentage"] = int(percent_match.group(1))
    elif any(term in text for term in ["on-site", "onsite", "in-office", "office-based"]):
        flexibility["type"] = "onsite"
        flexibility["percentage"] = 0
    
    # Check timezone requirements
    tz_patterns = [
        r'(\w+)\s*time\s*zone',
        r'(\w+)\s*timezone',
        r'must be in\s*(\w+)',
        r'(\w+)\s*hours'
    ]
    
    for pattern in tz_patterns:
        match = re.search(pattern, text)
        if match:
            flexibility["timezone_requirement"] = match.group(1)
            break
    
    # Check travel requirements
    travel_match = re.search(r'(\d+)%?\s*travel', text)
    if travel_match:
        flexibility["travel_requirement"] = f"{travel_match.group(1)}%"
    
    return flexibility


def create_application_metadata(job: Dict, platform: str) -> Dict:
    """Create comprehensive application metadata for a job."""
    
    description = job.get("description", "")
    
    metadata = {
        "applicationUrl": extract_application_url(
            BeautifulSoup(description, 'html.parser') if description else None,
            job.get("url", ""),
            platform
        ),
        "applicationType": extract_application_type(
            BeautifulSoup(description, 'html.parser') if description else None,
            platform
        ),
        "atsSystem": detect_ats_system(job.get("url", ""), description),
        "applicationRequirements": extract_application_requirements(description),
        "deadline": extract_deadline(description, job.get("postedDate")),
        "requiredExperienceYears": extract_required_experience_years(description),
        "educationRequirements": extract_education_requirements(description),
        "atsKeywords": calculate_ats_keywords(description, job.get("title", "")),
        "salaryNegotiable": extract_salary_negotiable(description),
        "visaSponsorship": extract_visa_sponsorship(description),
        "remoteFlexibility": extract_remote_flexibility(description, job.get("location", "")),
        "applicationDifficulty": "medium",  # Will be calculated based on requirements
        "estimatedApplicationTime": 15  # Minutes, will be calculated
    }
    
    # Calculate application difficulty
    difficulty_score = 0
    reqs = metadata["applicationRequirements"]
    
    if reqs["coverLetter"]:
        difficulty_score += 2
    if reqs["portfolio"]:
        difficulty_score += 2
    if reqs["assessments"]:
        difficulty_score += 3
    if reqs["videoInterview"]:
        difficulty_score += 3
    if len(reqs["customQuestions"]) > 0:
        difficulty_score += len(reqs["customQuestions"])
    if metadata["requiredExperienceYears"] and metadata["requiredExperienceYears"] > 5:
        difficulty_score += 2
    
    if difficulty_score <= 3:
        metadata["applicationDifficulty"] = "easy"
        metadata["estimatedApplicationTime"] = 10
    elif difficulty_score <= 7:
        metadata["applicationDifficulty"] = "medium"
        metadata["estimatedApplicationTime"] = 20
    else:
        metadata["applicationDifficulty"] = "hard"
        metadata["estimatedApplicationTime"] = 45
    
    return metadata