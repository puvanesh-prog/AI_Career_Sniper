export const DEMO_RESUME = {
  file_name: "Aarav_Sharma_Sample_Resume.pdf",
  raw_text:
    "Aarav Sharma | Bengaluru, India | aarav@example.com | +91-9876543210\nData Scientist with hands-on experience building ML pipelines in Python and SQL.",
  plain_text: [
    "Aarav Sharma | Bengaluru, India | aarav@example.com | +91-9876543210 | linkedin.com/in/aarav | github.com/aarav",
    "",
    "SUMMARY",
    "Data Scientist with hands-on experience building ML pipelines and predictive models in Python and SQL.",
    "",
    "SKILLS",
    "Languages & ML: Python, SQL, Sklearn, Pandas, XGBoost",
    "",
    "EXPERIENCE",
    "Data Science Intern - Acme Analytics | Bengaluru (May 2025 - Aug 2025)",
    "- Built churn prediction models using Sklearn achieving 88% AUC on 200K customer records.",
    "- Engineered automated ETL scripts in Python and SQL reducing reporting latency by 40%.",
    "",
    "PROJECTS",
    "Credit Risk Scoring Engine [Python, Pandas, XGBoost]",
    "- Trained XGBoost classifier on 150K loan applications improving recall by 18%.",
    "",
    "EDUCATION",
    "B.Tech in Computer Science - NIT Trichy (2025) | CGPA: 8.9/10",
  ].join("\n"),
  structured_resume: {
    contact: {
      full_name: "Aarav Sharma (Demo Profile)",
      email: "aarav@example.com",
      phone: "+91-9876543210",
      location: "Bengaluru, India",
      linkedin: "linkedin.com/in/aarav",
      github: "github.com/aarav",
      portfolio: null,
    },
    summary:
      "Data Scientist with hands-on experience building ML pipelines and predictive models in Python and SQL.",
    skills: [
      {
        category: "Languages & ML",
        skills: ["Python", "SQL", "Sklearn", "Pandas", "XGBoost"],
      },
    ],
    experience: [
      {
        role: "Data Science Intern",
        company: "Acme Analytics",
        location: "Bengaluru",
        duration: "May 2025 - Aug 2025",
        bullets: [
          "Built churn prediction models using Sklearn achieving 88% AUC on 200K customer records.",
          "Engineered automated ETL scripts in Python and SQL reducing reporting latency by 40%.",
        ],
      },
    ],
    projects: [
      {
        name: "Credit Risk Scoring Engine",
        tech_stack: ["Python", "Pandas", "XGBoost"],
        link: null,
        bullets: [
          "Trained XGBoost classifier on 150K loan applications improving recall by 18%.",
        ],
      },
    ],
    education: [
      {
        degree: "B.Tech in Computer Science",
        institution: "NIT Trichy",
        location: "Tiruchirappalli",
        year: "2025",
        gpa_or_notes: "CGPA: 8.9/10",
      },
    ],
    certifications: [],
    achievements: [],
  },
};

export const DEMO_PORTAL_MATCH = {
  official_url: "https://boards.greenhouse.io/razorpay/jobs/sample-ds",
  ats_platform: "Greenhouse",
  company_name: "Razorpay",
  job_title: "Data Scientist",
  confidence_score: 0.96,
  is_direct_official_portal: true,
  reasoning: "Sample direct Greenhouse ATS posting for Demo Mode testing.",
};

export const DEMO_JD_TEXT = `Company: Razorpay
Role: Data Scientist (Bengaluru / Hybrid)

About the Role:
We are looking for a Data Scientist to build, evaluate, and deploy production Machine Learning models for fraud detection and payment risk scoring.

Required Skills & Qualifications:
- Strong proficiency in Python, SQL, and Scikit-Learn for end-to-end Feature Engineering and predictive modeling.
- Experience deploying ML inference APIs using FastAPI and containerizing workloads with Docker.
- Hands-on experience with model evaluation metrics (AUC-ROC, Precision-Recall) and A/B Testing on large-scale transaction datasets.
- Familiarity with PyTorch or gradient boosting frameworks (XGBoost) is a strong plus.

Responsibilities:
- Design scalable Feature Engineering pipelines in Python and SQL.
- Collaborate with engineering teams to ship low-latency FastAPI microservices in Docker.`;

export const DEMO_WATCHLIST = [
  {
    id: "demo-1",
    company_name: "Razorpay",
    target_role: "Data Scientist",
    location: "Bengaluru",
    is_active: true,
  },
  {
    id: "demo-2",
    company_name: "Swiggy",
    target_role: "Machine Learning Engineer",
    location: "Bengaluru / Hybrid",
    is_active: true,
  },
  {
    id: "demo-3",
    company_name: "Stripe",
    target_role: "Data Analyst",
    location: "Remote",
    is_active: false,
  },
];

export const DEMO_DISCOVERED_JOBS = [
  {
    job_hash: "demo-hash-1",
    company_name: "Razorpay",
    job_title: "Data Scientist",
    official_url: "https://boards.greenhouse.io/razorpay/jobs/sample-ds",
    ats_platform: "Greenhouse",
    ats_score: 96.4,
    telegram_sent: true,
  },
  {
    job_hash: "demo-hash-2",
    company_name: "Swiggy",
    job_title: "Machine Learning Engineer",
    official_url: "https://careers.swiggy.com/",
    ats_platform: "Official Career Site",
    ats_score: 95.1,
    telegram_sent: true,
  },
];
