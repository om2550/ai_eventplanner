# Setup and Execution Guide — Windows Environment

This guide provides step-by-step instructions to set up, configure, and run the **AI Event Planner** on a Windows operating system using PowerShell.

---

## 1. System Requirements

- **Operating System:** Windows 10 or Windows 11 (64-bit).
- **Python Version:** Python 3.10, 3.11, 3.12, 3.13, or 3.14.
- **PowerShell:** Version 5.1+ or PowerShell 7.
- **Memory & Storage:** 4 GB RAM minimum; 1 GB free disk space.

---

## 2. Environment Setup

### Step 1: Open PowerShell
Open Windows PowerShell and navigate to the project directory:
```powershell
cd "c:\Users\OMHIRE05\Desktop\gen ai mini project\AI-Event-Planner-New"
```

### Step 2: Create Virtual Environment
If `.venv` is not already present, create an isolated virtual environment:
```powershell
python -m venv .venv
```

### Step 3: Enable Script Execution (if needed)
If PowerShell blocks script execution (`UnauthorizedAccess`), set the execution policy for your current user:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Step 4: Activate Virtual Environment
```powershell
.\.venv\Scripts\Activate.ps1
```
*(Your prompt will indicate `(.venv)` when active).*

### Step 5: Install Pinned Dependencies
Upgrade pip and install all required packages:
```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Verify dependency integrity:
```powershell
python -m pip check
```
*(Expected output: `No broken requirements found.`)*

---

## 3. Configuration (.env)

Copy `.env.example` to create your local `.env` configuration:
```powershell
Copy-Item .env.example .env
```

Open `.env` in your text editor and provide your API keys:
```env
# Google Gemini API key (from https://aistudio.google.com/app/apikey)
GEMINI_API_KEY=your_gemini_api_key_here

# Google Maps API key (server-side, for Places and Routes)
GOOGLE_MAPS_API_KEY=your_google_maps_api_key_here

# Optional: Google Maps browser key for interactive embed iframe
# GOOGLE_MAPS_BROWSER_KEY=your_browser_key_here
```

> [!NOTE]
> **Demo & Offline Mode:** If you do not have a `GEMINI_API_KEY` or `GOOGLE_MAPS_API_KEY`, the application will still run completely in **Offline Demo Mode**. The full interface, deterministic planning, budget calculator, RAG mock retriever, SQLite persistence, and PDF exporter function without any external credentials.

---

## 4. Running the Application

Running the application requires two terminal windows: one for the FastAPI backend and one for the Streamlit frontend.

### Terminal 1: Launch FastAPI Backend
In the first PowerShell window (with `.venv` active):
```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```
- **Backend URL:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive Swagger Docs:** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **Health Endpoint:** [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)

*(On startup, FastAPI automatically creates SQLite tables and seeds the knowledge base if empty).*

### Terminal 2: Launch Streamlit Frontend
In a second PowerShell window (with `.venv` active):
```powershell
python -m streamlit run main.py
```
- **Streamlit Web UI:** [http://localhost:8501](http://localhost:8501)

The browser will open automatically. Check the sidebar: the status indicator should read **`🟢 FastAPI Online`**.

---

## 5. Troubleshooting Common Issues

### Issue 1: `Activate.ps1 cannot be loaded because running scripts is disabled`
- **Solution:** Run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` in PowerShell, then retry activation.

### Issue 2: `🔴 FastAPI Offline` badge appears in Streamlit
- **Cause:** The backend server is not running or running on a different port.
- **Solution:** Verify Terminal 1 is running `uvicorn backend.main:app --port 8000`. Test responsiveness by opening [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health).

### Issue 3: `Address already in use` error on port 8000 or 8501
- **Cause:** A previous server process is still holding the port.
- **Solution:** Find and terminate the process holding the port:
  ```powershell
  Get-Process -Id (Get-NetTCPConnection -LocalPort 8000).OwningProcess | Stop-Process -Force
  ```

### Issue 4: ChromaDB Deprecation Notice in Python 3.14
- **Notice:** `DeprecationWarning: 'asyncio.iscoroutinefunction' is deprecated...`
- **Explanation:** This is an internal OpenTelemetry warning within the third-party ChromaDB package. It does not affect functionality or cause failures.
