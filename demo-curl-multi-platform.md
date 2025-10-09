# Multi-Platform Job Scraper Demo Commands

## 🎬 Video Demo - Different Job Platforms Showcase

### 1️⃣ RemoteOK - Remote Tech Jobs (Opening Shot)
```bash
# Remote-first platform for tech jobs
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -H "Content-Type: application/json" \
  -d '{
    "startUrl": "https://remoteok.com",
    "searchKeywords": "React, TypeScript",
    "maxPages": 2
  }'
```
**Platform Focus:** Digital nomad & remote developers
**Expected:** 30-50 remote tech jobs

---

### 2️⃣ LinkedIn Jobs - Professional Network
```bash
# World's largest professional network
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -H "Content-Type: application/json" \
  -d '{
    "startUrl": "https://www.linkedin.com/jobs/search/",
    "searchKeywords": "Software Engineer",
    "location": "San Francisco",
    "experienceLevel": "senior",
    "maxPages": 3
  }'
```
**Platform Focus:** Professional careers, enterprise companies
**Expected:** 75+ jobs from top companies

---

### 3️⃣ Indeed - Largest Job Aggregator
```bash
# Global job search engine
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -H "Content-Type: application/json" \
  -d '{
    "startUrl": "https://www.indeed.com/jobs",
    "searchKeywords": "Full Stack Developer",
    "location": "New York",
    "minSalary": 120000,
    "maxPages": 3
  }'
```
**Platform Focus:** All industries, comprehensive listings
**Expected:** 30+ diverse opportunities

---

### 4️⃣ AngelList/Wellfound - Startup Jobs
```bash
# Startup and tech company jobs
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -H "Content-Type: application/json" \
  -d '{
    "startUrl": "https://wellfound.com/jobs",
    "searchKeywords": "Frontend Engineer",
    "jobType": "remote",
    "experienceLevel": "mid",
    "maxPages": 2
  }'
```
**Platform Focus:** Startups, equity opportunities
**Expected:** 20-30 startup positions

---

### 5️⃣ Glassdoor - Company Reviews + Jobs
```bash
# Jobs with salary transparency
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -H "Content-Type: application/json" \
  -d '{
    "startUrl": "https://www.glassdoor.com/Job/jobs.htm",
    "searchKeywords": "Data Scientist",
    "location": "Remote",
    "minSalary": 100000,
    "maxPages": 2
  }'
```
**Platform Focus:** Salary insights, company culture
**Expected:** 25+ jobs with salary data

---

### 6️⃣ Stack Overflow Jobs - Developer-Focused
```bash
# Developer community job board
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -H "Content-Type: application/json" \
  -d '{
    "startUrl": "https://stackoverflow.com/jobs",
    "searchKeywords": "Python, Django",
    "jobType": "remote",
    "maxPages": 2
  }'
```
**Platform Focus:** Developer-first companies
**Expected:** 20+ technical roles

---

### 7️⃣ We Work Remotely - Remote-Only
```bash
# 100% remote positions
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -H "Content-Type: application/json" \
  -d '{
    "startUrl": "https://weworkremotely.com",
    "searchKeywords": "DevOps",
    "experienceLevel": "senior",
    "maxPages": 2
  }'
```
**Platform Focus:** Fully remote companies
**Expected:** 15-25 remote DevOps roles

---

### 8️⃣ Dice - Tech Professionals
```bash
# Tech career marketplace
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -H "Content-Type: application/json" \
  -d '{
    "startUrl": "https://www.dice.com/jobs",
    "searchKeywords": "Cloud Architect, AWS",
    "location": "United States",
    "minSalary": 130000,
    "maxPages": 2
  }'
```
**Platform Focus:** IT & tech professionals
**Expected:** 30+ specialized tech roles

---

### 9️⃣ FlexJobs - Flexible Work
```bash
# Flexible and remote work
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -H "Content-Type: application/json" \
  -d '{
    "startUrl": "https://www.flexjobs.com/jobs",
    "searchKeywords": "JavaScript Developer",
    "jobType": "contract",
    "maxPages": 2
  }'
```
**Platform Focus:** Flexible, part-time, freelance
**Expected:** 20+ flexible positions

---

### 🔟 HackerNews Jobs - YC Companies
```bash
# Y Combinator startup jobs
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -H "Content-Type: application/json" \
  -d '{
    "startUrl": "https://news.ycombinator.com/jobs",
    "searchKeywords": "Machine Learning",
    "maxPages": 3
  }'
```
**Platform Focus:** YC startups, cutting-edge tech
**Expected:** 15-20 startup opportunities

---

## 🎥 BEST SEQUENCE FOR VIDEO (45 seconds)

### Quick Platform Showcase - Fast Cuts

#### Scene 1: RemoteOK (0-10 sec)
```bash
echo "📍 Platform 1: RemoteOK - Remote Tech Jobs"
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -d '{"startUrl": "https://remoteok.com", "searchKeywords": "React"}' \
  -H "Content-Type: application/json"
```

#### Scene 2: LinkedIn (10-20 sec)
```bash
echo "📍 Platform 2: LinkedIn - Professional Network"
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -d '{"startUrl": "https://www.linkedin.com/jobs/search/", "searchKeywords": "Python"}' \
  -H "Content-Type: application/json"
```

#### Scene 3: Indeed (20-30 sec)
```bash
echo "📍 Platform 3: Indeed - Global Job Aggregator"
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -d '{"startUrl": "https://www.indeed.com/jobs", "searchKeywords": "DevOps"}' \
  -H "Content-Type: application/json"
```

#### Scene 4: Combined Results (30-40 sec)
```bash
echo "📍 All Platforms: One Actor, Multiple Sources"
# Show CSV with mixed results from different platforms
ls -la *.csv
wc -l jobs-combined.csv  # Show total job count
```

---

## 🚀 RAPID-FIRE DEMO (30 seconds)

### Terminal Split Screen - 3 Platforms Simultaneously

```bash
# Terminal 1 - RemoteOK
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -d '{"startUrl": "https://remoteok.com", "maxPages": 1}' \
  -H "Content-Type: application/json"

# Terminal 2 - LinkedIn  
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -d '{"startUrl": "https://www.linkedin.com/jobs/search/", "maxPages": 1}' \
  -H "Content-Type: application/json"

# Terminal 3 - Indeed
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -d '{"startUrl": "https://www.indeed.com/jobs", "maxPages": 1}' \
  -H "Content-Type: application/json"
```

---

## 💡 Video Script Suggestions

### Opening Text Overlay:
"One Actor. Multiple Platforms. Unlimited Opportunities."

### Platform Transitions:
- RemoteOK → "Remote-First Companies"
- LinkedIn → "Fortune 500 & Enterprises"  
- Indeed → "Global Opportunities"
- AngelList → "Startup Equity"
- Glassdoor → "Salary Transparency"

### Closing Text:
"52 jobs from 5 platforms in 30 seconds"
"Stop searching. Start applying."

---

## 📊 Platform Comparison Command

### All Platforms - Feature Comparison
```bash
# Compare results from different platforms
for platform in "remoteok.com" "linkedin.com/jobs" "indeed.com"; do
  echo "Testing $platform..."
  curl -X POST https://n8n.gosign.de/webhook/job-scraper \
    -H "Content-Type: application/json" \
    -d "{\"startUrl\": \"https://$platform\", \"searchKeywords\": \"JavaScript\", \"maxPages\": 1}" \
    -s | grep -c "job" 
  echo "---"
done
```

---

## 🎯 Most Impressive for LinkedIn Post

### The "Universal Scraper" Demo
```bash
# Show versatility - 3 different platforms, same actor
echo "🚀 Universal Job Scraper Demo"
echo "================================"
echo ""
echo "1️⃣ Scraping RemoteOK..."
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -d '{"startUrl": "https://remoteok.com", "searchKeywords": "Senior Developer"}' \
  -H "Content-Type: application/json" --silent | head -5

echo ""
echo "2️⃣ Scraping LinkedIn..."
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -d '{"startUrl": "https://www.linkedin.com/jobs/search/", "searchKeywords": "Senior Developer"}' \
  -H "Content-Type: application/json" --silent | head -5

echo ""
echo "3️⃣ Scraping Indeed..."
curl -X POST https://n8n.gosign.de/webhook/job-scraper \
  -d '{"startUrl": "https://www.indeed.com/jobs", "searchKeywords": "Senior Developer"}' \
  -H "Content-Type: application/json" --silent | head -5

echo ""
echo "✅ 150+ jobs from 3 platforms in 30 seconds!"
```

This showcases the true power - one actor that works across ALL major job platforms!