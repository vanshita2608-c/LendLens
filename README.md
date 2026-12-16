# LendLens 🔍💳
> **Turning Lending Data Into Smarter Product Decisions.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.10+](https://img.shields.io/badge/Python-3.10%2B-brightgreen.svg)](https://www.python.org/)
[![FastAPI: 0.110+](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![Next.js: 14](https://img.shields.io/badge/Next.js-14.1-black.svg)](https://nextjs.org/)
[![CI](https://github.com/vanshita2608-c/LendLens/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)

---

## 💡 What is LendLens in the Easiest Words?

Imagine you are the **Product Manager** of a mobile app that gives out personal loans (like KreditBee, Slice, or a digital bank like HDFC/Revolut).

Every single day, you face a huge dilemma:
- If you make the loan process **too strict**, good customers get frustrated by all the document uploads and leave (you lose revenue).
- If you make the loan process **too easy**, you accidentally give loans to people who cannot pay you back (you lose millions in bad loans).
- Most banking dashboards only show **what happened in the past** (e.g. *"Disbursals dropped 8% last month"*), but they never tell you **why** or **what will happen if you change something**.

### 🌟 That is why LendLens was built:
**LendLens is like a "Flight Simulator" and "AI Brain" for digital lending teams.**  
Instead of just staring at old charts, LendLens lets you test product ideas *before* you write a single line of code or spend marketing money.

You can ask:
> *"What if we make document verification (KYC) faster?"*  
> *"What if we approve 5% more applicants who have slightly lower credit scores?"*  
> *"Will our bank make more profit, or will default losses wipe out our gains?"*

LendLens simulates the entire chain reaction: from how many users complete the app, to how much money is disbursed, to how many people pay back on time, down to the exact profit in Rupees.

---

## 🎯 The 7-Step Product Manager Loop

LendLens is designed around the exact workflow a real Associate Product Manager (APM) follows:

```mermaid
flowchart LR
    A[1. Spot the Problem] --> B[2. Find the Leak]
    B --> C[3. Check Credit Risk]
    C --> D[4. Test in Simulator]
    D --> E[5. Compare Strategies]
    E --> F[6. Export Decision Brief]
    F --> G[7. Run Experiment]
```

1. **Spot the Problem**: Open the **Executive Overview** to see company-wide loan volumes and default rates.
2. **Find the Leak**: Open the **Customer Journey** to see which step users are abandoning (e.g., getting stuck uploading Aadhaar/PAN).
3. **Check Credit Risk**: Open **Credit Intelligence** to see how the AI predicts whether borrowers will repay.
4. **Test in Simulator**: Open the **Strategy Lab** and slide a slider to simulate fixing the problem.
5. **Compare Strategies**: Put 3 different simulated strategies side-by-side to see which makes the most profit.
6. **Export Decision Brief**: Click one button to generate a complete, 12-section executive memo in Markdown.
7. **Run Experiment**: Add it to the **Product Experiments Workspace** and prioritize it on a 2×2 Opportunity Matrix.

---

## 🚀 Every Single Feature (Explained Simply)

Here is a simple walk-through of every screen in the platform:

### 1. 📊 Executive Overview (`/dashboard`)
*The "Cockpit" for the Product Leader.*
- **What it does**: Displays the vital signs of the lending business in real time.
- **Key Metrics Shown**:
  - **Total Applications**: How many people started a loan request.
  - **Completion Rate**: What percentage filled out their details.
  - **Approval Rate**: What percentage passed credit underwriting.
  - **Disbursal Volume**: The total money lent out (in ₹ Crores).
  - **Delinquency Rate**: Percentage of borrowers who are late on payments.
- **Cool Features**:
  - Filter instantly by **Acquisition Channel** (Organic, Google Search, Aggregators, Partners).
  - Filter by **Customer Segment** (Salaried, Self-Employed, Gig Workers, New-to-Credit).
  - Visual funnel bar showing the drop-off from stage 1 to stage 7.

---

### 2. 🚶 Customer Journey & Funnel Diagnostics (`/customer-journey`)
*The "Leak Detector" for your user onboarding.*
- **What it does**: Breaks down the loan application into **7 distinct steps**:
  1. `APPLICATION_STARTED` (User opens loan form)
  2. `DETAILS_SUBMITTED` (Enters salary and loan ask)
  3. `KYC_COMPLETED` (Uploads ID proof)
  4. `CREDIT_ASSESSED` (AI calculates risk score)
  5. `LOAN_APPROVED` (Bank gives green light)
  6. `OFFER_ACCEPTED` (User agrees to interest rate)
  7. `LOAN_DISBURSED` (Money hits user's bank account)
- **Why it matters**: It shows the **median time spent** on each step and the exact **friction reasons** (e.g., *"Blurry document photo"*, *"SMS OTP timed out"*, *"Bank statement parsing failed"*).
- **One-Click Action**: When you see a big drop-off, a button lets you immediately jump to the **Strategy Lab** or **Experiments Workspace** to test a fix.

---

### 3. 🧠 Credit Intelligence & Machine Learning (`/credit-intelligence`)
*The "AI Underwriter" with full transparency.*
- **What it does**: Uses a trained Machine Learning model to calculate the **Probability of Default (PD)** for every applicant.
- **Interactive Borrower Sandbox**: You can select presets (like *"Prime Salaried"* or *"Sub-Prime Gig Worker"*) or change sliders for Income, Bureau Score, and Debt-to-Income (DTI) ratio.
- **Explainable AI (SHAP)**: Traditional AI is a "black box" that says *"Rejected"* without explaining why. LendLens shows a **Feature Attribution chart** explaining exactly *which factors* increased or decreased their risk (e.g., *"High Debt-to-Income added +4.2% default risk"*, *"780 Bureau Score reduced default risk by -6.1%"*).
- **Fairness, Measured Not Assumed**: The data contains no gender, age or other protected attributes, and customer segment is not a model input. Gaps between groups can still appear through inputs like credit score. The **Fairness Audit** page (below) measures how differently each group is approved, priced and scored.

---

### 4. 📈 Portfolio Analytics & Delinquency Aging (`/portfolio`)
*The "Health Monitor" for active loans.*
- **What it does**: Once loans are disbursed, this module tracks how borrowers are repaying them month after month.
- **Aging Buckets (Days Past Due - DPD)**:
  - **Current (0 DPD)**: Paid on time.
  - **PAR30 (1-30 DPD)**: 1 month late (early warning sign).
  - **PAR60 (31-60 DPD)**: 2 months late (trouble).
  - **PAR90+ (Default)**: 3+ months late (declared default/bad debt).
- **Vintage Analysis Heatmap**: Displays loan groups by the month they were disbursed to see if newer loan batches are performing better or worse than older ones.

---

### 5. 🧪 Strategy Lab: Decision Simulator (`/strategy-lab`)
*The Star Feature: A "Time Machine" for Product Decisions.*
Instead of guessing, PMs can run 4 types of simulations:
1. **Funnel Stage Optimization**: *"If we reduce KYC drop-off by 15%, how many extra loans do we disburse, and how much extra interest do we earn?"*
2. **Credit Risk Cutoff Policy**: *"If we loosen our risk cutoff from 11% to 14% to capture more customers, how much extra Expected Credit Loss (bad loans) will we suffer?"*
3. **Turnaround Time (TAT) Elasticity**: *"If we cut loan approval time from 45 minutes to 5 minutes, how many impatient borrowers do we save?"*
4. **Channel Mix Reallocation**: *"What happens to our profit if we spend less on expensive aggregator leads and more on organic referrals?"*

- **Transparent Financial Engine**: It calculates the downstream impact on:
  - **Gross Revenue** (Interest + Origination Fees)
  - **Cost of Funds** (Cost of borrowing capital)
  - **Customer Acquisition Cost (CAC)**
  - **Expected Credit Loss (ECL)** ($\text{PD} \times \text{LGD} \times \text{EAD}$)
  - **Net Financial Contribution (Final Profit)**
- **Scenario Comparison**: Save multiple scenarios and compare them side-by-side against the live portfolio baseline.
- **Download Decision Brief**: Generates an executive 12-section memo (RFC/PRD format) and lets you download it as a `.md` file with one click!

---

### ⚖️ Fairness Audit (`/fairness`)
*The "Conscience Check" for lending decisions.*
- **What it does**: Splits every assessed application by customer segment, income band or acquisition channel and asks three questions:
  1. **Are some groups approved less?** Approval rate per group and the **adverse impact ratio** against the best-treated group. Under the *four-fifths rule*, a ratio below 0.80 is a red flag. A significance test shows whether the gap is real or noise.
  2. **Are some groups charged more?** Average interest rate on disbursed loans.
  3. **Does the model misjudge some groups?** The credit model scores loans it never saw in training, once their outcome is known. Per group, it shows how many real defaulters it catches, how many good payers it wrongly flags, and whether its predicted default rate matches reality.
- **Honest by design**: Small groups are shown but never flagged. The page also states its limits: no protected attributes, outcomes only seen for approved loans, and a gap is not by itself proof of unfair treatment.
- **Connected**: Approval gaps that fail the four-fifths rule also appear in the notification bell.

---

### 6. 🤖 AI Product Copilot (`/copilot`)
*Your conversational FinTech analytical partner.*
- **What it does**: A chat interface where you can ask real product questions in plain English:
  - *"Where are customers abandoning the journey?"*
  - *"Which acquisition channels have the lowest conversion rates?"*
  - *"What are the limitations of our credit-risk model?"*
  - *"Suggest an experiment to improve KYC completion."*
- **Grounded Answers, No Free-Form SQL**: Most AI chatbots make up numbers or run dangerous random SQL code. LendLens uses a **Controlled Analytics Toolkit**: with an `ANTHROPIC_API_KEY` set, Claude decides which of the strict, read-only analytics tools to call and writes the answer, but every number shown under the metrics comes straight from a tool output, and the answer card lists exactly which tools ran. Without a key (or if the API is unreachable), it automatically falls back to built-in APM templates that work completely offline. Set `COPILOT_MODE=deterministic` to force offline mode.
- **Features**: Copy answer with one click, suggested query chips, and reset conversation button.

---

### 7. 💡 Product Experiments & 2×2 Opportunity Matrix (`/experiments`)
*Turning simulated ideas into real-world A/B tests.*
- **RICE Prioritization Engine**: Every experiment is scored automatically using the industry-standard formula:
  $$\text{RICE Score} = \frac{\text{Reach} \times \text{Impact} \times \text{Confidence}}{\text{Effort in Weeks}}$$
- **2×2 Opportunity Prioritization Matrix**:
  - **Quick Wins** (High Impact, Low Effort) $\to$ *Do these right away!*
  - **Big Bets** (High Impact, High Effort) $\to$ *Plan carefully for the next quarter.*
  - **Incremental** (Low Impact, Low Effort) $\to$ *Fill spare developer time.*
  - **Deprioritize** (Low Impact, High Effort) $\to$ *Avoid wasting engineering hours.*
- **A/B Test Statistics (computed, not typed in)**: For running and completed tests, LendLens runs a two-proportion z-test on the raw sample sizes and conversion rates and shows the p-value, 95% confidence interval, observed power and a verdict. P-values sent by the client are ignored.
- **Sample Size Planner**: Enter a baseline conversion rate, the smallest lift you care about and weekly traffic to get the users needed per arm and how many weeks the test must run.

---

### 8. 🛡️ APM Playbook & Live Notification Center (Top Header)
- **Playbook Modal (`Playbook` button)**: An interactive cheatsheet accessible from any screen explaining the 7-step APM loop, FinTech formulas, and safety principles.
- **Live Alert Center (`Bell` button)**: A rule engine (`GET /api/alerts`) checks live data against thresholds (default share, early delinquency, worst vintage, biggest funnel leak, under-performing channels, experiments ready to call) and refreshes every minute. Read and dismissed state is remembered in the browser.

---

## 🛠️ How Was It Built? (Techniques & Tech Stack)

LendLens is built as a modern, decoupled full-stack platform:

```
┌────────────────────────────────────────────────────────┐
│               Frontend: Next.js 14 + React             │
│  (Tailwind CSS, TypeScript, Recharts, Lucide Icons)    │
└───────────────────────────┬────────────────────────────┘
                            │ REST APIs (JSON)
┌───────────────────────────▼────────────────────────────┐
│               Backend: FastAPI (Python 3.10+)          │
│   • Pydantic v2 (Input/Output data validation)         │
│   • Financial Engine (ECL, Net Contribution, NIM)      │
│   • Simulation Services (Funnel, Risk, Channel, TAT)   │
│   • Controlled AI Toolkit (Deterministic Fallback)     │
└───────────────────────────┬────────────────────────────┘
                            │
              ┌─────────────┴─────────────┐
              ▼                           ▼
┌───────────────────────────┐ ┌───────────────────────────┐
│ Database (SQLAlchemy 2.0) │ │ Machine Learning (Scikit) │
│ • SQLite (Local dev)      │ │ • Random Forest Champion  │
│ • PostgreSQL (Production) │ │ • SHAP Explainability     │
│ • 10,000 Synthetic Apps   │ │ • Tested on Unseen Loans  │
└───────────────────────────┘ └───────────────────────────┘
```

### 1. Frontend Architecture
- **Framework**: **Next.js 14** (App Router) with **React 18** and **TypeScript**.
- **Styling**: **Tailwind CSS** with a curated Slate, Indigo, and Emerald banking palette.
- **Charts & Data Viz**: **Recharts** for smooth, responsive area charts, funnels, vintage curves, and bar breakdowns.
- **State & Data Fetching**: Clean client components with async API utilities (`lib/api.ts`) and zero external UI library bloat.

### 2. Backend Architecture
- **Framework**: **FastAPI** (Python 3.10+). It gives asynchronous request handling, blazing performance, and auto-generated Swagger documentation at `/api/docs`.
- **Validation**: **Pydantic v2** ensures that every number, percentage, and request payload is strictly type-checked.
- **Security & Safety**:
  - Zero raw SQL execution—protects against SQL injection.
  - Safe mathematical guards against division-by-zero on empty filters.

### 3. Relational Database & Synthetic Seeding
- **ORM**: **SQLAlchemy 2.0** with **Alembic** migrations.
- **Data Volume**: Includes a built-in reproducible generator (`seed_data.py`) that creates:
  - **10,000 customers** with realistic income, bureau scores, and debt ratios.
  - **10,000 applications** across 4 acquisition channels.
  - **42,471 journey events** mapping user progression.
  - **3,502 disbursed loans** with amortized monthly installment schedules.
  - **95,244 repayments** with realistic on-time, late, and default transitions.
- **Zero Privacy Risk**: 100% synthetically generated—no real customer personal information is used.

### 4. Machine Learning & Explainable AI
- **Model**: **Random Forest Classifier** trained with Scikit-learn.
- **How good is it?** On 466 loans it never saw in training, it catches **61.3% of defaulters**, flags 41.1% of good payers, and has a ROC-AUC of **0.66**. That is a modest signal to support an underwriter, not replace one.
- **Trained on real outcomes only**: The target is 90+ days past due within 180 days of disbursal. Loans too young to judge are left out. An earlier version claimed 96.3% recall; that was measured on circular labels, and the [model card](docs/ml-model-card.md) explains the correction.
- **Retrain it**: `PYTHONPATH=backend:. python -m ml.training.train_models` (needs the full 10,000-customer dataset).
- **Why does catching defaulters matter so much?**
  - In unsecured lending, a **False Negative** (approving someone who defaults and loses the whole loan amount) is 10x costlier than a **False Positive** (rejecting someone who would have paid).
- **SHAP (SHapley Additive exPlanations)**: Calculates the exact contribution of each factor for every applicant.

---

## 🏃 How to Run the Project Locally

Running LendLens on your computer takes just a couple of minutes:

### Prerequisites
- Python 3.10 or higher
- Node.js 18 or higher & npm
- Git

---

### Step 1: Clone the Repository
```bash
git clone https://github.com/vanshita2608-c/LendLens.git
cd LendLens
```

---

### Step 2: Start the Backend API

1. Navigate to the `backend` folder and create a Python virtual environment:
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
```
*(On Windows, use `venv\Scripts\activate`)*

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Seed the synthetic database (creates 10,000 records in `lendlens.db` at the project root):
```bash
(cd .. && PYTHONPATH=backend:. python -m data.generation.seed_data)
```
*Add `--count 1000` for a faster, smaller dataset.*

4. *(Optional)* Turn on the Claude-powered Copilot by setting `ANTHROPIC_API_KEY` in `backend/.env`. Without it the Copilot uses offline templates.

5. Launch the FastAPI server:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
✨ *Backend API will be live at: [http://localhost:8000](http://localhost:8000)*  
📑 *Interactive API Docs: [http://localhost:8000/api/docs](http://localhost:8000/api/docs)*

---

### Step 3: Start the Frontend Application

Open a **new terminal window**:

1. Navigate to the `frontend` folder:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the Next.js development server:
```bash
npm run dev
```

🌐 *Open your browser at: [http://localhost:3000](http://localhost:3000)*

---

## 🌐 Deploy a Free Live Demo

The backend runs on **Render** (free Docker web service) and the frontend on **Vercel** (free Hobby plan). Both sign in with GitHub, and no paid database is needed: the backend image ships with a seeded SQLite database.

### 1. Backend on Render
1. In the [Render dashboard](https://dashboard.render.com), choose **New → Blueprint** and pick this repository. Render reads [`render.yaml`](render.yaml) and creates the `lendlens-api` service.
2. Wait for the first deploy (about 5 minutes), then open `https://<your-service>.onrender.com/api/health`. It should return `"status": "ok"`.

### 2. Frontend on Vercel
1. In [Vercel](https://vercel.com/new), import this repository and set **Root Directory** to `frontend`.
2. Add the environment variable `BACKEND_URL` = `https://<your-service>.onrender.com`.
3. Deploy. The browser only ever calls `/api/*` on the Vercel domain, and Next.js forwards those calls to Render, so no CORS setup is needed.

### Things to know about the free demo
- **Cold starts**: Render's free tier sleeps after 15 minutes without traffic. The first visit after that takes about a minute while it wakes up; the frontend retries automatically instead of showing an error.
- **Self-resetting data**: experiments and scenarios that visitors create are lost on every deploy or restart, so the demo always returns to a clean state.
- **Copilot cost**: the blueprint sets `COPILOT_MODE=deterministic`, so the public demo never calls a paid API. To show the Claude-powered Copilot, set `COPILOT_MODE=auto` and `ANTHROPIC_API_KEY` in Render. Every visitor's question will then be billed to your key.

### Run the whole stack with Docker (PostgreSQL)
```bash
docker compose up --build
```
Opens on [http://localhost:3000](http://localhost:3000). The backend seeds PostgreSQL on first boot and reuses the data afterwards.

---

## 🧪 Testing Suite (100% Passing)

LendLens includes an automated test suite verifying everything from mathematical formulas to end-to-end user workflows:

```bash
# Run all backend tests from workspace root
PYTHONPATH=backend backend/venv/bin/pytest backend/tests/ -v
```

### ✅ Results: 97/97 Backend Tests Passed
- **Math & Financial Formulas**: Verifies ECL calculations, zero-division boundaries, and amortization conservation.
- **Simulators**: Verifies funnel propagation, risk cutoff shifts, and channel reallocation.
- **Machine Learning**: Verifies feature extraction, temporal out-of-time splits, and model prediction.
- **Copilot**: Verifies parameterized tool execution, the Claude tool-calling loop (with a fake client, so no API calls), unknown-tool rejection, refusal handling and deterministic fallback.
- **A/B Statistics & Alerts**: Checks z-test p-values and sample sizes against reference values, and verifies alert rules, ordering and graceful degradation.
- **Fairness Audit**: Checks adverse impact ratios, error-rate gaps and threshold behaviour on a hand-built dataset with known answers, and that small groups are never flagged.
- **End-to-End Workflow**: Tests the complete 7-step APM user journey from dashboard diagnosis to decision brief generation.

```bash
# Run frontend typecheck, unit tests (Vitest) and production build
cd frontend && npm run typecheck && npm test && npm run build
```
*GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs all of this on every push and pull request, against a freshly seeded database.*

---

## 👩‍💻 Author & Portfolio Context

Developed with ❤️ by **Vanshita Shah** as an end-to-end portfolio project demonstrating:
- **Associate Product Manager (APM) Thinking**: Translating complex financial data into actionable product hypotheses.
- **FinTech Domain Mastery**: Credit risk cutoff calibration, Expected Credit Loss (ECL), PAR30/60/90 delinquency, and unit economics.
- **Modern Full-Stack Engineering**: Next.js 14, TypeScript, Tailwind CSS, FastAPI, and SQLAlchemy.
- **Applied Machine Learning & Explainable AI**: Tree-based classification, SHAP explanations, and fairness diagnostics.

*Feel free to star ⭐ the repository if you found this project helpful!*
