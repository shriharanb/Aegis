# 🛡️ PROJECT AEGIS
### Zero-Trace Privacy Firewall for GenAI

**Project AEGIS** is a portable, privacy-preserving proxy that allows users to interact with powerful Cloud LLMs (like GPT-4 or Gemini) without ever exposing Personal Identifiable Information (PII). It acts as a middleware layer that detects, masks, and vaults sensitive data *locally* before it leaves your device.

---

## Key Features

*   **🔒 Intelligent PII Masking**:
    *   **Dual Mode Engine**:
        *   `Fast Mode`: Microsoft Presidio + Regex (Real-time).
        *   `Accurate Mode`: GLiNER Neural Network (Deep entity extraction).
    *   **Vault System**: Reversible anonymization. Real data is stored locally in a secure vault key-value pair; the Cloud LLM only sees aliases like `[PERSON_1]` or `[LOC_2]`.
*   **📚 USB-Portable RAG**:
    *   Built-in **SimpleRAG** engine that runs entirely offline.
    *   Vector store saves to disk (`/data`), making it perfect for USB drive deployment.
    *   Supports `PDF`, `DOCX`, `TXT`, `CSV`.
*   **☁️ Multi-Provider Support**:
    *   **Google Gemini** (Flash 2.0, Pro 1.5)
    *   **OpenAI** (GPT-4o, GPT-3.5)
    *   **Ollama** (Local LLMs via API)
*   **🎨 Cyber-Aesthetic UI**:
    *   Built with **Flask** + **HTML/Tailwind CSS/JavaScript**.
    *   Features smooth typing animations, dark mode, and real-time masking feedback.
*   **🔌 Completely Portable**:
    *   Designed to run from a USB stick without system installation (using portable Python/Ollama).

---

## Technology Stack

| Component | Technology |
| :--- | :--- |
| **Frontend** | Flask, HTML, TailwindCSS (CDN), Vanilla JS |
| **PII Detection** | Microsoft Presidio, GLiNER, Spacy |
| **Data Generation** | Faker (Synthetic Data) |
| **Vector Database** | Local FAISS-style storage (JSON/Pickle/Numpy) |
| **Embeddings** | Sentence-Transformers (`all-MiniLM-L6-v2`) |
| **Parser** | PyMuPDF (PDF), python-docx (DOCX) |

---

## Project Structure

```text
H:/AEGIS_USB/
├── app.py                  # Main Application Entry Point
├── requirements.txt        # Optimized Dependencies
├── launch_aegis.bat        # One-click startup script
│
├── modules/                # Core Logic Modules
│   ├── masking_engine.py   # PII Detection & Vault Logic
│   └── simple_rag.py       # Local RAG & Vector Store
│
├── data/                   # Local Storage
│   └── simple_rag/         # Vector Embeddings & Index
│
├── chats/                  # Saved JSON Chat Histories
└── custom_entities.json    # User-defined permanent masks
```

---

## Setup & Installation

### Prerequisites
*   Python 3.10+
*   (Optional) Ollama for local LLM support

### 1. Installation
Install the required dependencies:
```bash
pip install -r requirements.txt
```

### 2. Configuration
Create a `.env` file in the root directory (optional, or enter keys in the UI):
```env
# Optional - can be set in UI
GOOGLE_API_KEY=your_gemini_key
OPENAI_API_KEY=your_openai_key
```

### 3. Running the App
```bash
python server.py
```
*Or simply double-click `launch_aegis.bat` — it auto-opens http://localhost:5000.*

---

## How It Works

1.  **Input**: User types a prompt (e.g., *"Draft an email to Arjun at arjun@google.com"*).
2.  **Masking**: The engine detects "Arjun" (PERSON) and "arjun@google.com" (EMAIL).
3.  **Vaulting**:
    *   `[PERSON_1]` -> "Arjun"
    *   `[EMAIL_1]` -> "arjun@google.com"
    *   *Stored locally in `st.session_state`*
4.  **Transmission**: The LLM receives: *"Draft an email to [PERSON_1] at [EMAIL_1]"*.
5.  **Response**: LLM generates a draft using the placeholders.
6.  **Unmasking**: The app receives the text, looks up the tags in the local Vault, and restores the original names for the user's eyes only.

---

## Privacy Note
**Project AEGIS** is designed to minimize data exposure.
*   **API Keys** are stored in your local session/environment variables.
*   **Chat History** is saved locally in the `chats/` directory.
*   **No external tracking** servers are used.

*Created by Axon team*
