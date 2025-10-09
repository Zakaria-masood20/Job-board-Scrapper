# LinkedIn Post - Job Board Scraper Demo

## Post Content:

🚀 **Demo: Scraping 50+ Jobs from Multiple Platforms in 30 Seconds**

Built an Apify actor that integrates with n8n workflows to automate job searching across LinkedIn, RemoteOK, and Indeed - all triggered by a single API call.

🎥 Watch the demo (no audio - follow the on-screen flow):
• cURL command triggers the webhook
• n8n workflow orchestrates the process
• Apify actor scrapes with Playwright
• Clean CSV output in seconds

**✨ What It Does:**
• 🔍 Scrapes multiple job boards simultaneously
• 📊 Extracts salary, skills, and company data
• 🎯 Filters by your criteria (location, experience, salary)
• 📈 Handles dynamic JavaScript-rendered content
• 💾 Exports to CSV for easy analysis

**🛠 Technical Implementation:**
• Apify Actor with Playwright for dynamic scraping
• n8n for workflow automation and orchestration
• Python 3.13 for data processing
• Smart selectors for each platform

**📊 Performance:**
• ⏱️ 30-60 seconds execution
• 📍 50-500 jobs per run
• 💰 ~$0.01 per execution
• ✅ 95% success rate

This demo showcases the power of combining Apify's scraping capabilities with n8n's workflow automation.

Curious about workflow automation or web scraping? Drop your questions below! 👇

#Apify #n8n #WebScraping #Automation #Python #WorkflowAutomation #DataExtraction #TechDemo #DeveloperTools #NoCode

---

## Alternative Shorter Version:

🎯 **Demo: Job Scraping Automation with Apify + n8n**

Watch how one API call scrapes 50+ jobs from LinkedIn, Indeed & RemoteOK.

Silent demo shows:
✅ cURL → n8n workflow → Apify actor → CSV
⏱️ 52 jobs in 30 seconds
🛠️ Playwright handles dynamic content

Technical integration showcase - questions welcome!

#Apify #n8n #WebScraping #Automation #TechDemo

---

## No-Voice Video Flow (with on-screen text):

1. **Opening Screen (0-3 sec)**
   Text overlay: "Job Scraping Demo: Apify + n8n Integration"
   Subtitle: "50+ jobs in 30 seconds"

2. **Terminal - cURL Command (3-12 sec)**
   Text overlay: "Step 1: Trigger with API call"
   Show typing and executing:
   ```bash
   curl -X POST https://n8n.gosign.de/webhook/job-scraper \
     -H "Content-Type: application/json" \
     -d '{"startUrl": "https://remoteok.com", "searchKeywords": "React, TypeScript", "maxPages": 3}'
   ```
   Text overlay: "Searching for React + TypeScript jobs"

3. **n8n Workflow Dashboard (12-22 sec)**
   Text overlay: "Step 2: n8n Workflow Processing"
   - Highlight webhook node (green)
   - Show Apify node executing
   - Point to "Wait 30s" node
   - Show dataset retrieval
   Text overlay: "Orchestrating the scraping process"

4. **Apify Console - Logs (22-32 sec)**
   Text overlay: "Step 3: Apify Actor Running"
   - Show live logs scrolling
   - Highlight: "Found 52 jobs"
   - Show "Scraping completed successfully!"
   Text overlay: "Playwright scraping job boards"

5. **CSV Download & Open (32-42 sec)**
   Text overlay: "Step 4: Results Ready"
   - Show CSV download notification
   - Open in spreadsheet
   - Quick scroll through data
   - Highlight columns: Title, Company, Salary
   Text overlay: "52 jobs extracted with full details"

6. **Closing Screen (42-45 sec)**
   Text overlay: "Total time: 30 seconds"
   Subtitle: "Apify + n8n = Powerful Automation"
   Footer: "Questions? Comment below!"

---

## Hashtag Strategy:

Primary hashtags (high relevance):
#Automation #WebScraping #n8n #Apify #JobSearch

Secondary hashtags (broader reach):
#Python #DataEngineering #DeveloperTools #Productivity #OpenSource

Niche hashtags (targeted audience):
#NoCode #WorkflowAutomation #JobHunting #TechJobs #RemoteWork

---

## Tips for No-Voice Video:

1. **Use clear, bold text overlays** - Make sure text is readable on mobile
2. **Add progress indicators** - Show "Step 1 of 4" etc.
3. **Use arrows/highlights** - Point to important elements on screen
4. **Keep transitions smooth** - 0.5 sec transitions between scenes
5. **Add subtle background music** - If platform allows (optional)

---

## Best Posting Time:

- Tuesday-Thursday
- 8-10 AM or 5-6 PM (your timezone)
- When tech professionals are most active