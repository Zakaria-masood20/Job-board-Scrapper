# n8n AI Workflow Builder Prompt

## Workflow Title: Automated Job Application System with ATS Matching

## Objective
Create a comprehensive n8n workflow that:
1. Accepts user resume and job search criteria
2. Triggers Apify job scraper to find matching jobs
3. Analyzes resume against each job using ATS scoring
4. Automatically applies to high-scoring matches
5. Tracks application status and sends notifications

## Workflow Architecture

### Phase 1: Input & Job Discovery

#### Node 1: Webhook Trigger
**Purpose**: Accept user input including resume and preferences
**Configuration**:
```json
{
  "path": "/job-application-bot",
  "method": "POST",
  "responseMode": "lastNode",
  "expectedInput": {
    "resume": "base64_encoded_pdf_or_docx",
    "resumeUrl": "alternative_to_base64",
    "searchCriteria": {
      "keywords": "Python Developer, Backend Engineer",
      "location": "Remote",
      "minSalary": 80000,
      "maxSalary": 150000,
      "experienceLevel": "senior",
      "jobTypes": ["remote", "hybrid"]
    },
    "applicationSettings": {
      "autoApplyThreshold": 75,
      "maxApplicationsPerDay": 10,
      "coverLetterTemplate": "optional_template",
      "linkedinEmail": "user@email.com",
      "linkedinPassword": "encrypted_password"
    }
  }
}
```

#### Node 2: Resume Parser (Code Node)
**Purpose**: Extract structured data from resume
**Code**:
```javascript
// Parse resume from base64 or URL
const resumeData = {};

if (items[0].json.resume) {
  // Decode base64 resume
  const buffer = Buffer.from(items[0].json.resume, 'base64');
  
  // Use pdf-parse or mammoth for parsing
  // This is pseudo-code - actual implementation would use proper libraries
  resumeData.text = await parseDocument(buffer);
} else if (items[0].json.resumeUrl) {
  // Download and parse from URL
  const response = await $http.get(items[0].json.resumeUrl);
  resumeData.text = await parseDocument(response.data);
}

// Extract key information
resumeData.skills = extractSkills(resumeData.text);
resumeData.experience = extractExperience(resumeData.text);
resumeData.education = extractEducation(resumeData.text);
resumeData.summary = extractSummary(resumeData.text);
resumeData.yearsOfExperience = calculateYearsOfExperience(resumeData.experience);

return [{
  json: {
    ...items[0].json,
    parsedResume: resumeData
  }
}];

function extractSkills(text) {
  // Extract skills using regex patterns
  const skillPatterns = /(?:Skills|Technologies|Expertise):?\s*([^\n]+)/gi;
  const matches = text.match(skillPatterns);
  return matches ? matches.join(', ').split(',').map(s => s.trim()) : [];
}

function extractExperience(text) {
  // Extract work experience sections
  const expPattern = /(?:Experience|Work History|Employment):?\s*([\s\S]+?)(?:Education|Skills|Projects|$)/i;
  const match = text.match(expPattern);
  return match ? match[1].trim() : '';
}

function extractEducation(text) {
  // Extract education information
  const eduPattern = /(?:Education|Academic|Degree):?\s*([\s\S]+?)(?:Skills|Experience|Projects|$)/i;
  const match = text.match(eduPattern);
  if (match) {
    const eduText = match[1];
    // Parse degree level
    if (/(?:PhD|Doctorate|Doctoral)/i.test(eduText)) return { level: 'doctorate', text: eduText };
    if (/(?:Master|MS|MA|MBA|M\.S\.|M\.A\.)/i.test(eduText)) return { level: 'masters', text: eduText };
    if (/(?:Bachelor|BS|BA|B\.S\.|B\.A\.)/i.test(eduText)) return { level: 'bachelors', text: eduText };
  }
  return { level: 'unknown', text: '' };
}

function calculateYearsOfExperience(experienceText) {
  // Calculate total years from date ranges in experience
  const dateRanges = experienceText.match(/(\d{4})\s*-\s*(\d{4}|Present)/gi) || [];
  let totalYears = 0;
  
  dateRanges.forEach(range => {
    const [start, end] = range.split('-').map(s => s.trim());
    const startYear = parseInt(start);
    const endYear = end.toLowerCase() === 'present' ? new Date().getFullYear() : parseInt(end);
    totalYears += (endYear - startYear);
  });
  
  return totalYears;
}
```

#### Node 3: Apify Actor Trigger
**Purpose**: Start job scraping with user criteria
**Configuration**:
```json
{
  "actorId": "Fdj6hegw0e3PcgsMY",
  "input": {
    "startUrl": "{{$node['Webhook'].json.searchCriteria.preferredPlatform || 'https://remoteok.com'}}",
    "searchKeywords": "{{$node['Webhook'].json.searchCriteria.keywords}}",
    "location": "{{$node['Webhook'].json.searchCriteria.location}}",
    "minSalary": "{{$node['Webhook'].json.searchCriteria.minSalary}}",
    "maxSalary": "{{$node['Webhook'].json.searchCriteria.maxSalary}}",
    "experienceLevel": "{{$node['Webhook'].json.searchCriteria.experienceLevel}}",
    "jobType": "{{$node['Webhook'].json.searchCriteria.jobTypes[0]}}",
    "maxPages": 10,
    "includeDescription": true
  },
  "waitForCompletion": true,
  "maxWaitTime": 120
}
```

### Phase 2: ATS Scoring & Filtering

#### Node 4: Get Apify Results
**Purpose**: Retrieve scraped jobs from Apify dataset
**Configuration**:
```json
{
  "datasetId": "{{$node['Apify Actor'].json.defaultDatasetId}}",
  "format": "json",
  "clean": false
}
```

#### Node 5: ATS Scoring (Code Node)
**Purpose**: Calculate ATS scores for each job
**Code**:
```javascript
const jobs = items[0].json.items || [];
const resumeData = $node['Resume Parser'].json.parsedResume;

// ATS Scoring Algorithm
function calculateATSScore(resume, job) {
  const scores = {
    keywordMatch: 0,
    skillsMatch: 0,
    experienceMatch: 0,
    educationMatch: 0
  };
  
  // Keyword matching (35% weight)
  const jobKeywords = (job.applicationMetadata?.atsKeywords || []).concat(
    extractKeywords(job.title + ' ' + job.description)
  );
  const resumeKeywords = extractKeywords(JSON.stringify(resume));
  const keywordOverlap = calculateOverlap(jobKeywords, resumeKeywords);
  scores.keywordMatch = keywordOverlap * 35;
  
  // Skills matching (30% weight)
  const jobSkills = job.skills?.map(s => s.name || s).filter(Boolean) || [];
  const resumeSkills = resume.skills || [];
  const skillOverlap = calculateOverlap(jobSkills, resumeSkills);
  scores.skillsMatch = skillOverlap * 30;
  
  // Experience matching (20% weight)
  const requiredYears = job.applicationMetadata?.requiredExperienceYears || 0;
  const hasEnoughExperience = resume.yearsOfExperience >= requiredYears;
  scores.experienceMatch = hasEnoughExperience ? 20 : (resume.yearsOfExperience / requiredYears) * 20;
  
  // Education matching (15% weight)
  const eduRequired = job.applicationMetadata?.educationRequirements?.required;
  if (!eduRequired) {
    scores.educationMatch = 15;
  } else {
    const requiredLevel = job.applicationMetadata?.educationRequirements?.level;
    const hasRequiredEducation = checkEducationLevel(resume.education?.level, requiredLevel);
    scores.educationMatch = hasRequiredEducation ? 15 : 5;
  }
  
  const totalScore = Object.values(scores).reduce((a, b) => a + b, 0);
  
  return {
    totalScore: Math.round(totalScore),
    breakdown: scores,
    missingKeywords: jobKeywords.filter(k => !resumeKeywords.includes(k)).slice(0, 5),
    recommendation: totalScore >= 75 ? 'auto_apply' : totalScore >= 60 ? 'review' : 'skip'
  };
}

function extractKeywords(text) {
  if (!text) return [];
  const words = text.toLowerCase().match(/\b[a-z]+\b/g) || [];
  const stopWords = ['the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for'];
  return words.filter(w => w.length > 2 && !stopWords.includes(w));
}

function calculateOverlap(arr1, arr2) {
  if (!arr1.length) return 1;
  const set1 = new Set(arr1.map(s => s.toLowerCase()));
  const set2 = new Set(arr2.map(s => s.toLowerCase()));
  const intersection = [...set1].filter(x => set2.has(x));
  return intersection.length / set1.size;
}

function checkEducationLevel(resumeLevel, requiredLevel) {
  const levels = { 'high school': 1, 'associate': 2, 'bachelors': 3, 'masters': 4, 'doctorate': 5 };
  return (levels[resumeLevel] || 0) >= (levels[requiredLevel] || 0);
}

// Score all jobs
const scoredJobs = jobs.map(job => ({
  ...job,
  atsScore: calculateATSScore(resumeData, job)
}));

// Sort by score
scoredJobs.sort((a, b) => b.atsScore.totalScore - a.atsScore.totalScore);

// Filter based on threshold
const threshold = $node['Webhook'].json.applicationSettings?.autoApplyThreshold || 75;
const qualifiedJobs = scoredJobs.filter(job => job.atsScore.totalScore >= threshold);

return [{
  json: {
    allJobs: scoredJobs,
    qualifiedJobs: qualifiedJobs,
    stats: {
      totalJobs: scoredJobs.length,
      qualifiedCount: qualifiedJobs.length,
      averageScore: scoredJobs.reduce((acc, job) => acc + job.atsScore.totalScore, 0) / scoredJobs.length
    }
  }
}];
```

### Phase 3: Application Automation

#### Node 6: Application Router (Switch Node)
**Purpose**: Route jobs to appropriate application method
**Configuration**:
```javascript
// Route based on application type
{
  "rules": [
    {
      "output": 0, // LinkedIn Easy Apply
      "conditions": {
        "applicationType": "linkedin_easy_apply"
      }
    },
    {
      "output": 1, // Email Application
      "conditions": {
        "applicationType": "email"
      }
    },
    {
      "output": 2, // External Portal
      "conditions": {
        "applicationType": "external_redirect"
      }
    }
  ]
}
```

#### Node 7A: LinkedIn Easy Apply (HTTP Request)
**Purpose**: Automate LinkedIn Easy Apply applications
**Configuration**:
```javascript
// This would integrate with LinkedIn API or use browser automation
{
  "method": "POST",
  "url": "{{$env.LINKEDIN_APPLY_WEBHOOK}}",
  "body": {
    "jobUrl": "={{$json.url}}",
    "credentials": {
      "email": "={{$node['Webhook'].json.applicationSettings.linkedinEmail}}",
      "password": "={{$node['Webhook'].json.applicationSettings.linkedinPassword}}"
    },
    "resume": "={{$node['Resume Parser'].json.parsedResume}}",
    "coverLetter": "={{generateCoverLetter($json, $node['Webhook'].json.applicationSettings.coverLetterTemplate)}}"
  }
}
```

#### Node 7B: Email Application (Send Email)
**Purpose**: Send application emails
**Configuration**:
```javascript
{
  "to": "={{extractApplicationEmail($json.description)}}",
  "subject": "Application for {{$json.title}} position at {{$json.company}}",
  "body": "={{generateEmailBody($json, $node['Resume Parser'].json)}}",
  "attachments": [
    {
      "filename": "resume.pdf",
      "content": "={{$node['Webhook'].json.resume}}"
    },
    {
      "filename": "cover_letter.pdf",
      "content": "={{generateCoverLetterPDF($json)}}"
    }
  ]
}
```

#### Node 7C: External Portal Handler (Code Node)
**Purpose**: Handle external application portals
**Code**:
```javascript
// Store job for manual review or integrate with browser automation tools
const job = items[0].json;

// For complex external applications, we'll queue them for semi-automated processing
const applicationQueue = {
  jobId: job.jobId,
  title: job.title,
  company: job.company,
  applicationUrl: job.applicationMetadata?.applicationUrl || job.url,
  atsSystem: job.applicationMetadata?.atsSystem,
  requirements: job.applicationMetadata?.applicationRequirements,
  atsScore: job.atsScore,
  status: 'queued',
  queuedAt: new Date().toISOString()
};

// Save to database or trigger browser automation service
return [{
  json: {
    ...applicationQueue,
    message: 'Job queued for external application',
    automationInstructions: generateAutomationInstructions(job)
  }
}];

function generateAutomationInstructions(job) {
  // Generate step-by-step instructions for browser automation
  const ats = job.applicationMetadata?.atsSystem;
  
  const instructions = {
    workday: [
      'Navigate to application URL',
      'Click "Apply" button',
      'Fill personal information form',
      'Upload resume',
      'Complete work history (may auto-populate)',
      'Answer screening questions',
      'Submit application'
    ],
    greenhouse: [
      'Navigate to application URL',
      'Fill basic information',
      'Upload resume',
      'Parse and verify imported data',
      'Answer custom questions',
      'Submit application'
    ],
    default: [
      'Navigate to application URL',
      'Locate application form',
      'Fill required fields',
      'Upload documents',
      'Submit application'
    ]
  };
  
  return instructions[ats] || instructions.default;
}
```

### Phase 4: Tracking & Notifications

#### Node 8: Application Tracker (Database)
**Purpose**: Store application records
**Configuration**:
```json
{
  "operation": "insert",
  "table": "job_applications",
  "columns": {
    "job_id": "={{$json.jobId}}",
    "title": "={{$json.title}}",
    "company": "={{$json.company}}",
    "ats_score": "={{$json.atsScore.totalScore}}",
    "application_status": "={{$json.applicationStatus}}",
    "applied_at": "={{$now}}",
    "application_method": "={{$json.applicationType}}",
    "user_id": "={{$node['Webhook'].json.userId}}"
  }
}
```

#### Node 9: Notification Service (Multiple Outputs)

##### 9A: Email Summary
**Configuration**:
```javascript
{
  "to": "={{$node['Webhook'].json.notificationEmail}}",
  "subject": "Job Application Summary - {{$now.format('YYYY-MM-DD')}}",
  "body": `
    <h2>Application Summary</h2>
    <p>Total Jobs Found: {{$node['ATS Scoring'].json.stats.totalJobs}}</p>
    <p>Qualified Jobs: {{$node['ATS Scoring'].json.stats.qualifiedCount}}</p>
    <p>Applications Sent: {{$node['Application Tracker'].json.applicationsCount}}</p>
    
    <h3>Top Matches:</h3>
    <ul>
      {{#each $node['ATS Scoring'].json.qualifiedJobs.slice(0, 5)}}
      <li>{{this.title}} at {{this.company}} - Score: {{this.atsScore.totalScore}}%</li>
      {{/each}}
    </ul>
    
    <h3>Action Required:</h3>
    <p>{{$node['Application Router'].json.externalApplications.length}} applications require manual completion.</p>
  `
}
```

##### 9B: Slack/Discord Notification
**Configuration**:
```json
{
  "webhook": "{{$env.SLACK_WEBHOOK}}",
  "message": {
    "text": "Job Application Bot Results",
    "attachments": [{
      "color": "good",
      "fields": [
        {
          "title": "Jobs Processed",
          "value": "{{$node['ATS Scoring'].json.stats.totalJobs}}",
          "short": true
        },
        {
          "title": "Auto-Applied",
          "value": "{{$node['Application Tracker'].json.autoApplied}}",
          "short": true
        },
        {
          "title": "Best Match",
          "value": "{{$node['ATS Scoring'].json.qualifiedJobs[0].title}} ({{$node['ATS Scoring'].json.qualifiedJobs[0].atsScore.totalScore}}%)",
          "short": false
        }
      ]
    }]
  }
}
```

#### Node 10: Schedule Follow-ups (Cron)
**Purpose**: Schedule follow-up actions
**Configuration**:
```javascript
// Schedule follow-up emails after 1 week
{
  "cronExpression": "0 9 * * 1", // Every Monday at 9 AM
  "action": {
    "type": "check_application_status",
    "applications": "={{$node['Application Tracker'].json.pendingApplications}}",
    "followUpTemplate": `
      Subject: Following up on my application for {{position}}
      
      Dear Hiring Team,
      
      I wanted to follow up on my application for the {{position}} role 
      submitted on {{applicationDate}}. I remain very interested in this 
      opportunity and would love to discuss how my skills in {{topSkills}} 
      align with your needs.
      
      Best regards,
      {{applicantName}}
    `
  }
}
```

### Phase 5: Analytics & Optimization

#### Node 11: Performance Analytics (Code Node)
**Purpose**: Track success metrics
**Code**:
```javascript
const applications = await $db.query(`
  SELECT 
    COUNT(*) as total_applications,
    AVG(ats_score) as avg_score,
    COUNT(CASE WHEN status = 'interview' THEN 1 END) as interviews,
    COUNT(CASE WHEN status = 'offer' THEN 1 END) as offers
  FROM job_applications
  WHERE user_id = ?
  AND applied_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)
`, [$node['Webhook'].json.userId]);

const metrics = {
  conversionRate: (applications.interviews / applications.total_applications) * 100,
  offerRate: (applications.offers / applications.total_applications) * 100,
  averageATSScore: applications.avg_score,
  recommendations: []
};

// Generate recommendations
if (metrics.averageATSScore < 70) {
  metrics.recommendations.push('Consider updating resume keywords');
}
if (metrics.conversionRate < 5) {
  metrics.recommendations.push('Review application quality and targeting');
}

return [{ json: metrics }];
```

## Error Handling

### Global Error Handler
```javascript
// Wrap all nodes with try-catch
try {
  // Node execution
} catch (error) {
  // Log error
  await $log.error('Workflow Error', {
    node: $node.name,
    error: error.message,
    input: $input.json
  });
  
  // Send error notification
  await $notify.email({
    to: $env.ADMIN_EMAIL,
    subject: 'Job Application Workflow Error',
    body: `Error in ${$node.name}: ${error.message}`
  });
  
  // Continue with remaining jobs
  $continue();
}
```

## Environment Variables Required
```
APIFY_TOKEN=your_apify_token
LINKEDIN_APPLY_WEBHOOK=automation_service_webhook
SLACK_WEBHOOK=your_slack_webhook
DATABASE_URL=your_database_connection
ADMIN_EMAIL=admin@example.com
OPENAI_API_KEY=for_cover_letter_generation (optional)
```

## Workflow Triggers
1. **Manual**: Via webhook with resume and preferences
2. **Scheduled**: Daily job search for saved profiles
3. **Event-based**: When new jobs matching criteria are posted

## Data Storage Requirements
- **PostgreSQL/MySQL Database** with tables:
  - `job_applications`: Track all applications
  - `user_profiles`: Store user preferences and resumes
  - `job_listings`: Cache scraped jobs
  - `application_templates`: Cover letter and email templates

## Integration Points
1. **Apify Actor**: Job scraping (already implemented)
2. **Resume Parser Service**: Extract structured data from resumes
3. **Browser Automation Service**: For complex application forms
4. **AI Service (Optional)**: Generate personalized cover letters
5. **Email Service**: Send applications and notifications
6. **Calendar Service**: Schedule interviews and follow-ups

## Success Metrics
- Applications sent per day
- Average ATS score
- Interview conversion rate
- Time saved vs manual application
- Offer success rate

## Security Considerations
1. Encrypt stored credentials
2. Use OAuth where possible
3. Implement rate limiting
4. Store sensitive data in environment variables
5. Regular cleanup of old application data

This workflow transforms job searching from a manual, time-consuming process into an intelligent, automated system that applies to jobs strategically based on ATS compatibility scores.