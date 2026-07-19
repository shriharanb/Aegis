"""
Project Aegis - Flask API Server
=================================
REST API backend wrapping existing Python modules.
Serves the HTML/Tailwind/JS frontend.
Author: Aegis Architect
"""

import os
import json
import uuid
import time
from pathlib import Path
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory, send_file
from flask_cors import CORS
from dotenv import load_dotenv, set_key
import webbrowser
from threading import Timer

def open_browser():
    webbrowser.open("http://localhost:5000")

# Load environment variables
load_dotenv(override=True)

# Internal Modules
from modules.masking_engine import get_masker
from modules.simple_rag import get_rag_engine

# Optional: Google GenAI SDK
try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None

# Optional: OpenAI SDK
try:
    import openai
except ImportError:
    openai = None

# ==============================================================================
# APP SETUP
# ==============================================================================
app = Flask(__name__, static_folder='frontend', static_url_path='')
CORS(app)

CHATS_DIR = "chats"
CUSTOM_ENTITIES_FILE = "custom_entities.json"
UPLOAD_DIR = "data/uploads"
Path(CHATS_DIR).mkdir(exist_ok=True)
Path(UPLOAD_DIR).mkdir(parents=True, exist_ok=True)

# In-memory session state (per-server instance)
app_state = {
    "vault": {},
    "masked_text": "",
    "canary_email": "",
    "original_query": "",
    "detection_stats": {},
    "masked_context_rag": "",
    "current_session_id": str(uuid.uuid4()),
    "settings": {
        "llm_provider": "gemini",
        "model": "gemini-2.0-flash",
        "masking_mode": "fast",
        "inject_canary": True,
        "use_rag": False,
        "ollama_url": "http://localhost:11434"
    },
    "api_keys": {
        "GOOGLE_API_KEY": os.environ.get("GOOGLE_API_KEY", ""),
        "OPENAI_API_KEY": os.environ.get("OPENAI_API_KEY", "")
    },
    "custom_terms": [],
    "chat_history": []
}

# Load custom entities on startup
def load_custom_entities():
    if not os.path.exists(CUSTOM_ENTITIES_FILE):
        return []
    try:
        with open(CUSTOM_ENTITIES_FILE, 'r') as f:
            data = json.load(f)
            return data.get("permanent", [])
    except Exception:
        return []

app_state["custom_terms"] = load_custom_entities()

# ==============================================================================
# LLM INTERACTION
# ==============================================================================
def call_llm(query: str, settings: dict, history: list = None) -> str:
    if history is None:
        history = []
    messages = []

    system_prompt = """You are a helpful AI assistant working with a privacy-preserving system.
IMPORTANT INSTRUCTIONS:
1. You will receive messages containing placeholder tags like [PERSON_1], [LOCATION_1], etc.
2. These placeholders represent REAL values that have been masked for privacy.
3. TREAT these placeholders AS IF they are the actual names/values.
4. COMPLETE the user's task using these placeholders in your response.
5. DO NOT refuse to help because of placeholders.
6. DO NOT create new placeholder tags.
"""
    messages.append({"role": "system", "content": system_prompt})

    for turn in history:
        q_text = turn.get('masked_query', '')
        messages.append({"role": "user", "content": q_text})
        r_text = turn.get('masked_response', '')
        if r_text:
            messages.append({"role": "assistant", "content": r_text})

    messages.append({"role": "user", "content": query})

    try:
        if settings["llm_provider"] == "ollama":
            import requests as req
            ollama_url = settings.get("ollama_url", "http://localhost:11434")
            try:
                response = req.post(
                    f"{ollama_url}/api/chat",
                    json={"model": settings["model"], "messages": messages, "stream": False},
                    timeout=120
                )
                if response.status_code == 200:
                    return response.json().get("message", {}).get("content", "No response from Ollama")
                elif response.status_code == 404:
                    return f"Error: Model '{settings['model']}' not found. Run: ollama pull {settings['model']}"
                return f"Error: Ollama returned status {response.status_code}: {response.text[:200]}"
            except req.exceptions.ConnectionError:
                return f"Error: Cannot connect to Ollama at {ollama_url}. Is Ollama running? Start it with: ollama serve"
            except req.exceptions.Timeout:
                return f"Error: Ollama request timed out after 120s. The model may be loading or too slow."
            except Exception as e:
                return f"Error: Ollama request failed: {str(e)}"

        elif settings["llm_provider"] == "openai":
            if not openai:
                return "Error: OpenAI SDK not installed"
            openai.api_key = app_state["api_keys"].get("OPENAI_API_KEY")
            if not openai.api_key:
                return "Error: OpenAI API Error: No API key provided"
            response = openai.chat.completions.create(
                model=settings["model"],
                messages=[{"role": m["role"], "content": m["content"]} for m in messages],
                temperature=0.7
            )
            return response.choices[0].message.content

        elif settings["llm_provider"] == "gemini":
            api_key = app_state["api_keys"].get("GOOGLE_API_KEY")
            if not api_key:
                return "Error: Gemini API Error: No API key provided"
            if not genai:
                return "Error: google-genai SDK not installed"

            client = genai.Client(api_key=api_key)
            gemini_history = []
            for msg in messages[1:-1]:
                role = "user" if msg["role"] == "user" else "model"
                gemini_history.append(types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=msg["content"])]
                ))

            chat = client.chats.create(
                model=settings["model"],
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.7
                ),
                history=gemini_history
            )
            response = chat.send_message(query)
            return response.text

    except Exception as e:
        return f"Error calling LLM: {str(e)}"

# ==============================================================================
# ROUTES: Static Frontend
# ==============================================================================
@app.route('/')
def serve_index():
    return send_file('frontend/index.html')

@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory('frontend', path)

# ==============================================================================
# HELPER: Count entities from masked text
# ==============================================================================
import re as _re

def count_entities_in_text(text):
    """Count masked entities by type from [TYPE_N] tags in text."""
    tags = _re.findall(r'\[([A-Z_]+?)_\d+\]', text)
    stats = {}
    for tag in tags:
        if tag == 'CANARY':
            continue
        stats[tag] = stats.get(tag, 0) + 1
    return stats

# ==============================================================================
# ROUTES: Masking
# ==============================================================================
@app.route('/api/mask', methods=['POST'])
def mask_text():
    data = request.json
    text = data.get('text', '')
    if not text:
        return jsonify({"error": "No text provided"}), 400

    masker = get_masker(mode=app_state["settings"]["masking_mode"])
    custom_terms = app_state["custom_terms"]

    masked_text, vault, canary = masker.mask_text(text, custom_terms=custom_terms)

    # Count entities from the ACTUAL masked text (not vault)
    stats = count_entities_in_text(masked_text)

    # Store in state
    app_state["masked_text"] = masked_text
    app_state["vault"] = vault
    app_state["canary_email"] = canary
    app_state["original_query"] = text
    app_state["detection_stats"] = stats

    # RAG retrieval
    rag_context = ""
    if app_state["settings"]["use_rag"]:
        try:
            rag = get_rag_engine()
            results = rag.search(text, top_k=5)
            if results:
                raw_context = "\n".join([r['text'] for r in results])
                # Pass custom_terms so custom masks apply to RAG too
                masked_ctx, ctx_vault, _ = masker.mask_text(raw_context, custom_terms=custom_terms)
                rag_context = masked_ctx
                app_state["vault"].update(ctx_vault)
        except Exception as e:
            rag_context = f"RAG Error: {str(e)}"

    app_state["masked_context_rag"] = rag_context

    return jsonify({
        "masked_text": masked_text,
        "vault_size": len(vault),
        "stats": stats,
        "entity_count": sum(stats.values()) if stats else 0,
        "canary": canary,
        "rag_context": rag_context
    })

# ==============================================================================
# ROUTES: Send to LLM
# ==============================================================================
@app.route('/api/send', methods=['POST'])
def send_to_llm():
    data = request.json
    masked_text = data.get('masked_text', app_state.get("masked_text", ""))
    if not masked_text:
        return jsonify({"error": "No masked text to send"}), 400

    settings = app_state["settings"]

    # Inject canary
    llm_input = masked_text
    if settings["inject_canary"] and app_state.get("canary_email"):
        llm_input += f"\n\n[System Ref: {app_state['canary_email']}]"

    # RAG context
    masked_context = app_state.get("masked_context_rag", "")
    if settings["use_rag"] and masked_context:
        llm_input = f"Reference Context:\n{masked_context}\n\nUser Query:\n{masked_text}"

    # Call LLM
    llm_response = call_llm(llm_input, settings, history=app_state["chat_history"])

    if not llm_response or llm_response.startswith("Error"):
        return jsonify({"error": llm_response or "Empty response from LLM"}), 500

    # Unmask
    masker = get_masker(mode=settings["masking_mode"])
    restored = masker.unmask_text(llm_response, app_state["vault"])

    # Append to history
    app_state["chat_history"].append({
        "query": app_state.get("original_query", masked_text),
        "response": restored,
        "masked_query": masked_text,
        "masked_response": llm_response,
        "context": masked_context if settings["use_rag"] else None,
        "timestamp": datetime.now().isoformat()
    })

    return jsonify({
        "masked_response": llm_response,
        "restored_response": restored
    })

# ==============================================================================
# ROUTES: Chat Sessions
# ==============================================================================
@app.route('/api/sessions', methods=['GET'])
def list_sessions():
    sessions = []
    chats_path = Path(CHATS_DIR)
    for file_path in chats_path.glob("*.json"):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                sessions.append({
                    "id": data.get("id"),
                    "title": data.get("title", "Untitled Chat"),
                    "updated_at": data.get("updated_at", "")
                })
        except:
            continue
    sessions.sort(key=lambda x: x["updated_at"], reverse=True)
    return jsonify({"sessions": sessions})

@app.route('/api/sessions/new', methods=['POST'])
def new_session():
    new_id = str(uuid.uuid4())
    app_state["chat_history"] = []
    app_state["vault"] = {}
    app_state["masked_text"] = ""
    app_state["masked_context_rag"] = ""
    app_state["detection_stats"] = {}
    app_state["current_session_id"] = new_id
    return jsonify({"session_id": new_id})

@app.route('/api/sessions/<session_id>', methods=['GET'])
def load_session(session_id):
    file_path = Path(CHATS_DIR) / f"{session_id}.json"
    if not file_path.exists():
        return jsonify({"error": "Session not found"}), 404
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        app_state["current_session_id"] = data["id"]
        app_state["chat_history"] = data.get("history", [])
        app_state["vault"] = data.get("vault", {})
        app_state["masked_text"] = ""
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/sessions/<session_id>', methods=['POST'])
def save_session(session_id):
    if not app_state["chat_history"]:
        return jsonify({"error": "No chat history to save"}), 400

    title = app_state["chat_history"][0].get("query", "Untitled")[:40] + "..."
    session_data = {
        "id": session_id,
        "title": title,
        "updated_at": datetime.now().isoformat(),
        "history": app_state["chat_history"],
        "vault": app_state["vault"]
    }
    try:
        with open(Path(CHATS_DIR) / f"{session_id}.json", 'w', encoding='utf-8') as f:
            json.dump(session_data, f, indent=2)
        return jsonify({"success": True, "title": title})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/sessions/<session_id>', methods=['DELETE'])
def delete_session(session_id):
    file_path = Path(CHATS_DIR) / f"{session_id}.json"
    if file_path.exists():
        file_path.unlink()
    return jsonify({"success": True})

# ==============================================================================
# ROUTES: Settings
# ==============================================================================
@app.route('/api/settings', methods=['GET'])
def get_settings():
    return jsonify({
        "settings": app_state["settings"],
        "api_keys": {
            "GOOGLE_API_KEY": bool(app_state["api_keys"].get("GOOGLE_API_KEY")),
            "OPENAI_API_KEY": bool(app_state["api_keys"].get("OPENAI_API_KEY"))
        },
        "current_session_id": app_state["current_session_id"]
    })

@app.route('/api/settings', methods=['POST'])
def update_settings():
    data = request.json

    # Update settings
    if "settings" in data:
        for key, val in data["settings"].items():
            if key in app_state["settings"]:
                app_state["settings"][key] = val

    # Update API keys
    if "api_keys" in data:
        for key, val in data["api_keys"].items():
            if val:
                app_state["api_keys"][key] = val
                os.environ[key] = val
                try:
                    set_key(".env", key, val)
                except:
                    pass

    return jsonify({"success": True})

# ==============================================================================
# ROUTES: RAG / Knowledge Base
# ==============================================================================
@app.route('/api/rag/stats', methods=['GET'])
def rag_stats():
    try:
        rag = get_rag_engine()
        stats = rag.get_stats()
        return jsonify(stats)
    except Exception as e:
        return jsonify({"error": str(e), "has_data": False, "total_vectors": 0})

@app.route('/api/rag/upload', methods=['POST'])
def rag_upload():
    if 'files' not in request.files:
        return jsonify({"error": "No files provided"}), 400

    files = request.files.getlist('files')
    if not files:
        return jsonify({"error": "Empty file list"}), 400

    try:
        rag = get_rag_engine()

        # Save files temporarily and create file-like objects
        class FileWrapper:
            def __init__(self, file_storage):
                self.name = file_storage.filename
                self._data = file_storage.read()
                file_storage.seek(0)
            def seek(self, pos):
                pass  # Data is already in memory, seek is a no-op
            def read(self):
                return self._data
            def getvalue(self):
                return self._data

        wrapped = [FileWrapper(f) for f in files]
        stats = rag.ingest_files(wrapped)

        return jsonify(stats)
    except Exception as e:
        return jsonify({"error": str(e), "success": False}), 500

@app.route('/api/rag/clear', methods=['POST'])
def rag_clear():
    try:
        rag = get_rag_engine()
        rag.clear()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ==============================================================================
# ROUTES: Custom Masks
# ==============================================================================
@app.route('/api/custom-masks', methods=['GET'])
def get_custom_masks():
    return jsonify({"masks": app_state["custom_terms"]})

@app.route('/api/custom-masks', methods=['POST'])
def add_custom_mask():
    data = request.json
    term = data.get("term", "").strip()
    entity_type = data.get("type", "CUSTOM")
    persist = data.get("persist", False)

    if not term:
        return jsonify({"error": "No term provided"}), 400

    new_entity = {"term": term, "type": entity_type}

    # Check duplicates
    if not any(e['term'].lower() == term.lower() for e in app_state["custom_terms"]):
        app_state["custom_terms"].append(new_entity)

    # Persist if requested
    if persist:
        try:
            entities = load_custom_entities()
            if not any(e['term'].lower() == term.lower() for e in entities):
                entities.append(new_entity)
            with open(CUSTOM_ENTITIES_FILE, 'w') as f:
                json.dump({"permanent": entities}, f, indent=4)
        except Exception:
            pass

    return jsonify({"success": True, "masks": app_state["custom_terms"]})

@app.route('/api/custom-masks', methods=['DELETE'])
def clear_custom_masks():
    app_state["custom_terms"] = load_custom_entities()  # Reset to permanent only
    return jsonify({"success": True, "masks": app_state["custom_terms"]})

# ==============================================================================
# ROUTES: Chat History (in-memory)
# ==============================================================================
@app.route('/api/chat-history', methods=['GET'])
def get_chat_history():
    return jsonify({"history": app_state["chat_history"]})

@app.route('/api/chat-history', methods=['DELETE'])
def clear_chat_history():
    app_state["chat_history"] = []
    app_state["vault"] = {}
    app_state["masked_text"] = ""
    return jsonify({"success": True})

# ==============================================================================
# MAIN
# ==============================================================================
if __name__ == '__main__':
    print("\n" + "="*60)
    print("  AEGIS - Zero Trace GenAI Proxy")
    print("  Open: http://localhost:5000")
    print("="*60 + "\n")
    Timer(1.5, open_browser).start()
    app.run(host="127.0.0.1", port=5000, debug=False)




    