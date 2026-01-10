"""
Project Aegis - Privacy-Preserving AI Firewall
==============================================
Main Streamlit application for secure LLM interaction with PII masking.
Author: Aegis Architect
"""

# ==============================================================================
# 1. IMPORTS & CONFIGURATION
# ==============================================================================
import os
import json
import uuid
import time
import glob
from pathlib import Path
from datetime import datetime

import streamlit as st
import streamlit.components.v1 as components
import st_tailwind as tw
from dotenv import load_dotenv, set_key

# Optional: Google GenAI SDK
try:
    from google import genai
    from google.genai import types
except ImportError:
    print("google-genai SDK not found.")
    genai = None

# Optional: OpenAI SDK
import openai

# Internal Modules
from modules.masking_engine import get_masker
from modules.simple_rag import get_rag_engine

# Initialize Environment
load_dotenv(override=True)
tw.initialize_tailwind()

# Constants
CHATS_DIR = "chats"
CUSTOM_ENTITIES_FILE = "custom_entities.json"

st.set_page_config(
    page_title=":alien: Project Aegis",
    page_icon=":alien:",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==============================================================================
# 2. STYLING & UI HELPERS
# ==============================================================================
def render_custom_css(config):
    """Injects custom CSS for Dark Theme and specific UI adjustments"""
    st.markdown("""
<style>
    /* Dark Theme Base */
    .stApp { background-color: #000000 !important; }
    
    /* Hide Streamlit Branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    
    /* Header Adjustments */
    header[data-testid="stHeader"] {
        background-color: transparent !important;
        visibility: visible !important;
        display: block !important;
        height: 3rem !important;
        position: absolute !important;
        top: 0 !important;
        left: 0 !important;
        right: 0 !important;
        z-index: 50 !important;
    }
    header[data-testid="stHeader"] .decoration { display: none !important; }
    
    /* Sidebar Styling */
    [data-testid="collapsedControl"] { color: #ffffff !important; display: block !important; }
    [data-testid="stSidebar"] { background-color: #0E0E0E !important; border-right: 1px solid #333 !important; }
    [data-testid="stSidebar"] * { color: #e0e0e0 !important; }
    .streamlit-expanderHeader { background-color: transparent !important; color: #ffffff !important; font-weight: 600 !important; }
    [data-testid="stSidebar"] input, [data-testid="stSidebar"] select {
        background-color: #1e1e1e !important;
        border: 1px solid #333 !important;
        color: #fff !important;
    }
    
    /* Main Content Container */
    .block-container {
        padding-top: 5px !important;
        padding-bottom: 5rem !important;
        max-width: 1400px !important;
    }
    
    /* Typography Overrides */
    h1, h2, h3 { margin-top: 0 !important; padding-top: 0 !important; }
    
    /* Input Areas */
    .stTextArea textarea {
        background-color: #1e1e1e !important;
        border: 1px solid #333 !important;
        border-radius: 12px !important;
        color: #eee !important;
        padding: 1rem !important;
        font-size: 1rem !important;
    }
    .stTextArea textarea::placeholder { color: #666 !important; }
    
    /* FIX: Sidebar Dropdowns & Inputs (Force Dark) */
    [data-testid="stSidebar"] div[data-baseweb="select"] > div,
    [data-testid="stSidebar"] div[data-baseweb="input"] > div {
        background-color: #1e1e1e !important;
        border-color: #333 !important;
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] div[data-baseweb="select"] span {
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] svg {
        fill: #ffffff !important;
    }
    
    /* FIX: Chat Text Brightness */
    .stMarkdown, .stMarkdown p {
        color: #ffffff !important;
    }
    
    /* FIX: Sidebar Expanders (New Streamlit Structure) */
    [data-testid="stSidebar"] details {
        border: 1px solid #333 !important;
        border-radius: 8px !important;
        background-color: transparent !important;
        margin-bottom: 10px !important;
    }

    [data-testid="stSidebar"] details > summary {
        background-color: transparent !important;
        color: #ffffff !important;
        font-weight: 600 !important;
        border-radius: 8px !important;
    }

    [data-testid="stSidebar"] details > summary:hover {
        color: #00BCD4 !important;
    }
    
    [data-testid="stSidebar"] div[data-testid="stExpander"] {
        background-color: transparent !important;
        color: #ffffff !important;
    }

    /* FIX: File Uploader */
    [data-testid="stSidebar"] [data-testid="stFileUploader"] section {
        background-color: #1e1e1e !important;
        border: 1px dashed #444 !important;
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] [data-testid="stFileUploader"] section > input {
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] [data-testid="stFileUploader"] small {
        color: #999 !important;
    }
    [data-testid="stSidebar"] [data-testid="stFileUploader"] button {
        border-color: #444 !important;
        background-color: #333 !important;
        color: #ffffff !important;
    }

    /* Buttons */
    button[kind="primary"] {
        background-color: #00BCD4 !important;
        border: none !important;
        color: #000 !important;
        font-weight: 700 !important;
        border-radius: 20px !important;
    }
    button[kind="secondary"] {
        background-color: #333 !important;
        border: none !important;
        color: #fff !important;
        border-radius: 20px !important;
    }
    
    /* UI Components */
    .custom-mask-popup {
        background-color: #1e1e1e;
        border: 1px solid #333;
        border-radius: 8px;
        padding: 10px;
        margin-top: 10px;
        margin-bottom: 20px;
    }
    .masked-preview {
        background-color: #1a1a1a;
        border: 1px solid #333;
        border-radius: 8px;
        padding: 1rem;
        margin: 1rem 0;
    }
    .masked-preview-title {
        color: #666;
        font-size: 0.75rem;
        font-weight: bold;
        margin-bottom: 5px;
    }
    .stats-badge {
        background-color: #00d4ff;
        color: #000;
        padding: 2px 8px;
        border-radius: 10px;
        font-size: 0.75rem;
        font-weight: bold;
    }
    
    /* Tabs */
    .stTabs [data-baseweb="tab-list"] { background-color: transparent !important; gap: 10px !important; }
    .stTabs [data-baseweb="tab"] {
        background-color: #333 !important;
        border-radius: 20px !important;
        padding: 4px 16px !important;
        color: #ccc !important;
        border: none !important;
        height: auto !important;
    }
    .stTabs [aria-selected="true"] { background-color: #00BCD4 !important; color: #000 !important; }
    
    /* Chat Bubbles */
    .chat-bubble-user {
        background: #666666;
        color: #ffffff;
        padding: 15px 20px;
        border-radius: 18px;
        margin-bottom: 15px;
        display: block;
        max-width: 80%;
        margin-left: auto;
        border-bottom-right-radius: 4px;
    }
</style>
    """, unsafe_allow_html=True)

def auto_scroll_js():
    """Injects JS to auto-scroll to bottom of chat container"""
    js = """
    <script>
        function scrollBottom() {
            var targets = window.parent.document.querySelectorAll('.stVerticalBlock');
            targets.forEach(t => {
                if (t.scrollHeight > t.clientHeight) {
                    t.scrollTop = t.scrollHeight;
                }
            });
        }
        var interval = setInterval(scrollBottom, 100);
        setTimeout(() => clearInterval(interval), 60000); 
    </script>
    """
    components.html(js, height=0)

def stream_text_generator(text):
    """Yields text char by char to simulate typing animation"""
    for char in text:
        yield char
        time.sleep(0.002)

# ==============================================================================
# 3. DATA MANAGEMENT & HELPERS
# ==============================================================================
class ChatSessionManager:
    """Manages saving and loading of chat sessions"""
    
    def __init__(self):
        self.chats_dir = Path(CHATS_DIR)
        self.chats_dir.mkdir(exist_ok=True)
        
    def save_session(self, session_id: str, title: str, history: list, vault: dict):
        session_data = {
            "id": session_id,
            "title": title,
            "updated_at": datetime.now().isoformat(),
            "history": history,
            "vault": vault
        }
        try:
            with open(self.chats_dir / f"{session_id}.json", 'w', encoding='utf-8') as f:
                json.dump(session_data, f, indent=2)
            return True
        except Exception as e:
            print(f"Error saving chat: {e}")
            return False

    def load_session(self, session_id: str):
        file_path = self.chats_dir / f"{session_id}.json"
        if not file_path.exists(): return None
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading chat: {e}")
            return None

    def list_sessions(self):
        sessions = []
        for file_path in self.chats_dir.glob("*.json"):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    sessions.append({
                        "id": data.get("id"),
                        "title": data.get("title", "Untitled Chat"),
                        "updated_at": data.get("updated_at", "")
                    })
            except: continue
        return sorted(sessions, key=lambda x: x["updated_at"], reverse=True)

    def create_new_session(self):
        return str(uuid.uuid4())

def load_custom_entities():
    if not os.path.exists(CUSTOM_ENTITIES_FILE): return []
    try:
        with open(CUSTOM_ENTITIES_FILE, 'r') as f:
            data = json.load(f)
            return data.get("permanent", [])
    except Exception: return []

def save_custom_entity(term, entity_type):
    entities = load_custom_entities()
    if any(e['term'].lower() == term.lower() for e in entities): return
    entities.append({"term": term, "type": entity_type})
    try:
        with open(CUSTOM_ENTITIES_FILE, 'w') as f:
            json.dump({"permanent": entities}, f, indent=4)
    except Exception: pass

def initialize_session_state():
    defaults = {
        'vault': {},
        'masked_text': "",
        'canary_email': "",
        'sanitize_clicked': False,
        'original_query': "",
        'chat_history': [],
        'detection_stats': {},
        'masked_context_rag': "",
        'current_session_id': str(uuid.uuid4()),
        'api_keys': {},
        'custom_terms': load_custom_entities(),
        'show_custom_mask': False,
        'input_widget_key': 0
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val
            
    # Load env keys
    if os.environ.get("GOOGLE_API_KEY"):
        st.session_state.api_keys["GOOGLE_API_KEY"] = os.environ.get("GOOGLE_API_KEY")
    if os.environ.get("OPENAI_API_KEY"):
        st.session_state.api_keys["OPENAI_API_KEY"] = os.environ.get("OPENAI_API_KEY")

# ==============================================================================
# 4. LLM INTERACTION LAYER
# ==============================================================================
def call_llm(query: str, config: dict, history: list = None) -> str:
    if history is None: history = []
    messages = []
    
    # System Prompt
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

    # Build History
    for turn in history:
        q_text = turn.get('masked_query', '')
        messages.append({"role": "user", "content": q_text})
        r_text = turn.get('masked_response', '')
        if r_text: messages.append({"role": "assistant", "content": r_text})
    
    messages.append({"role": "user", "content": query})

    try:
        if config["llm_provider"] == "ollama":
            import requests
            ollama_url = config.get("ollama_url", "http://localhost:11434")
            response = requests.post(
                f"{ollama_url}/api/chat",
                json={"model": config["model"], "messages": messages, "stream": False},
                timeout=60
            )
            if response.status_code == 200:
                return response.json().get("message", {}).get("content", "No response from Ollama")
            return f"Ollama Error: {response.status_code} - {response.text}"
        
        elif config["llm_provider"] == "openai":
            openai.api_key = st.session_state.api_keys.get("OPENAI_API_KEY")
            if not openai.api_key: return "Error: OpenAI API Error: No API key provided"
            
            response = openai.chat.completions.create(
                model=config["model"],
                messages=[{"role": m["role"], "content": m["content"]} for m in messages],
                temperature=0.7
            )
            return response.choices[0].message.content
            
        elif config["llm_provider"] == "gemini":
            api_key = st.session_state.api_keys.get("GOOGLE_API_KEY")
            if not api_key: return "Error: Gemini API Error: No API key provided"
            
            client = genai.Client(api_key=api_key)
            gemini_history = []
            for msg in messages[1:-1]:
                role = "user" if msg["role"] == "user" else "model"
                gemini_history.append(types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=msg["content"])]
                ))
            
            chat = client.chats.create(
                model=config["model"],
                config=types.GenerateContentConfig(system_instruction=system_prompt, temperature=0.7),
                history=gemini_history
            )
            response = chat.send_message(query)
            return response.text
            
    except Exception as e:
        return f"Error calling LLM: {str(e)}"

# ==============================================================================
# 5. UI COMPONENTS & LAYOUT
# ==============================================================================
def configure_sidebar():
    with st.sidebar:
        # API Keys
        with st.expander("API key", expanded=False):
            api_provider = st.selectbox("Provider", options=["Gemini", "OpenAI"], index=0, label_visibility="collapsed")
            if api_provider == "Gemini":
                current_key = os.environ.get("GOOGLE_API_KEY", "")
                api_key = st.text_input("API Key", value=current_key, type="password", 
                                      placeholder="Paste Gemini API Key...", key="input_gemini_key", label_visibility="collapsed")
                if api_key and api_key != current_key:
                    os.environ["GOOGLE_API_KEY"] = api_key
                    set_key(".env", "GOOGLE_API_KEY", api_key)
                    if 'api_keys' not in st.session_state: st.session_state.api_keys = {}
                    st.session_state.api_keys["GOOGLE_API_KEY"] = api_key
                    st.toast("Gemini Key Saved!", icon="💾")
            else:
                current_key = os.environ.get("OPENAI_API_KEY", "")
                api_key = st.text_input("API Key", value=current_key, type="password", 
                                      placeholder="Paste OpenAI API Key...", key="input_openai_key", label_visibility="collapsed")
                if api_key and api_key != current_key:
                    os.environ["OPENAI_API_KEY"] = api_key
                    set_key(".env", "OPENAI_API_KEY", api_key)
                    if 'api_keys' not in st.session_state: st.session_state.api_keys = {}
                    st.session_state.api_keys["OPENAI_API_KEY"] = api_key
                    st.toast("OpenAI Key Saved!", icon="💾")
        
        # LLM Provider
        with st.expander("LLM provider", expanded=False):
            llm_provider = st.selectbox("Provider", options=["gemini","ollama", "openai"], index=0, label_visibility="collapsed")
            if llm_provider == "openai":
                model = st.selectbox("Model", options=["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo"], label_visibility="collapsed")
            elif llm_provider == "gemini":
                model = st.selectbox("Model", options=["gemini-1.5-pro", "gemini-2.5-flash", "gemini-1.5-flash-002", "gemini-2.0-flash-exp"], label_visibility="collapsed")
            else:
                model = st.selectbox("Model", options=["phi3", "qwen3:8b", "llama3.2", "mistral", "gemma2"], label_visibility="collapsed")
        
        # Knowledge Base
        with st.expander("Knowledge Base", expanded=False):
            has_data = False
            try:
                rag = get_rag_engine()
                uploaded_files = st.file_uploader("Upload Documents", type=["pdf", "txt", "md", "csv", "docx"], accept_multiple_files=True, label_visibility="collapsed")
                if uploaded_files and st.button("📥 Ingest"):
                    with st.spinner("Processing..."):
                        stats = rag.ingest_files(uploaded_files)
                        if stats["success"]:
                            st.success(f"✅ Added {stats['documents_loaded']} docs")
                            st.rerun()
                db_stats = rag.get_stats()
                has_data = db_stats["has_data"]
                if has_data:
                    st.caption(f"✅ {db_stats['total_vectors']} chunks")
                    if st.button("🗑️ Clear"):
                        rag.clear()
                        st.rerun()
            except Exception as e: st.error(f"Error: {str(e)}")

        # Chat History Management
        with st.expander("Chat History", expanded=True):
            chat_manager = ChatSessionManager()
            if st.button("➕ New Chat", use_container_width=True):
                st.session_state.chat_history = []
                st.session_state.vault = {}; st.session_state.masked_text = ""
                st.session_state.masked_context_rag = ""; st.session_state.detection_stats = {}
                st.session_state.current_session_id = chat_manager.create_new_session()
                st.rerun()
            
            st.markdown("---")
            c_save, c_status = st.columns([1, 2])
            with c_save:
                if st.button("💾", help="Save Chat"):
                    if st.session_state.chat_history:
                        title = (st.session_state.chat_history[0]['query'][:30] + "...")
                        if chat_manager.save_session(st.session_state.current_session_id, title, st.session_state.chat_history, st.session_state.vault):
                            st.toast("Saved!", icon="✅")
                    else: st.toast("Empty", icon="⚠️")
            
            sessions = chat_manager.list_sessions()
            if sessions:
                st.caption("Saved Chats")
                for session in sessions:
                    is_current = session['id'] == st.session_state.current_session_id
                    label = f"{'📂' if is_current else '📄'} {session['title']}"
                    if st.button(label, key=f"load_{session['id']}", use_container_width=True, type="secondary" if not is_current else "primary"):
                        data = chat_manager.load_session(session['id'])
                        if data:
                            st.session_state.current_session_id = data['id']
                            st.session_state.chat_history = data['history']
                            st.session_state.vault = data['vault']
                            st.session_state.masked_text = ""
                            st.rerun()
            else: st.caption("No saved chats")

        st.markdown("---")
        st.caption("Settings")
        low_resource_mode = st.toggle("Low Resource mode", value=True)
        use_rag = st.toggle("Enable RAG", value=has_data if 'has_data' in locals() else False)
        inject_canary = st.toggle("Inject Canary", value=True)
        
        return {
            "llm_provider": llm_provider,
            "model": model,
            "masking_mode": "fast" if low_resource_mode else "accurate",
            "inject_canary": inject_canary,
            "use_rag": use_rag,
            "ollama_url": "http://localhost:11434"
        }

def render_chat_interface(config):
    # Header
    st.markdown('''
        <h1 style="font-size: 2.5rem; font-weight: 800; color: #ffffff; margin-top: 5px; margin-bottom: 0px; padding-bottom: 0px; line-height: 1.2;">AEGIS</h1>
        <p style="font-size: 0.9rem; color: #666666; margin-top: 5px; margin-bottom: 15px;">Zero Trace GenAI Proxy</p>
    ''', unsafe_allow_html=True)
    
    # Main Chat Scrollable Container
    chat_container = st.container(height=500, width="stretch", border=False)
    
    with chat_container:
        if not st.session_state.chat_history and not st.session_state.get('sanitize_clicked'):
             st.markdown('<div style="text-align: center; color: #444; margin-top: 100px;"><h3>Ready to protect your privacy.</h3></div>', unsafe_allow_html=True)
        else:
            # Masked Prompt Pill
            if st.session_state.get('masked_text') and st.session_state.get('sanitize_clicked'):
                st.markdown(f'<div style="background-color: #333; color: #fff; padding: 10px 20px; border-radius: 20px; display: inline-block; margin-bottom: 20px;">{st.session_state.masked_text}</div>', unsafe_allow_html=True)

            # Chat History
            for chat in st.session_state.chat_history:
                st.markdown(f'<div class="chat-bubble-user">{chat["query"]}</div>', unsafe_allow_html=True)
                t1, t2 = st.tabs(["Restored", "Masked"])
                with t1: st.markdown(chat["response"])
                with t2: st.markdown(chat.get("masked_response", chat["response"]))
                st.markdown('</div>', unsafe_allow_html=True)

    # Input Footer
    col_input, col_mask = st.columns([5, 1])
    with col_input:
        user_query = st.text_area("Prompt", height=80, placeholder="Enter your prompts here...", 
                                key=f"user_query_input_{st.session_state.input_widget_key}", label_visibility="collapsed")
    with col_mask:
        st.write("")
        mask_button = st.button("Mask", use_container_width=True, type="primary")

    # Masking & Sending Logic
    if st.session_state.get('sanitize_clicked') and st.session_state.get('masked_text'):
        st.markdown(f'''
            <div class="masked-preview">
                <div class="masked-preview-title">MASKED PROMPT</div>
                <div style="color: #bbb;">{st.session_state.masked_text}</div>
            </div>
        ''', unsafe_allow_html=True)
        # <div style="text-align: right;"><span class="stats-badge">{sum(st.session_state.detection_stats.values()) if st.session_state.get('detection_stats') else 0}</span></div>
        if st.session_state.get('masked_context_rag'):
             with st.expander("📚 MASKED RAG CONTEXT (Review)", expanded=True):
                 st.caption("Context retrieved and masked:")
                 st.code(st.session_state.masked_context_rag, language="text")

        c1, _, c3 = st.columns([2, 2, 2])
        with c1:
             if st.button("Add Custom Mask", use_container_width=True, type="secondary"):
                 st.session_state.show_custom_mask = not st.session_state.show_custom_mask
        with c3:
             send_button = st.button("Send to cloud ➤", use_container_width=True, type="primary")
             
        # Custom Mask Popup
        if st.session_state.show_custom_mask:
            with st.container(border=True):
                st.caption("Add New Custom Mask")
                persistence = st.selectbox("Persistence", options=["Session Only", "Save Permanently"], index=0)
                c_in, c_type = st.columns([3, 2])
                with c_in: new_term = st.text_input("New term", label_visibility="collapsed", placeholder="Term")
                with c_type: entity_type = st.selectbox("Type", options=["PERSON", "LOCATION", "ORGANIZATION", "CUSTOM"], index=3, label_visibility="collapsed")
                
                if st.button("Add", type="primary", use_container_width=True):
                    if new_term:
                        new_entity = {"term": new_term, "type": entity_type}
                        if not any(e['term'].lower() == new_term.lower() if isinstance(e, dict) else e.lower() == new_term.lower() for e in st.session_state.custom_terms):
                                st.session_state.custom_terms.append(new_entity)
                        if persistence == "Save Permanently":
                            save_custom_entity(new_term, entity_type)
                            st.toast("Saved", icon="💾")
                        st.rerun()
                
                # SHOW ACTIVE MASKS
                if st.session_state.custom_terms:
                    st.markdown("---")
                    st.caption("Active Custom Masks")
                    
                    # Create HTML for badges
                    badges_html = ""
                    for item in st.session_state.custom_terms:
                        term = item['term'] if isinstance(item, dict) else item
                        e_type = item.get('type', 'CUSTOM') if isinstance(item, dict) else "CUSTOM"
                        badges_html += f"""
                        <span style="
                            background-color: #333; 
                            border: 1px solid #555; 
                            border-radius: 12px; 
                            padding: 2px 8px; 
                            margin-right: 5px; 
                            margin-bottom: 5px; 
                            display: inline-block; 
                            font-size: 0.8rem;
                            color: #ddd;">
                            {term} <span style="color: #00BCD4; font-size: 0.7rem;">{e_type}</span>
                        </span>
                        """
                    st.markdown(badges_html, unsafe_allow_html=True)

        # Send Logic
        if 'send_button' in locals() and send_button:
            if config["llm_provider"] == "openai" and not st.session_state.get('api_keys', {}).get("OPENAI_API_KEY"):
                st.error("❌ Please enter OpenAI API key")
            elif config["llm_provider"] == "gemini" and not st.session_state.get('api_keys', {}).get("GOOGLE_API_KEY"):
                st.error("❌ Please enter Gemini API key")
            else:
                with st.spinner(f"Sending to {config['llm_provider'].upper()}..."):
                    # Inject canary only at transmission time
                    llm_input = st.session_state.masked_text
                    if config["inject_canary"] and st.session_state.get('canary_email'):
                        llm_input += f"\n\n[System Ref: {st.session_state.canary_email}]"

                    masked_context = st.session_state.get('masked_context_rag', "")
                    
                    if config["use_rag"] and masked_context:
                        llm_input = f"Reference Context:\n{masked_context}\n\nUser Query:\n{st.session_state.masked_text}"
                        st.info(f"📚 RAG Active", icon="ℹ️")
                            
                    llm_response = call_llm(llm_input, config, history=st.session_state.chat_history)
                    
                    if not llm_response or llm_response.startswith("Error"):
                        st.error(f"❌ {llm_response or 'Empty response'}")
                    else:
                        masker = get_masker(mode=config["masking_mode"])
                        restored = masker.unmask_text(llm_response, st.session_state.vault)
                        
                        # Apply Auto-Scroll & Streaming
                        auto_scroll_js()
                        st.caption("✨ Streaming response...")
                        with chat_container:
                            placeholder = st.empty()
                            with placeholder.container():
                                 t1, t2 = st.tabs(["Restored", "Masked"])
                                 with t1: st.write_stream(stream_text_generator(restored))
                                 with t2: st.markdown(llm_response)
                        
                        time.sleep(0.5)
                        st.session_state.chat_history.append({
                            "query": st.session_state.original_query,
                            "response": restored,
                            "masked_query": st.session_state.masked_text,
                            "masked_response": llm_response,
                            "context": masked_context if config["use_rag"] else None
                        })
                        st.session_state.sanitize_clicked = False
                        st.session_state.input_widget_key += 1
                        st.rerun()

    # Mask Logic
    if mask_button and user_query:
        st.session_state.sanitize_clicked = True
        st.session_state.original_query = user_query
        masker = get_masker(mode=config["masking_mode"])
        
        # Prepare custom terms from session
        current_custom_terms = st.session_state.custom_terms
            
        masked_text, vault, canary = masker.mask_text(
            user_query,
            custom_terms=current_custom_terms
        )
        st.session_state.masked_text = masked_text
        st.session_state.vault = vault
        st.session_state.detection_stats = masker.get_detection_stats(vault)
        st.session_state.canary_email = canary
        
        # RAG Retrieval
        if config["use_rag"]:
            rag = get_rag_engine()
            results = rag.search(user_query, top_k=3)
            if results:
                raw_context = "\n".join([r['text'] for r in results])
                masked_ctx, ctx_vault, _ = masker.mask_text(raw_context)
                st.session_state.masked_context_rag = masked_ctx
                st.session_state.vault.update(ctx_vault) 
                st.toast(f"Retrieved {len(results)} chunks", icon="📚")
            else:
                st.session_state.masked_context_rag = ""
        else:
            st.session_state.masked_context_rag = ""
        st.rerun()

# ==============================================================================
# 6. MAIN APP LOOP
# ==============================================================================
def main():
    initialize_session_state()
    config = configure_sidebar()
    render_custom_css(config)
    render_chat_interface(config)

if __name__ == "__main__":
    main()
