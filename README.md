# Canon G2010 Wi-Fi Print Bridge (Android + Windows)

Print wirelessly from your **Android phone** to a **USB-only Canon PIXMA G2010** printer connected to a **Windows 10/11 laptop** over your local Wi-Fi — **no cloud services, no paid apps, and no internet required.**

---

## How It Works

The Canon PIXMA G2010 does not have built-in Wi-Fi. This project turns your Windows laptop into a lightweight local print server so your Android phone can send print jobs over Wi-Fi:

```text
Android Phone (App / Share Menu / System Print)
        │
        ▼  Local Wi-Fi (HTTP on Port 8765)
Windows Laptop (FastAPI Print Bridge - backend/)
        │
        ▼  Windows Print Spooler (GDI Driver)
Canon PIXMA G2010 (USB Cable)
```

---

## Key Features

### Android App (`android-app/`)
- **3 Ways to Print:**
  1. **Direct Pick:** Open **Canon Wireless Print**, pick a file, preview it, and print.
  2. **Share from Any App:** Tap **Share → Canon Wireless Print** in WhatsApp, GimBooks, Gallery, or File Manager.
  3. **Android System Print:** Tap the standard **Print** button in GimBooks, Chrome, or Google Drive and select **Canon PIXMA G2010** directly (via native Android `PrintService`).
- **Live Preview:** Shows filename, file size, page count, and first-page thumbnail for PDFs and images.
- **Print Options:** Copies (`1–99`), Paper Size (`A4` / `Letter`), Orientation (`Portrait` / `Landscape`), Color (`Color` / `Grayscale`), and PDF Page Range (e.g. `1-3, 5`).
- **Job History:** Tracks real status (`ACCEPTED` → `PROCESSING` → `SPOOLED` / `COMPLETED` / `FAILED`).
- **Configurable Server IP:** Easily change the laptop IP and port in **Settings** with a **Test Connection** button.

### Windows Print Backend (`backend/`)
- Built with **Python FastAPI**, **Uvicorn**, **pywin32**, **PyMuPDF**, and **Pillow**.
- Automatically detects the installed `Canon G2010 series` printer.
- Renders PDFs cleanly at 300 DPI and passes per-job settings (copies, paper size, orientation, color) through Windows GDI without changing your default printer settings.
- **Local Network Only:** Blocks external/non-LAN IP addresses (`403 Forbidden`), requires PIN header (`X-Print-PIN`, default `1234`), validates file headers, and deletes temporary uploaded files automatically after printing.
- **Headless & Low Resource:** Runs silently in the background (`start.bat /background`) or automatically on Windows login (`install.bat`).

---

## Project Structure

```text
.
├── backend/                  # Windows FastAPI Print Server (Python)
│   ├── app/
│   │   ├── main.py           # REST API endpoints & web test UI
│   │   ├── printer.py        # Windows Print Spooler & GDI controller
│   │   ├── document_processor.py  # PDF (PyMuPDF) & image (Pillow) rendering
│   │   ├── security.py       # Private LAN guard, PIN auth & file checks
│   │   └── jobs.py           # Print job tracking & temp file cleanup
│   ├── requirements.txt      # Python dependencies
│   ├── start.bat             # Start backend (console or /background)
│   ├── stop.bat              # Stop running backend on port 8765
│   └── install.bat           # Register auto-start on Windows login
│
└── android-app/              # Native Android App (Kotlin + Jetpack Compose)
    └── app/src/main/
        ├── AndroidManifest.xml
        └── java/com/canon/wirelessprint/
            ├── MainActivity.kt               # Navigation & Share Intent receiver
            ├── printservice/                 # Native Android PrintService
            ├── data/                         # Retrofit API, models & settings
            ├── ui/                           # Home, Print, History & Settings screens
            └── util/                         # File caching & PDF thumbnail preview
```

---

## Step-by-Step Setup Guide

### Part 1: Set Up the Windows Laptop (Print Server)

**Requirements:**
- Windows 10 or Windows 11
- Canon PIXMA G2010 connected via USB and able to print normally from Windows
- Python 3.9+ installed (with `python` added to PATH)

**1. Install Python dependencies**
Open a terminal (PowerShell or Command Prompt) inside `backend/`:
```powershell
cd backend
pip install -r requirements.txt
```

**2. Allow port `8765` in Windows Firewall (one-time setup)**
Run **PowerShell as Administrator** and run:
```powershell
New-NetFirewallRule -DisplayName "Canon Print Backend (Port 8765)" -Direction Inbound -LocalPort 8765 -Protocol TCP -Action Allow -Profile Private
```
*(This allows access only on Private Wi-Fi networks, not Public Wi-Fi.)*

**3. Start the print server**
Double-click `backend\start.bat`, or run in terminal:
```cmd
cd backend
start.bat
```
You will see your laptop's local IP address in the console, for example:
`Local Server URL: http://192.168.1.37:8765`

> **Optional — Run silently or on startup:**
> - Run without a console window: `backend\start.bat /background`
> - Stop the server anytime: `backend\stop.bat`
> - Auto-start when you log into Windows: Right-click `backend\install.bat` → **Run as administrator**

---

### Part 2: Set Up the Android Phone

**Requirements:**
- Android 8.0 (API 26) or higher
- Connected to the **same Wi-Fi network** as your Windows laptop

**1. Build the APK**
Open Android Studio on `android-app/` and click **Build APK**, or build from terminal:
```powershell
cd android-app
.\gradlew.bat assembleDebug
```
The generated APK will be at:
`android-app\app\build\outputs\apk\debug\app-debug.apk`

Install it on your phone via USB (`adb install -r app\build\outputs\apk\debug\app-debug.apk`) or copy the `.apk` file to your phone and tap to install.

**2. Connect the app to your laptop**
1. Open **Canon Wireless Print** on your phone.
2. Go to the **Settings** tab.
3. Enter your laptop's Wi-Fi IPv4 address (for example `192.168.1.37`) and port `8765`.
   *(Tip: Run `ipconfig` in Windows CMD to check your laptop's current IPv4 address.)*
4. Tap **Test Connection** → verify it says **Connected Successfully!** → tap **Save Settings**.

**3. Enable System Printing (for GimBooks / Chrome / PDF viewers)**
1. In the app's **Settings** tab, tap **Open Android Print Settings** *(or open Android Settings → Connected devices → Connection preferences → Printing)*.
2. Tap **Canon Wireless Print** and switch it **ON**.
3. Now **Canon PIXMA G2010** will appear directly inside Android's standard Print menu.

---

## Supported Formats

| Format | Direct App / Share | Android System Print |
| :--- | :---: | :---: |
| **PDF** (`.pdf`) | Yes | Yes |
| **JPEG** (`.jpg`, `.jpeg`) | Yes | Yes (rendered as PDF by Android) |
| **PNG** (`.png`) | Yes | Yes (rendered as PDF by Android) |

*(Note: The Android app also allows selecting `.webp` files in its picker; the Windows backend currently accepts `.pdf`, `.jpg`, `.jpeg`, and `.png`.)*

---

## Backend API Quick Reference

All write/status endpoints expect header `X-Print-PIN: 1234` (configurable via the `PRINT_PIN` environment variable on Windows; the Android app sends `1234` automatically).

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Server health, host IP, memory/CPU usage, and Canon detection |
| `GET` | `/api/printers` | List installed Windows printers and capabilities |
| `POST` | `/api/print` | Upload a document (`file`) with `copies`, `orientation`, `paper_size`, `color_mode`, `page_range` |
| `GET` | `/api/jobs` | List recent print jobs |
| `GET` | `/api/jobs/{job_id}` | Poll spooler status for a specific job |

---

## Troubleshooting

- **Phone cannot reach the laptop:**
  - Make sure both your phone and laptop are on the **same Wi-Fi** (and client/AP isolation is turned off on the router).
  - Verify your laptop's IP didn't change after reboot (`ipconfig`) and update it in the app's **Settings** tab.
  - Check that Windows Firewall allows port `8765` on your current network profile (and your Wi-Fi network in Windows is set to **Private**, not Public).
- **Canon G2010 shows "NOT DETECTED":**
  - Ensure the printer USB cable is plugged in, the printer is powered ON, and a test page prints normally from Windows.
- **Jobs succeed in app history, but printer doesn't print:**
  - Open **Printers & scanners** on Windows → **Canon G2010 series** → **Open print queue**, and make sure **"Use Printer Offline"** or **"Pause Printing"** is unchecked.
