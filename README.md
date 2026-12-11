# SmartCare Hospital — AI-Assisted Connected Care Prototype

A Flask + SQLite college project inspired by patient-facing workflows found in MyChart. It combines hospital operations with a polished patient portal and lightweight AI-guidance demonstration.

## Highlights

### Patient portal (MyChart-inspired)
- Patient registration and login
- Personal health home with patient ID and care summary
- Appointment booking with duplicate-slot and past-date checks
- Medical records shared by the care team
- Lab orders and result notes
- Billing overview and payment status
- Care updates for appointments, completed labs, and replies
- Patient-to-care-team messages with replies
- AI care-navigation / symptom guidance demo with safety warnings

### Hospital administration
- Overview dashboard and operational KPIs
- Patient and clinician directory
- Appointment, medical-record, lab-order, pharmacy, and billing CRUD
- Patient message inbox and reply workflow
- Audit log and department summary
- Role checks for admin-only management and patient-specific portal access

### UI direction
- Classic clinical navy, teal, and white visual language
- Responsive layouts for desktop, tablet, and mobile
- Clear hierarchy, calmer whitespace, status chips, data cards, and quick actions
- Google Fonts are optional; the system font stack remains as fallback

## Run locally

1. Install Python 3.10 or newer.
2. Extract the project ZIP and open the `smart_hospital_pro` folder in VS Code.
3. Open a terminal in that folder and run:

   ```bash
   python -m venv .venv
   ```

   Windows PowerShell:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python app.py
   ```

   Or double-click `RUN_HOSPITAL.bat` on Windows.
4. Open `http://127.0.0.1:5000`.

## Demo access

- Admin username: `admin`
- Admin password: `Admin@123`
- Patient: create a demo account from the registration screen.

The SQLite database is created automatically on first run. Use fictional patient information for demonstrations.

## Important limitations

This is a student prototype, not a clinically validated product. The AI assistant uses simple keyword rules and must not be used to diagnose or triage real patients. The messaging workflow is for non-urgent demonstration only. Before any real deployment, add CSRF protection, secure secret management, rate limiting, stronger password and session policies, encrypted transport/storage as appropriate, backups, accessibility testing, formal threat modelling, and review of applicable healthcare privacy and regulatory requirements. Do not store real patient information in this coursework demo.
