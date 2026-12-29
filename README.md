# MediCare — AI Lung CT Classification & Clinic Management

This is a repaired, locally runnable educational prototype built from the supplied MediCare source archive. It retains the original EfficientNet-B0 four-class checkpoint and plain HTML/CSS/JavaScript UI, and adds consistent MySQL setup, working patient/appointment APIs, medical-history records, model evaluation, Grad-CAM overlays, PDF scan reports and Docker Compose deployment.

> **Medical safety:** This is a student/portfolio prototype, not a validated medical device. Its predictions are not diagnoses and must not be used for clinical decisions or treatment. Do not upload real patient data to an unsecured deployment.

## Included capabilities

- EfficientNet-B0 inference using the bundled `backend/models/lung_cancer_model.pth` weights.
- Four image classes: adenocarcinoma, large-cell carcinoma, normal and squamous-cell carcinoma.
- Prediction response includes all class probabilities and a Grad-CAM visualization.
- Doctor signup/login with PBKDF2-SHA256 password hashing.
- Patient registration/list/detail APIs and patient medical-history timeline.
- Public appointment booking and doctor appointment listing/creation/status update.
- Downloadable PDF scan report.
- Held-out test-set evaluation: accuracy, macro precision/recall/F1, confusion matrix and per-class report.
- MySQL 8 schema and Docker Compose services for MySQL, FastAPI and Nginx frontend.

## Project layout

```text
MediCare-main/
├── backend/
│   ├── main.py                 # FastAPI routes
│   ├── database.py             # MySQL connection pool
│   ├── app/config.py           # environment settings
│   ├── app/ml/model_loader.py  # EfficientNet checkpoint loader
│   ├── app/services/           # inference and Grad-CAM
│   ├── models/                 # bundled .pth weights
│   ├── sql/schema.sql          # database schema
│   └── requirements.txt
├── frontend/                   # HTML/CSS/vanilla JS
├── Datasets/{train,validation,test}/
├── training/train.py           # optional fine-tuning
├── training/evaluate.py        # held-out test evaluation
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

## Windows setup (Python + local MySQL)

### 1. Install prerequisites

- Python 3.10 or 3.11 (64-bit)
- MySQL Server 8.0 and MySQL Workbench
- Git (optional)

Open PowerShell in the extracted project directory.

### 2. Configure environment

```powershell
Copy-Item .env.example .env
```

Open `.env` and set `DB_PASSWORD` to your MySQL root password. Keep `DB_HOST=127.0.0.1` and `DB_PORT=3306` for a local MySQL installation. Change `SECRET_KEY` to a long random value before sharing/deploying.

### 3. Create the database tables

Run in PowerShell (it will prompt for the MySQL password):

```powershell
Get-Content .\backend\sql\schema.sql | mysql -u root -p
```

Alternatively, open `backend/sql/schema.sql` in MySQL Workbench and execute the complete script.

### 4. Create virtual environment and install packages

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

For CPU-only installation (recommended if your laptop has no NVIDIA GPU):

```powershell
pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cpu
pip install -r .\backend\requirements.txt
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate again.

### 5. Start the backend

```powershell
Set-Location .\backend
..\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Check `http://127.0.0.1:8000/` and open interactive API docs at `http://127.0.0.1:8000/docs`.

### 6. Start the frontend

Open a second PowerShell window at the project root:

```powershell
python -m http.server 5500 --directory frontend
```

Open `http://127.0.0.1:5500/index.html`. Register a doctor at `signup.html`, then sign in at `login.html`. Register a patient through `book_appointments.html` or the doctor patient page. A doctor account is required before booking appointments.

### 7. First run checklist

- `GET /health/db` returns `{"database":"connected"}`.
- `backend/models/lung_cancer_model.pth` exists (included in this archive).
- Open `detection.html`, choose a PNG/JPEG CT image and run the classifier.
- Optionally enter an existing Patient ID to store the scan result against that patient.
- The result page shows class probabilities and a Grad-CAM overlay; use **Download PDF report** to create a PDF.
- Open `patients.html` and use **Medical history** to add/view history entries.

## Docker deployment

Install Docker Desktop and ensure its Linux containers engine is running. From the project root:

```powershell
Copy-Item .env.example .env
# Edit .env and set DB_PASSWORD and SECRET_KEY

docker compose up --build
```

- Frontend: `http://localhost:8080`
- API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- MySQL is published on host port `3307` to avoid clashing with a local MySQL service.

Stop services with `docker compose down`. Keep database data with the named volume. To reset the demo database completely, use `docker compose down -v` (this deletes its stored data).

## Model evaluation

The archive contains train/validation/test folders. Run evaluation against the held-out test split (no training required):

```powershell
..\.venv\Scripts\python.exe training\evaluate.py
```

The script writes `reports/test_metrics.json` with accuracy, macro precision/recall/F1, confusion matrix and per-class metrics. The bundled checkpoint evaluated in this environment at **85.71% test accuracy** and **87.66% macro-F1** on the 315 images in the supplied test split. This is a small dataset; scores should not be interpreted as clinical performance or generalization to real-world scans.

Optional fine-tuning (requires downloading ImageNet pretrained weights on first run and is slow on CPU):

```powershell
python training\train.py --epochs 8 --batch-size 4
```

The training script uses non-augmented validation images and saves the checkpoint with the best validation macro-F1. Do not overwrite the included weights unless you intend to retrain.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | API health |
| GET | `/health/db` | MySQL connectivity |
| POST | `/signup` | Doctor registration |
| POST | `/login` | Doctor login/token |
| POST | `/create-patient`, `/register-patient` | Patient registration |
| GET | `/patients` | Patient list |
| GET | `/patients/{id}` | Patient detail |
| GET/POST | `/patients/{id}/history` | Medical history timeline |
| POST | `/public-book-appointment` | Patient appointment booking |
| POST | `/add-appointment` | Doctor-side appointment creation (multipart form) |
| GET | `/get-appointments` | Appointment list |
| GET | `/get-today-appointments` | Today's appointments |
| PATCH | `/appointments/{id}/status` | Appointment status update |
| POST | `/predict-lung-cancer` | Prediction + Grad-CAM (multipart image; optional `patient_id`) |
| POST | `/predict-lung-cancer/pdf` | Generate downloadable PDF report |

## Troubleshooting

- **Database unavailable:** verify MySQL is running, credentials in `.env` are correct, and `schema.sql` has been executed. Restart Uvicorn after changing `.env`.
- **Model not found:** verify `backend/models/lung_cancer_model.pth` exists. `MODEL_PATH` can override its location.
- **Torch/Torchvision import error:** install the matching pinned pair from the CPU wheel index shown above in a clean virtual environment.
- **Upload rejected:** only PNG/JPEG image uploads are accepted, with a 10 MB limit.
- **CORS error:** use the provided frontend server and ensure its origin is listed in `CORS_ORIGINS`.
- **No doctor for appointment booking:** register a doctor account first.

## Known prototype limitations

- The frontend is a demo UI and does not yet enforce role-based access on every clinical-data endpoint. Do not expose it publicly or use actual patient records without adding authorization, audit logging, HTTPS, secret management and a privacy/security review.
- The supplied dataset is small and class-folder labels may not reflect clinical ground truth. Grad-CAM is an explanation visualization, not proof that the model attends to medically meaningful regions.
- PDF reports contain model output and disclaimer, not a radiologist interpretation.
