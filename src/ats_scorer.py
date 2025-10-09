"""ATS (Applicant Tracking System) scoring module for resume-job matching."""

import re
from typing import Dict, List, Set, Tuple
from difflib import SequenceMatcher
import json


class ATSScorer:
    """Calculate ATS compatibility scores between resumes and job descriptions."""
    
    def __init__(self):
        self.weights = {
            "keyword_match": 0.35,      # 35% - Most important for ATS
            "skills_match": 0.25,        # 25% - Technical skills alignment
            "experience_match": 0.20,    # 20% - Years and relevance
            "education_match": 0.10,     # 10% - Degree requirements
            "format_score": 0.10         # 10% - Resume format/structure
        }
    
    def calculate_score(self, resume_data: Dict, job_data: Dict) -> Dict:
        """Calculate comprehensive ATS score with detailed breakdown."""
        
        scores = {
            "keyword_match": self._score_keywords(resume_data, job_data),
            "skills_match": self._score_skills(resume_data, job_data),
            "experience_match": self._score_experience(resume_data, job_data),
            "education_match": self._score_education(resume_data, job_data),
            "format_score": self._score_format(resume_data)
        }
        
        # Calculate weighted total
        total_score = sum(scores[key] * self.weights[key] for key in scores)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(scores, resume_data, job_data)
        
        # Determine match level
        match_level = self._determine_match_level(total_score)
        
        return {
            "totalScore": round(total_score, 2),
            "scores": scores,
            "matchLevel": match_level,
            "recommendations": recommendations,
            "missingKeywords": self._find_missing_keywords(resume_data, job_data),
            "matchedKeywords": self._find_matched_keywords(resume_data, job_data),
            "applicationPriority": self._calculate_priority(total_score, job_data)
        }
    
    def _score_keywords(self, resume_data: Dict, job_data: Dict) -> float:
        """Score keyword matching between resume and job description."""
        
        # Extract keywords from job
        job_keywords = set(job_data.get("atsKeywords", []))
        if not job_keywords:
            # Extract from description if not pre-processed
            job_text = f"{job_data.get('title', '')} {job_data.get('description', '')}".lower()
            job_keywords = self._extract_keywords(job_text)
        
        # Extract keywords from resume
        resume_text = f"{resume_data.get('summary', '')} {resume_data.get('experience', '')} {resume_data.get('skills', '')}".lower()
        resume_keywords = self._extract_keywords(resume_text)
        
        if not job_keywords:
            return 50.0  # No keywords to match against
        
        # Calculate overlap
        matched = job_keywords.intersection(resume_keywords)
        match_rate = len(matched) / len(job_keywords) if job_keywords else 0
        
        # Bonus for exact phrase matches
        important_phrases = self._extract_important_phrases(job_data.get('description', ''))
        phrase_matches = sum(1 for phrase in important_phrases if phrase.lower() in resume_text)
        phrase_bonus = min(20, phrase_matches * 5)
        
        return min(100, match_rate * 80 + phrase_bonus)
    
    def _score_skills(self, resume_data: Dict, job_data: Dict) -> float:
        """Score technical skills alignment."""
        
        # Get required skills from job
        job_skills = set()
        if job_data.get('skills'):
            job_skills = {s['name'].lower() for s in job_data['skills']} if isinstance(job_data['skills'][0], dict) else set(s.lower() for s in job_data['skills'])
        
        # Get skills from resume
        resume_skills = set()
        if resume_data.get('skills'):
            if isinstance(resume_data['skills'], str):
                resume_skills = {s.strip().lower() for s in resume_data['skills'].split(',')}
            elif isinstance(resume_data['skills'], list):
                resume_skills = {s.lower() for s in resume_data['skills']}
        
        if not job_skills:
            return 70.0  # No specific skills required
        
        # Direct matches
        direct_matches = job_skills.intersection(resume_skills)
        direct_score = (len(direct_matches) / len(job_skills)) * 70 if job_skills else 0
        
        # Similar skills (using similarity matching)
        similar_score = 0
        unmatched_job_skills = job_skills - direct_matches
        for job_skill in unmatched_job_skills:
            for resume_skill in resume_skills:
                similarity = SequenceMatcher(None, job_skill, resume_skill).ratio()
                if similarity > 0.8:  # 80% similar
                    similar_score += 10
                    break
        
        return min(100, direct_score + min(30, similar_score))
    
    def _score_experience(self, resume_data: Dict, job_data: Dict) -> float:
        """Score experience alignment."""
        
        score = 50.0  # Base score
        
        # Years of experience
        required_years = job_data.get('requiredExperienceYears') or job_data.get('applicationMetadata', {}).get('requiredExperienceYears')
        resume_years = resume_data.get('yearsOfExperience', 0)
        
        if required_years:
            if resume_years >= required_years:
                score += 30
            elif resume_years >= required_years * 0.8:  # Within 80% of requirement
                score += 20
            elif resume_years >= required_years * 0.6:  # Within 60%
                score += 10
            else:
                score -= 10
        
        # Experience level match
        job_level = job_data.get('experienceLevel', '').lower()
        resume_level = resume_data.get('experienceLevel', '').lower()
        
        if job_level and resume_level:
            if job_level == resume_level:
                score += 20
            elif self._are_levels_compatible(resume_level, job_level):
                score += 10
        
        # Industry/domain relevance
        job_categories = job_data.get('categories', [])
        resume_industries = resume_data.get('industries', []) or resume_data.get('domains', [])
        
        if job_categories and resume_industries:
            overlap = len(set(job_categories) & set(resume_industries))
            if overlap > 0:
                score += min(20, overlap * 10)
        
        return min(100, max(0, score))
    
    def _score_education(self, resume_data: Dict, job_data: Dict) -> float:
        """Score education requirements matching."""
        
        edu_req = job_data.get('educationRequirements') or job_data.get('applicationMetadata', {}).get('educationRequirements', {})
        
        if not edu_req or not edu_req.get('required'):
            return 90.0  # Education not strictly required
        
        resume_education = resume_data.get('education', {})
        if not resume_education:
            return 0.0  # No education info provided
        
        score = 0.0
        
        # Degree level matching
        required_level = edu_req.get('level', '').lower()
        resume_level = resume_education.get('level', '').lower()
        
        degree_hierarchy = {
            'high school': 1,
            'associate': 2,
            'bachelors': 3,
            'masters': 4,
            'doctorate': 5,
            'phd': 5
        }
        
        if required_level and resume_level:
            req_rank = degree_hierarchy.get(required_level, 0)
            resume_rank = degree_hierarchy.get(resume_level, 0)
            
            if resume_rank >= req_rank:
                score += 60
            elif resume_rank == req_rank - 1:
                score += 40  # One level below
            else:
                score += 20
        
        # Field of study matching
        required_fields = edu_req.get('field', [])
        resume_field = resume_education.get('field', '').lower()
        
        if required_fields and resume_field:
            if any(field.lower() in resume_field or resume_field in field.lower() for field in required_fields):
                score += 40
            else:
                # Check for related fields
                if self._are_fields_related(resume_field, required_fields):
                    score += 20
        elif not required_fields:
            score += 40  # No specific field required
        
        return min(100, score)
    
    def _score_format(self, resume_data: Dict) -> float:
        """Score resume format and ATS-friendliness."""
        
        score = 100.0  # Start with perfect score
        
        # Check for ATS-friendly format indicators
        if resume_data.get('format', '').lower() in ['pdf', 'docx', 'txt']:
            score -= 0
        else:
            score -= 20  # Unknown or unfriendly format
        
        # Check for presence of key sections
        required_sections = ['experience', 'skills', 'education']
        for section in required_sections:
            if not resume_data.get(section):
                score -= 10
        
        # Check for contact information
        if not resume_data.get('email') or not resume_data.get('phone'):
            score -= 15
        
        # Check for problematic elements (that might be in metadata)
        if resume_data.get('hasImages'):
            score -= 10  # Images can confuse ATS
        if resume_data.get('hasTable'):
            score -= 5   # Tables might not parse correctly
        if resume_data.get('hasColumns'):
            score -= 5   # Multi-column layouts can be problematic
        
        return max(0, score)
    
    def _extract_keywords(self, text: str) -> Set[str]:
        """Extract important keywords from text."""
        
        # Remove common words
        stop_words = {'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'as', 'by', 'from', 'a', 'an', 'is', 'are', 'was', 'were', 'been', 'be', 'have', 'has', 'had', 'will', 'would', 'should', 'could', 'may', 'might'}
        
        # Extract words (alphanumeric + some special chars like +, #, .)
        words = re.findall(r'\b[\w+#.]+\b', text.lower())
        
        # Filter out stop words and very short words
        keywords = {w for w in words if w not in stop_words and len(w) > 2}
        
        # Add important technical terms that might have special characters
        tech_terms = re.findall(r'[cC]\+\+|[cC]#|\.NET|Node\.js|React\.js|Vue\.js', text)
        keywords.update(term.lower() for term in tech_terms)
        
        return keywords
    
    def _extract_important_phrases(self, text: str) -> List[str]:
        """Extract important multi-word phrases."""
        
        phrases = []
        
        # Common important phrases in job descriptions
        phrase_patterns = [
            r'machine learning',
            r'artificial intelligence',
            r'data science',
            r'full stack',
            r'project management',
            r'agile methodology',
            r'cloud computing',
            r'version control',
            r'continuous integration',
            r'test driven development',
            r'object oriented',
            r'cross functional',
            r'problem solving',
            r'communication skills'
        ]
        
        for pattern in phrase_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                phrases.append(pattern)
        
        return phrases
    
    def _find_missing_keywords(self, resume_data: Dict, job_data: Dict) -> List[str]:
        """Find important keywords missing from resume."""
        
        job_keywords = set(job_data.get("atsKeywords", []))
        if not job_keywords:
            job_text = f"{job_data.get('title', '')} {job_data.get('description', '')}".lower()
            job_keywords = self._extract_keywords(job_text)
        
        resume_text = f"{resume_data.get('summary', '')} {resume_data.get('experience', '')} {resume_data.get('skills', '')}".lower()
        resume_keywords = self._extract_keywords(resume_text)
        
        missing = list(job_keywords - resume_keywords)[:10]  # Top 10 missing keywords
        
        # Prioritize by importance (skills, tools, certifications)
        skill_patterns = ['python', 'java', 'javascript', 'react', 'node', 'sql', 'aws', 'docker', 'kubernetes']
        missing.sort(key=lambda x: (x not in skill_patterns, x))
        
        return missing
    
    def _find_matched_keywords(self, resume_data: Dict, job_data: Dict) -> List[str]:
        """Find keywords that match between resume and job."""
        
        job_keywords = set(job_data.get("atsKeywords", []))
        if not job_keywords:
            job_text = f"{job_data.get('title', '')} {job_data.get('description', '')}".lower()
            job_keywords = self._extract_keywords(job_text)
        
        resume_text = f"{resume_data.get('summary', '')} {resume_data.get('experience', '')} {resume_data.get('skills', '')}".lower()
        resume_keywords = self._extract_keywords(resume_text)
        
        matched = list(job_keywords & resume_keywords)[:15]  # Top 15 matched keywords
        return matched
    
    def _are_levels_compatible(self, resume_level: str, job_level: str) -> bool:
        """Check if experience levels are compatible."""
        
        compatibility_map = {
            'entry': ['entry', 'junior'],
            'junior': ['entry', 'junior', 'mid'],
            'mid': ['junior', 'mid', 'senior'],
            'senior': ['mid', 'senior', 'lead'],
            'lead': ['senior', 'lead', 'principal'],
            'principal': ['senior', 'lead', 'principal'],
            'executive': ['lead', 'principal', 'executive']
        }
        
        return job_level in compatibility_map.get(resume_level, [])
    
    def _are_fields_related(self, resume_field: str, required_fields: List[str]) -> bool:
        """Check if fields of study are related."""
        
        related_fields = {
            'computer science': ['software engineering', 'information technology', 'computer engineering', 'data science'],
            'data science': ['computer science', 'statistics', 'mathematics', 'analytics'],
            'engineering': ['computer engineering', 'electrical engineering', 'mechanical engineering'],
            'business': ['management', 'finance', 'marketing', 'economics'],
            'mathematics': ['statistics', 'data science', 'physics']
        }
        
        for req_field in required_fields:
            req_field_lower = req_field.lower()
            if req_field_lower in related_fields:
                if resume_field in related_fields[req_field_lower]:
                    return True
            # Check reverse relationship
            if resume_field in related_fields:
                if req_field_lower in related_fields[resume_field]:
                    return True
        
        return False
    
    def _determine_match_level(self, score: float) -> str:
        """Determine match level based on score."""
        
        if score >= 85:
            return "excellent"
        elif score >= 70:
            return "good"
        elif score >= 55:
            return "fair"
        elif score >= 40:
            return "poor"
        else:
            return "very_poor"
    
    def _calculate_priority(self, score: float, job_data: Dict) -> str:
        """Calculate application priority based on score and job factors."""
        
        # Base priority on score
        if score >= 80:
            priority = "high"
        elif score >= 60:
            priority = "medium"
        else:
            priority = "low"
        
        # Adjust based on job factors
        if job_data.get('applicationType') == 'linkedin_easy_apply':
            # Easy apply - bump up priority
            if priority == "medium":
                priority = "high"
            elif priority == "low":
                priority = "medium"
        
        if job_data.get('applicationMetadata', {}).get('applicationDifficulty') == 'hard':
            # Difficult application - lower priority unless excellent match
            if priority == "medium" and score < 75:
                priority = "low"
        
        # Recent posting bonus
        if job_data.get('postedDate'):
            from datetime import datetime, timedelta
            try:
                from dateutil import parser
                posted = parser.parse(job_data['postedDate'])
                if posted.replace(tzinfo=None) > datetime.now() - timedelta(days=3):
                    # Very recent posting - increase priority
                    if priority == "medium":
                        priority = "high"
            except:
                pass
        
        return priority
    
    def _generate_recommendations(self, scores: Dict, resume_data: Dict, job_data: Dict) -> List[str]:
        """Generate actionable recommendations to improve ATS score."""
        
        recommendations = []
        
        # Keyword recommendations
        if scores['keyword_match'] < 70:
            missing = self._find_missing_keywords(resume_data, job_data)[:5]
            if missing:
                recommendations.append(f"Add these keywords to your resume: {', '.join(missing)}")
        
        # Skills recommendations
        if scores['skills_match'] < 70:
            job_skills = job_data.get('skills', [])
            if job_skills:
                needed_skills = []
                if isinstance(job_skills[0], dict):
                    needed_skills = [s['name'] for s in job_skills[:3]]
                else:
                    needed_skills = job_skills[:3]
                recommendations.append(f"Highlight these skills: {', '.join(needed_skills)}")
        
        # Experience recommendations
        if scores['experience_match'] < 60:
            recommendations.append("Emphasize relevant experience and quantify achievements")
            if job_data.get('requiredExperienceYears'):
                recommendations.append(f"Clearly show {job_data['requiredExperienceYears']}+ years of relevant experience")
        
        # Education recommendations
        if scores['education_match'] < 50:
            edu_req = job_data.get('educationRequirements', {})
            if edu_req.get('required'):
                recommendations.append(f"Ensure your {edu_req.get('level', 'degree')} is prominently displayed")
        
        # Format recommendations
        if scores['format_score'] < 80:
            recommendations.append("Use a simple, ATS-friendly resume format (avoid images, tables, and complex layouts)")
        
        # General recommendations
        if not resume_data.get('summary'):
            recommendations.append("Add a professional summary that includes key job requirements")
        
        return recommendations


def calculate_batch_ats_scores(resume_data: Dict, jobs: List[Dict]) -> List[Dict]:
    """Calculate ATS scores for multiple jobs with one resume."""
    
    scorer = ATSScorer()
    results = []
    
    for job in jobs:
        score_data = scorer.calculate_score(resume_data, job)
        
        # Add job identification
        result = {
            "jobId": job.get("jobId"),
            "jobTitle": job.get("title"),
            "company": job.get("company"),
            "atsScore": score_data["totalScore"],
            "matchLevel": score_data["matchLevel"],
            "applicationPriority": score_data["applicationPriority"],
            "scoreBreakdown": score_data["scores"],
            "recommendations": score_data["recommendations"][:3],  # Top 3 recommendations
            "missingKeywords": score_data["missingKeywords"][:5],  # Top 5 missing
            "matchedKeywords": score_data["matchedKeywords"][:5]   # Top 5 matched
        }
        
        results.append(result)
    
    # Sort by ATS score
    results.sort(key=lambda x: x["atsScore"], reverse=True)
    
    return results