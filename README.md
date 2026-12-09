# Lost & Found Detective

An AI-powered Lost & Found MVP that matches lost and found items using images, descriptions, timestamps, and campus locations, then autonomously verifies ownership, notifies both parties, and logs every agentic step.

## Stack
- **Python 3.11**
- **Streamlit** (`app.py`)
- **SQLite** (`db.py` / `lost_and_found.db`)
- **Gemini API** (`google-generativeai`) for multimodal vision extraction, text embeddings, match reasoning, and ownership Q&A (with deterministic local fallbacks)
- **NumPy** for cosine similarity
- **Pillow** for image processing and demo thumbnails

## Setup

1. Create and activate a Python 3.11 virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Configure your `.env` file:
   ```powershell
   copy .env.example .env
   ```
   Open `.env` and set your Gemini API key:
   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key
   ```
4. Launch the app:
   ```powershell
   streamlit run app.py
   ```

## Agentic Pipeline

```mermaid
flowchart TD
    A["1. Report Lost or Found Item"] --> B["2. Vision LLM & Embeddings (INTAKE_ANALYZED)"]
    B --> C["3. Candidate Scoring (MATCH_SEARCH)"]
    C -->|"Score >= 60"| D["4. Match Found & Owner Notified (MATCH_FOUND)"]
    C -->|"Score < 60"| E["Listed on Matches Page (Manual Review)"]
    D --> F["5. Generate 3 Secret Ownership Questions (VERIFICATION_STARTED)"]
    F --> G["6. Evaluate Owner Answers (ANSWERS_EVALUATED)"]
    G -->|"Confidence >= 0.7"| H["7. Notify Both Parties & Handover Details (NOTIFIED)"]
    H --> I["8. Mark Both Items Recovered (RECOVERED)"]
    G -->|"Confidence < 0.7 (Attempt 1)"| F
    G -->|"2 Failed Attempts"| J["Escalate to Review & Notify Admin"]
```

## 2-Minute Demo Script

1. **Seed Demo Dataset (0:00 – 0:20)**
   - Click **Load demo data** in the left sidebar.
   - On **📊 Dashboard**, point out the 12 seeded items (6 Lost, 6 Found) with generated thumbnails—including 3 hidden-detail matching pairs (black leather wallet at Library, blue Samsung phone at Cafeteria, silver laptop at Lab Block) and distractors.
2. **Report a New Lost Wallet (0:20 – 0:50)**
   - Open **📝 Report Item**, select **Lost**, enter your name/email, choose **Library**, set the time to earlier today (e.g., 6 hours ago), and describe: `"Black Woodland leather wallet lost near Library reading tables"`.
   - Submit and show the extracted attributes card (`wallet`, `black`, `Woodland`) and the automatic `"potential matches found"` alert.
3. **Inspect Match Breakdown (0:50 – 1:10)**
   - Open **🎯 Matches** to show the side-by-side Lost vs. Found cards, confidence progress bar (`>= 60%`), 4-factor breakdown (Image 35%, Text 30%, Time 15%, Location 20%), factual reason, and note that `hidden_detail` is completely hidden.
   - Click **Start Verification**.
4. **Autonomous Verification & Recovery (1:10 – 1:40)**
   - On **🛡️ Verification**, show the 3 generated ownership questions (no answer hints).
   - Answer with the secret details (`"Contains Rahul's student ID card and a movie ticket"`), plus wallet/Library details, and submit.
   - Highlight the green success banner with **Main Gate security desk** pickup details and tomorrow's time slot, plus **Dashboard** showing both items updated to **Recovered**.
5. **Inspect Notifications & Agent Timeline (1:40 – 2:00)**
   - Open **📧 Notifications** to show the inbox-style emails sent to both the owner (`"Claim verified, pickup details"`) and finder (`"Your found item has been claimed"`).
   - Open **⏱️ Agent Timeline** and select the match to walk through the color-coded vertical log (`INTAKE_ANALYZED` → `MATCH_SEARCH` → `MATCH_FOUND` → `NOTIFIED` → `VERIFICATION_STARTED` → `ANSWERS_EVALUATED` → `NOTIFIED` → `RECOVERED`).

## Project Structure
- `app.py` — Streamlit UI across 6 pages + sidebar demo controls
- `db.py` — SQLite schema initialization and CRUD helpers
- `ai_utils.py` — Gemini multimodal extraction, embeddings, reasoning, and verification Q&A
- `matching.py` — Campus zone distance matrix, 4-signal scorer, and top-3 match retrieval
- `agent.py` — Plain Python agent tools and state-machine orchestrator (`run_agent`)
- `seed_data.py` — Demo dataset generator with PIL placeholder images
- `uploads/` — Uploaded and generated item photos
