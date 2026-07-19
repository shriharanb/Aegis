/**
 * AEGIS — Frontend Application Logic
 * ====================================
 * Handles all UI interactions, API calls, and state management.
 */

// ==============================================================================
// STATE
// ==============================================================================
const State = {
    maskedText: '',
    vault: {},
    originalQuery: '',
    entityCount: 0,
    stats: {},
    canary: '',
    ragContext: '',
    chatHistory: [],
    currentSessionId: '',
    isMasked: false,
    isLoading: false,
    sidebarOpen: false,
    settings: {
        llm_provider: 'gemini',
        model: 'gemini-2.0-flash',
        masking_mode: 'fast',
        inject_canary: true,
        use_rag: false,
        ollama_url: 'http://localhost:11434'
    }
};

// Model options per provider
const MODEL_OPTIONS = {
    gemini: ['gemini-2.0-flash', 'gemini-1.5-pro', 'gemini-2.5-flash', 'gemini-1.5-flash-002', 'gemini-2.0-flash-exp'],
    openai: ['gpt-4o', 'gpt-4o-mini', 'gpt-4-turbo', 'gpt-3.5-turbo'],
    ollama: ['phi3', 'qwen3:8b', 'llama3.2', 'mistral', 'gemma2']
};

// ==============================================================================
// DOM ELEMENTS
// ==============================================================================
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const DOM = {
    sidebar: $('#sidebar'),
    sidebarToggle: $('#sidebarToggle'),
    sidebarOverlay: $('#sidebarOverlay'),
    mobileSidebarToggle: $('#mobileSidebarToggle'),
    chatArea: $('#chatArea'),
    chatMessages: $('#chatMessages'),
    welcomeScreen: $('#welcomeScreen'),
    promptInput: $('#promptInput'),
    maskBtn: $('#maskBtn'),
    maskPreview: $('#maskPreview'),
    maskedTextDisplay: $('#maskedTextDisplay'),
    entityBadge: $('#entityBadge'),
    sendBtn: $('#sendBtn'),
    addCustomMaskBtn: $('#addCustomMaskBtn'),
    customMaskInline: $('#customMaskInline'),
    customMaskTerm: $('#customMaskTerm'),
    addCustomMaskConfirm: $('#addCustomMaskConfirm'),
    ragPreviewSection: $('#ragPreviewSection'),
    ragPreviewToggle: $('#ragPreviewToggle'),
    ragPreviewArrow: $('#ragPreviewArrow'),
    ragPreviewContent: $('#ragPreviewContent'),
    ragChunksBadge: $('#ragChunksBadge'),
    entityStatsRow: $('#entityStatsRow'),
    customMaskPersist: $('#customMaskPersist'),
    customMaskTypeSidebar: $('#customMaskTypeSidebar'),
    activeCustomMasksList: $('#activeCustomMasksList'),
    loadingOverlay: $('#loadingOverlay'),
    loadingText: $('#loadingText'),
    toast: $('#toast'),
    toastIcon: $('#toastIcon'),
    toastMessage: $('#toastMessage'),
    // Sidebar elements
    apiProvider: $('#apiProvider'),
    apiKeyInput: $('#apiKeyInput'),
    saveApiKey: $('#saveApiKey'),
    llmProvider: $('#llmProvider'),
    llmModel: $('#llmModel'),
    toggleLowResource: $('#toggleLowResource'),
    toggleRAG: $('#toggleRAG'),
    toggleCanary: $('#toggleCanary'),
    ragFileInput: $('#ragFileInput'),
    ragUploadBtn: $('#ragUploadBtn'),
    ragIngestBtn: $('#ragIngestBtn'),
    ragFileList: $('#ragFileList'),
    ragStats: $('#ragStats'),
    ragChunkCount: $('#ragChunkCount'),
    ragClearBtn: $('#ragClearBtn'),
    newChatBtn: $('#newChatBtn'),
    saveChatBtn: $('#saveChatBtn'),
    sessionList: $('#sessionList'),
};

// ==============================================================================
// API LAYER
// ==============================================================================
const API = {
    async mask(text) {
        const res = await fetch('/api/mask', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text })
        });
        return res.json();
    },

    async send(maskedText) {
        const res = await fetch('/api/send', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ masked_text: maskedText })
        });
        if (!res.ok) {
            const err = await res.json();
            throw new Error(err.error || 'Server error');
        }
        return res.json();
    },

    async getSettings() {
        const res = await fetch('/api/settings');
        return res.json();
    },

    async updateSettings(data) {
        const res = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        return res.json();
    },

    async listSessions() {
        const res = await fetch('/api/sessions');
        return res.json();
    },

    async newSession() {
        const res = await fetch('/api/sessions/new', { method: 'POST' });
        return res.json();
    },

    async loadSession(id) {
        const res = await fetch(`/api/sessions/${id}`);
        return res.json();
    },

    async saveSession(id) {
        const res = await fetch(`/api/sessions/${id}`, { method: 'POST' });
        return res.json();
    },

    async deleteSession(id) {
        const res = await fetch(`/api/sessions/${id}`, { method: 'DELETE' });
        return res.json();
    },

    async ragStats() {
        const res = await fetch('/api/rag/stats');
        return res.json();
    },

    async ragUpload(files) {
        const form = new FormData();
        files.forEach(f => form.append('files', f));
        const res = await fetch('/api/rag/upload', { method: 'POST', body: form });
        return res.json();
    },

    async ragClear() {
        const res = await fetch('/api/rag/clear', { method: 'POST' });
        return res.json();
    },

    async addCustomMask(term, type, persist) {
        const res = await fetch('/api/custom-masks', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ term, type, persist })
        });
        return res.json();
    },

    async getChatHistory() {
        const res = await fetch('/api/chat-history');
        return res.json();
    },

    async clearChatHistory() {
        const res = await fetch('/api/chat-history', { method: 'DELETE' });
        return res.json();
    },

    async getCustomMasks() {
        const res = await fetch('/api/custom-masks');
        return res.json();
    }
};

// ==============================================================================
// TOAST NOTIFICATIONS
// ==============================================================================
function showToast(message, icon = '✅', duration = 3000) {
    DOM.toastIcon.textContent = icon;
    DOM.toastMessage.textContent = message;
    DOM.toast.classList.remove('hidden');
    setTimeout(() => DOM.toast.classList.add('hidden'), duration);
}

// ==============================================================================
// LOADING OVERLAY
// ==============================================================================
function showLoading(text = 'Processing...') {
    DOM.loadingText.textContent = text;
    DOM.loadingOverlay.classList.remove('hidden');
    DOM.loadingOverlay.classList.add('flex');
    State.isLoading = true;
}

function hideLoading() {
    DOM.loadingOverlay.classList.add('hidden');
    DOM.loadingOverlay.classList.remove('flex');
    State.isLoading = false;
}

// ==============================================================================
// SIDEBAR
// ==============================================================================
function toggleSidebar() {
    State.sidebarOpen = !State.sidebarOpen;
    if (State.sidebarOpen) {
        DOM.sidebar.classList.remove('sidebar-collapsed');
        DOM.sidebar.classList.add('sidebar-expanded');
        DOM.sidebarOverlay.classList.remove('hidden');
    } else {
        DOM.sidebar.classList.add('sidebar-collapsed');
        DOM.sidebar.classList.remove('sidebar-expanded');
        DOM.sidebarOverlay.classList.add('hidden');
    }
}

function initSidebarSections() {
    $$('.section-toggle').forEach(btn => {
        btn.addEventListener('click', () => {
            const sectionId = btn.dataset.section;
            const body = $(`#section-${sectionId}`);
            const arrow = btn.querySelector('.section-arrow');

            if (body.classList.contains('hidden')) {
                body.classList.remove('hidden');
                arrow.classList.add('rotated');
            } else {
                body.classList.add('hidden');
                arrow.classList.remove('rotated');
            }
        });
    });
}

// ==============================================================================
// MODEL DROPDOWN
// ==============================================================================
function updateModelOptions(provider) {
    const models = MODEL_OPTIONS[provider] || [];
    DOM.llmModel.innerHTML = '';
    models.forEach(m => {
        const opt = document.createElement('option');
        opt.value = m;
        opt.textContent = m;
        DOM.llmModel.appendChild(opt);
    });
}

// ==============================================================================
// PROMPT INPUT — Auto Resize
// ==============================================================================
function autoResizeTextarea() {
    DOM.promptInput.style.height = 'auto';
    DOM.promptInput.style.height = Math.min(DOM.promptInput.scrollHeight, 120) + 'px';
}

// ==============================================================================
// MASK FLOW
// ==============================================================================
async function handleMask() {
    const text = DOM.promptInput.value.trim();
    if (!text) return;

    showLoading('Masking PII...');

    try {
        const result = await API.mask(text);

        State.maskedText = result.masked_text;
        State.entityCount = result.entity_count;
        State.stats = result.stats;
        State.canary = result.canary;
        State.ragContext = result.rag_context || '';
        State.originalQuery = text;
        State.isMasked = true;

        // Update masked text display
        DOM.maskedTextDisplay.textContent = result.masked_text;
        DOM.entityBadge.textContent = result.entity_count;
        DOM.maskPreview.classList.remove('hidden');

        // Entity stats breakdown
        renderEntityStats(result.stats);

        // RAG preview
        if (State.ragContext) {
            DOM.ragPreviewSection.classList.remove('hidden');
            DOM.ragPreviewContent.textContent = State.ragContext;
            // Count chunks (separated by double newlines)
            const chunkCount = State.ragContext.split('\n\n').filter(c => c.trim()).length;
            DOM.ragChunksBadge.textContent = `${chunkCount} chunk${chunkCount !== 1 ? 's' : ''}`;
            // Auto-expand the RAG preview so user can review
            DOM.ragPreviewContent.classList.remove('hidden');
            DOM.ragPreviewArrow.style.transform = 'rotate(90deg)';
        } else {
            DOM.ragPreviewSection.classList.add('hidden');
        }

        showToast(`Masked ${result.entity_count} entities`, '🛡️');
    } catch (err) {
        showToast('Error masking text: ' + err.message, '❌');
    } finally {
        hideLoading();
    }
}

function renderEntityStats(stats) {
    if (!stats || Object.keys(stats).length === 0) {
        DOM.entityStatsRow.classList.add('hidden');
        return;
    }
    DOM.entityStatsRow.classList.remove('hidden');
    DOM.entityStatsRow.innerHTML = Object.entries(stats)
        .map(([type, count]) => {
            const colors = {
                'PERSON': 'bg-blue-500/20 text-blue-300',
                'EMAIL': 'bg-purple-500/20 text-purple-300',
                'LOCATION': 'bg-green-500/20 text-green-300',
                'ORGANIZATION': 'bg-yellow-500/20 text-yellow-300',
                'PHONE': 'bg-red-500/20 text-red-300',
                'DATE': 'bg-orange-500/20 text-orange-300',
                'CUSTOM': 'bg-teal-500/20 text-teal-300',
            };
            const color = colors[type] || 'bg-gray-500/20 text-gray-300';
            return `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold ${color}">${type} <span class="font-bold">×${count}</span></span>`;
        }).join('');
}

// ==============================================================================
// SEND TO LLM
// ==============================================================================
async function handleSend() {
    if (!State.maskedText || State.isLoading) return;

    showLoading(`Sending to ${State.settings.llm_provider.toUpperCase()}...`);

    // Store originals before reset
    const originalQuery = State.originalQuery;
    const maskedQuery = State.maskedText;
    const ragCtx = State.ragContext;

    // Show user message with original query (not masked)
    const userBubbleId = 'user-' + Date.now();
    addUserMessage(originalQuery, userBubbleId, maskedQuery);

    // If RAG context was retrieved, show it as a card in chat for review
    if (ragCtx) {
        addRagContextCard(ragCtx);
    }

    showTypingIndicator();

    try {
        const result = await API.send(maskedQuery);

        removeTypingIndicator();
        addAssistantMessage(result.restored_response, result.masked_response);

        // Update local state
        State.chatHistory.push({
            query: originalQuery,
            masked_query: maskedQuery,
            response: result.restored_response,
            masked_response: result.masked_response
        });

        // Reset input
        resetInputBar();
        showToast('Response received', '✨');

    } catch (err) {
        removeTypingIndicator();
        showToast(err.message, '❌', 5000);
    } finally {
        hideLoading();
    }
}

function resetInputBar() {
    DOM.promptInput.value = '';
    DOM.promptInput.style.height = 'auto';
    DOM.maskPreview.classList.add('hidden');
    DOM.customMaskInline.classList.add('hidden');
    DOM.entityStatsRow.classList.add('hidden');
    State.isMasked = false;
    State.maskedText = '';
    State.ragContext = '';
}

// ==============================================================================
// CHAT RENDERING
// ==============================================================================
function showChatView() {
    DOM.welcomeScreen.classList.add('hidden');
    DOM.chatMessages.classList.remove('hidden');
}

function addUserMessage(query, id, maskedQuery) {
    showChatView();
    const div = document.createElement('div');
    div.className = 'flex justify-end fade-up';
    if (id) div.id = id;
    const tooltip = maskedQuery ? ` title="Masked: ${escapeHTML(maskedQuery)}"` : '';
    div.innerHTML = `<div class="chat-user-bubble"${tooltip}>${escapeHTML(query)}</div>`;
    DOM.chatMessages.appendChild(div);
    scrollToBottom();
}

function addAssistantMessage(restored, masked) {
    const id = 'resp-' + Date.now();
    const div = document.createElement('div');
    div.className = 'fade-up';
    div.innerHTML = `
        <div class="chat-response-card">
            <div class="response-tabs">
                <button class="response-tab active" data-tab="${id}-restored" onclick="switchTab('${id}', 'restored')">Restored</button>
                <button class="response-tab" data-tab="${id}-masked" onclick="switchTab('${id}', 'masked')">Masked</button>
            </div>
            <div class="response-content" id="${id}-restored">${formatResponse(restored)}</div>
            <div class="response-content hidden" id="${id}-masked">${formatResponse(masked)}</div>
        </div>
    `;
    DOM.chatMessages.appendChild(div);

    // Typing animation for the restored content
    typewriteContent($(`#${id}-restored`), restored);
    scrollToBottom();
}

function addRagContextCard(context) {
    showChatView();
    const chunks = context.split('\n\n').filter(c => c.trim());
    const div = document.createElement('div');
    div.className = 'fade-up rag-context-card';
    div.innerHTML = `
        <div class="bg-aegis-card border border-aegis-accent/30 rounded-xl max-w-[85%] overflow-hidden">
            <button class="w-full flex items-center justify-between px-4 py-3 text-xs font-semibold text-aegis-accent hover:bg-white/5 transition-colors" onclick="this.nextElementSibling.classList.toggle('hidden'); this.querySelector('.rag-card-arrow').classList.toggle('rotate-90')">
                <span>📚 Retrieved Context (${chunks.length} chunk${chunks.length !== 1 ? 's' : ''})</span>
                <svg class="rag-card-arrow w-3.5 h-3.5 transition-transform duration-200 rotate-90" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"/></svg>
            </button>
            <div class="px-4 pb-3">
                <div class="bg-black/20 rounded-lg p-3 text-xs text-aegis-textSecondary font-mono max-h-48 overflow-y-auto custom-scrollbar leading-relaxed whitespace-pre-wrap">${escapeHTML(context)}</div>
            </div>
        </div>
    `;
    DOM.chatMessages.appendChild(div);
    scrollToBottom();
}

function switchTab(id, tab) {
    const restoredContent = $(`#${id}-restored`);
    const maskedContent = $(`#${id}-masked`);
    const card = restoredContent.closest('.chat-response-card');
    const tabs = card.querySelectorAll('.response-tab');

    if (tab === 'restored') {
        restoredContent.classList.remove('hidden');
        maskedContent.classList.add('hidden');
        tabs[0].classList.add('active');
        tabs[1].classList.remove('active');
    } else {
        restoredContent.classList.add('hidden');
        maskedContent.classList.remove('hidden');
        tabs[0].classList.remove('active');
        tabs[1].classList.add('active');
    }
}

// Make switchTab global for inline onclick
window.switchTab = switchTab;

function showTypingIndicator() {
    showChatView();
    const div = document.createElement('div');
    div.id = 'typingIndicator';
    div.className = 'fade-up';
    div.innerHTML = `
        <div class="chat-response-card" style="max-width: 100px;">
            <div class="chat-typing">
                <span></span><span></span><span></span>
            </div>
        </div>
    `;
    DOM.chatMessages.appendChild(div);
    scrollToBottom();
}

function removeTypingIndicator() {
    const el = $('#typingIndicator');
    if (el) el.remove();
}

function typewriteContent(element, text) {
    if (!text) return;
    element.innerHTML = '';
    element.style.opacity = '1';

    // Real character-by-character typewriter
    const chars = text.split('');
    let idx = 0;
    const speed = 12; // ms per character
    const batchSize = 3; // chars per frame for speed

    function typeNext() {
        if (idx >= chars.length) {
            // Final render with full formatting
            element.innerHTML = formatResponse(text);
            scrollToBottom();
            return;
        }

        let chunk = '';
        for (let i = 0; i < batchSize && idx < chars.length; i++, idx++) {
            chunk += chars[idx];
        }

        // Show plain text during typing, then format at end
        element.textContent += chunk;
        scrollToBottom();
        setTimeout(typeNext, speed);
    }

    typeNext();
}

function formatResponse(text) {
    if (!text) return '';

    // Helper: apply inline markdown to a string (already HTML-escaped)
    function inlineMd(s) {
        return s
            .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
            .replace(/\*([^*]+)\*/g, '<em>$1</em>')
            .replace(/`([^`]+)`/g, '<code style="background:#e0e0e0;padding:1px 4px;border-radius:3px;font-size:0.85em">$1</code>');
    }

    const lines = text.split('\n');
    const output = [];
    let inList = false;

    for (const rawLine of lines) {
        // HTML-escape the raw line
        const line = rawLine
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;');
        const trimmed = line.trim();

        // Empty line
        if (trimmed === '') {
            if (inList) { output.push(inList === 'ol' ? '</ol>' : '</ul>'); inList = false; }
            output.push('<br>');
            continue;
        }

        // Headings: ### / ## / #
        const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)/);
        if (headingMatch) {
            if (inList) { output.push(inList === 'ol' ? '</ol>' : '</ul>'); inList = false; }
            const level = headingMatch[1].length;
            const sizes = { 1: '1.3em', 2: '1.15em', 3: '1.05em' };
            output.push(`<p style="margin:8px 0 4px;font-weight:700;font-size:${sizes[level]}">${inlineMd(headingMatch[2])}</p>`);
            continue;
        }

        // Numbered list: "1. ", "2. ", etc.
        const numberedMatch = trimmed.match(/^(\d+)\.\s+(.+)/);
        if (numberedMatch) {
            if (!inList || inList === 'ul') {
                if (inList) output.push('</ul>');
                output.push('<ol style="margin:4px 0 4px 20px">');
                inList = 'ol';
            }
            output.push(`<li>${inlineMd(numberedMatch[2])}</li>`);
            continue;
        }

        // Bullet list: "- " or "• " or "* " (at start of line)
        const bulletMatch = trimmed.match(/^[-•*]\s+(.+)/);
        if (bulletMatch) {
            if (!inList || inList === 'ol') {
                if (inList) output.push('</ol>');
                output.push('<ul style="margin:4px 0 4px 20px">');
                inList = 'ul';
            }
            output.push(`<li>${inlineMd(bulletMatch[1])}</li>`);
            continue;
        }

        // Regular paragraph
        if (inList) { output.push(inList === 'ol' ? '</ol>' : '</ul>'); inList = false; }
        output.push(`<p style="margin:4px 0">${inlineMd(trimmed)}</p>`);
    }
    if (inList) output.push(inList === 'ol' ? '</ol>' : '</ul>');

    return output.join('');
}

function escapeHTML(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function scrollToBottom() {
    requestAnimationFrame(() => {
        DOM.chatArea.scrollTop = DOM.chatArea.scrollHeight;
    });
}

// ==============================================================================
// RENDER FULL CHAT HISTORY (on session load)
// ==============================================================================
function renderChatHistory(history) {
    DOM.chatMessages.innerHTML = '';
    if (!history || history.length === 0) {
        DOM.welcomeScreen.classList.remove('hidden');
        DOM.chatMessages.classList.add('hidden');
        return;
    }
    showChatView();
    history.forEach(chat => {
        // User message — show original query, tooltip shows masked
        const userDiv = document.createElement('div');
        userDiv.className = 'flex justify-end';
        const originalQ = chat.query || chat.masked_query;
        const maskedQ = chat.masked_query || '';
        const historyTooltip = maskedQ ? ` title="Masked: ${escapeHTML(maskedQ)}"` : '';
        userDiv.innerHTML = `<div class="chat-user-bubble"${historyTooltip}>${escapeHTML(originalQ)}</div>`;
        DOM.chatMessages.appendChild(userDiv);

        // Assistant response
        const id = 'resp-' + Math.random().toString(36).substr(2, 9);
        const assistantDiv = document.createElement('div');
        assistantDiv.innerHTML = `
            <div class="chat-response-card">
                <div class="response-tabs">
                    <button class="response-tab active" data-tab="${id}-restored" onclick="switchTab('${id}', 'restored')">Restored</button>
                    <button class="response-tab" data-tab="${id}-masked" onclick="switchTab('${id}', 'masked')">Masked</button>
                </div>
                <div class="response-content" id="${id}-restored">${formatResponse(chat.response)}</div>
                <div class="response-content hidden" id="${id}-masked">${formatResponse(chat.masked_response)}</div>
            </div>
        `;
        DOM.chatMessages.appendChild(assistantDiv);
    });
    scrollToBottom();
}

// ==============================================================================
// SESSION MANAGEMENT
// ==============================================================================
async function loadSessionList() {
    try {
        const data = await API.listSessions();
        const sessions = data.sessions || [];

        if (sessions.length === 0) {
            DOM.sessionList.innerHTML = '<p class="text-xs text-aegis-textSecondary py-2">No saved chats</p>';
            return;
        }

        DOM.sessionList.innerHTML = '';
        sessions.forEach(s => {
            const div = document.createElement('div');
            div.className = `session-item ${s.id === State.currentSessionId ? 'active' : ''}`;
            div.innerHTML = `
                <span class="text-xs">${s.id === State.currentSessionId ? '📂' : '📄'}</span>
                <span class="truncate flex-1 cursor-pointer" onclick="loadSession('${s.id}')">${escapeHTML(s.title)}</span>
                <button class="session-delete-btn" onclick="event.stopPropagation(); deleteSessionById('${s.id}')" title="Delete chat">×</button>
            `;
            DOM.sessionList.appendChild(div);
        });
    } catch (err) {
        console.error('Failed to load sessions:', err);
    }
}

async function loadSession(id) {
    try {
        showLoading('Loading chat...');
        const data = await API.loadSession(id);
        State.currentSessionId = data.id;
        State.chatHistory = data.history || [];
        State.vault = data.vault || {};
        resetInputBar();
        renderChatHistory(State.chatHistory);
        loadSessionList();
        showToast('Chat loaded', '📂');
    } catch (err) {
        showToast('Error loading chat', '❌');
    } finally {
        hideLoading();
    }
}

async function newChat() {
    try {
        const data = await API.newSession();
        State.currentSessionId = data.session_id;
        State.chatHistory = [];
        State.vault = {};
        resetInputBar();
        DOM.chatMessages.innerHTML = '';
        DOM.welcomeScreen.classList.remove('hidden');
        DOM.chatMessages.classList.add('hidden');
        loadSessionList();
        showToast('New chat started', '➕');
    } catch (err) {
        showToast('Error creating new chat', '❌');
    }
}

async function saveChat() {
    if (!State.currentSessionId) return;
    try {
        const result = await API.saveSession(State.currentSessionId);
        if (result.success) {
            showToast('Chat saved!', '💾');
            loadSessionList();
        } else {
            showToast(result.error || 'Could not save', '⚠️');
        }
    } catch (err) {
        showToast('Error saving chat', '❌');
    }
}

async function deleteSessionById(id) {
    if (!confirm('Delete this chat session?')) return;
    try {
        await API.deleteSession(id);
        showToast('Chat deleted', '🗑️');
        // If we deleted the current session, start a new one
        if (id === State.currentSessionId) {
            newChat();
        }
        loadSessionList();
    } catch (err) {
        showToast('Error deleting chat', '❌');
    }
}

// Make session functions global for inline onclick
window.loadSession = loadSession;
window.deleteSessionById = deleteSessionById;

// ==============================================================================
// CUSTOM MASK
// ==============================================================================
function toggleCustomMaskInput() {
    DOM.customMaskInline.classList.toggle('hidden');
    if (!DOM.customMaskInline.classList.contains('hidden')) {
        DOM.customMaskTerm.focus();
    }
}

// Inline custom mask — reads type + persistence from the inline dropdowns
async function addCustomMask() {
    const term = DOM.customMaskTerm.value.trim();
    if (!term) return;

    const type = DOM.customMaskTypeSidebar.value;
    const persist = DOM.customMaskPersist.value === 'permanent';

    try {
        await API.addCustomMask(term, type, persist);
        DOM.customMaskTerm.value = '';
        showToast(`Custom mask "${term}" (${type}) added${persist ? ' permanently' : ''}`, '✅');
        loadActiveCustomMasks();

        // Re-mask if already masked
        if (State.isMasked && State.originalQuery) {
            await handleMask();
        }
    } catch (err) {
        showToast('Error adding custom mask', '❌');
    }
}

async function loadActiveCustomMasks() {
    try {
        const data = await API.getCustomMasks();
        const masks = data.masks || [];
        renderActiveCustomMasks(masks);
    } catch (err) {
        console.error('Failed to load custom masks:', err);
    }
}

function renderActiveCustomMasks(masks) {
    if (!DOM.activeCustomMasksList) return;
    if (!masks || masks.length === 0) {
        DOM.activeCustomMasksList.innerHTML = '<p class="text-xs text-aegis-muted italic">No custom masks</p>';
        return;
    }
    DOM.activeCustomMasksList.innerHTML = masks.map((m, i) => {
        const term = typeof m === 'string' ? m : m.term;
        const type = typeof m === 'string' ? 'CUSTOM' : (m.type || 'CUSTOM');
        const typeColors = {
            'PERSON': 'text-blue-400',
            'LOCATION': 'text-green-400',
            'ORGANIZATION': 'text-yellow-400',
            'CUSTOM': 'text-aegis-accent',
        };
        const typeColor = typeColors[type] || 'text-gray-400';
        return `<div class="custom-mask-badge">
            <span>${escapeHTML(term)}</span>
            <span class="badge-type ${typeColor}">${type}</span>
        </div>`;
    }).join('');
}

// ==============================================================================
// RAG / KNOWLEDGE BASE
// ==============================================================================
let selectedRagFiles = [];

function handleRagFileSelect() {
    DOM.ragFileInput.click();
}

function onRagFilesSelected(e) {
    selectedRagFiles = Array.from(e.target.files);
    renderRagFileList();
}

function renderRagFileList() {
    if (selectedRagFiles.length > 0) {
        DOM.ragFileList.classList.remove('hidden');
        DOM.ragFileList.innerHTML = selectedRagFiles.map((f, i) =>
            `<div class="flex items-center justify-between gap-2 text-xs text-aegis-textSecondary">
                <span class="truncate">📎 ${f.name}</span>
                <button class="text-red-400 hover:text-red-300 text-sm font-bold flex-shrink-0" onclick="removeRagFile(${i})" title="Remove">×</button>
            </div>`
        ).join('');
        DOM.ragIngestBtn.classList.remove('hidden');
    } else {
        DOM.ragFileList.classList.add('hidden');
        DOM.ragFileList.innerHTML = '';
        DOM.ragIngestBtn.classList.add('hidden');
    }
}

function removeRagFile(index) {
    selectedRagFiles.splice(index, 1);
    renderRagFileList();
}
window.removeRagFile = removeRagFile;

async function ingestRagFiles() {
    if (selectedRagFiles.length === 0) return;

    showLoading('Ingesting documents...');
    try {
        const result = await API.ragUpload(selectedRagFiles);
        if (result.success) {
            showToast(`Added ${result.documents_loaded || 0} documents`, '📚');
            selectedRagFiles = [];
            DOM.ragFileList.classList.add('hidden');
            DOM.ragIngestBtn.classList.add('hidden');
            DOM.ragFileInput.value = '';
            loadRagStats();
        } else {
            showToast(result.error || 'Ingest failed', '❌');
        }
    } catch (err) {
        showToast('Error ingesting files', '❌');
    } finally {
        hideLoading();
    }
}

async function loadRagStats() {
    try {
        const stats = await API.ragStats();
        if (stats.has_data) {
            DOM.ragStats.classList.remove('hidden');
            DOM.ragChunkCount.textContent = stats.total_vectors || 0;
        } else {
            DOM.ragStats.classList.add('hidden');
        }
    } catch (err) {
        console.error('RAG stats error:', err);
    }
}

async function clearRag() {
    try {
        await API.ragClear();
        DOM.ragStats.classList.add('hidden');
        showToast('Knowledge base cleared', '🗑️');
    } catch (err) {
        showToast('Error clearing RAG', '❌');
    }
}

// ==============================================================================
// SETTINGS SYNC
// ==============================================================================
async function loadSettings() {
    try {
        const data = await API.getSettings();
        State.settings = data.settings;
        State.currentSessionId = data.current_session_id;

        // Sync UI
        DOM.llmProvider.value = State.settings.llm_provider;
        updateModelOptions(State.settings.llm_provider);
        DOM.llmModel.value = State.settings.model;
        DOM.toggleLowResource.checked = State.settings.masking_mode === 'fast';
        DOM.toggleCanary.checked = State.settings.inject_canary;
        DOM.toggleRAG.checked = State.settings.use_rag;
    } catch (err) {
        console.error('Failed to load settings:', err);
    }
}

async function syncSettings() {
    State.settings.llm_provider = DOM.llmProvider.value;
    State.settings.model = DOM.llmModel.value;
    State.settings.masking_mode = DOM.toggleLowResource.checked ? 'fast' : 'accurate';
    State.settings.inject_canary = DOM.toggleCanary.checked;
    State.settings.use_rag = DOM.toggleRAG.checked;

    try {
        await API.updateSettings({ settings: State.settings });
    } catch (err) {
        console.error('Settings sync error:', err);
    }
}

async function saveApiKey() {
    const provider = DOM.apiProvider.value;
    const key = DOM.apiKeyInput.value.trim();
    if (!key) return;

    const keyName = provider === 'Gemini' ? 'GOOGLE_API_KEY' : 'OPENAI_API_KEY';

    try {
        await API.updateSettings({ api_keys: { [keyName]: key } });
        DOM.apiKeyInput.value = '';
        showToast(`${provider} key saved!`, '🔑');
    } catch (err) {
        showToast('Error saving API key', '❌');
    }
}

// ==============================================================================
// RAG PREVIEW TOGGLE
// ==============================================================================
function toggleRagPreview() {
    const content = DOM.ragPreviewContent;
    const arrow = DOM.ragPreviewArrow;

    if (content.classList.contains('hidden')) {
        content.classList.remove('hidden');
        arrow.style.transform = 'rotate(90deg)';
    } else {
        content.classList.add('hidden');
        arrow.style.transform = 'rotate(0deg)';
    }
}

// ==============================================================================
// KEYBOARD SHORTCUTS
// ==============================================================================
function handleKeyboard(e) {
    // Ctrl+Enter to mask, then send
    if (e.ctrlKey && e.key === 'Enter') {
        e.preventDefault();
        if (State.isMasked) {
            handleSend();
        } else if (DOM.promptInput.value.trim()) {
            handleMask();
        }
    }
    // Escape to close sidebar
    if (e.key === 'Escape' && State.sidebarOpen) {
        toggleSidebar();
    }
}

// ==============================================================================
// EVENT BINDINGS
// ==============================================================================
function bindEvents() {
    // Sidebar
    DOM.sidebarToggle.addEventListener('click', toggleSidebar);
    DOM.sidebarOverlay.addEventListener('click', toggleSidebar);
    if (DOM.mobileSidebarToggle) {
        DOM.mobileSidebarToggle.addEventListener('click', toggleSidebar);
    }

    // Prompt input
    DOM.promptInput.addEventListener('input', autoResizeTextarea);
    DOM.promptInput.addEventListener('keydown', (e) => {
        if (e.ctrlKey && e.key === 'Enter') handleKeyboard(e);
    });

    // Mask & Send
    DOM.maskBtn.addEventListener('click', handleMask);
    DOM.sendBtn.addEventListener('click', handleSend);

    // Custom mask
    DOM.addCustomMaskBtn.addEventListener('click', toggleCustomMaskInput);
    DOM.addCustomMaskConfirm.addEventListener('click', addCustomMask);
    DOM.customMaskTerm.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') addCustomMask();
    });

    // RAG preview
    DOM.ragPreviewToggle.addEventListener('click', toggleRagPreview);

    // API Key
    DOM.saveApiKey.addEventListener('click', saveApiKey);

    // LLM Provider change
    DOM.llmProvider.addEventListener('change', () => {
        updateModelOptions(DOM.llmProvider.value);
        syncSettings();
    });
    DOM.llmModel.addEventListener('change', syncSettings);

    // Toggles
    DOM.toggleLowResource.addEventListener('change', syncSettings);
    DOM.toggleRAG.addEventListener('change', syncSettings);
    DOM.toggleCanary.addEventListener('change', syncSettings);

    // RAG file upload
    DOM.ragUploadBtn.addEventListener('click', handleRagFileSelect);
    DOM.ragFileInput.addEventListener('change', onRagFilesSelected);
    DOM.ragIngestBtn.addEventListener('click', ingestRagFiles);
    DOM.ragClearBtn.addEventListener('click', clearRag);

    // Chat sessions
    DOM.newChatBtn.addEventListener('click', newChat);
    DOM.saveChatBtn.addEventListener('click', saveChat);

    // Keyboard
    document.addEventListener('keydown', handleKeyboard);
}

// ==============================================================================
// INITIALIZATION
// ==============================================================================
async function init() {
    bindEvents();
    initSidebarSections();
    await loadSettings();
    await loadSessionList();
    await loadRagStats();
    await loadActiveCustomMasks();

    // Load any existing chat history from the server
    try {
        const data = await API.getChatHistory();
        if (data.history && data.history.length > 0) {
            State.chatHistory = data.history;
            renderChatHistory(State.chatHistory);
        }
    } catch (err) {
        console.error('Failed to load chat history:', err);
    }
}

// Start when DOM is ready
document.addEventListener('DOMContentLoaded', init);
