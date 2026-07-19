"""
Project Aegis - Simple RAG Engine (USB-Compatible)
===================================================================

Features:
1. Section-aware chunking for structured documents
2. Proper PDF/DOCX text extraction
3. Binary file detection to skip garbage data
4. Hybrid search with keyword boosting

Author: Aegis Architect
"""

import os
import re
import json
import pickle
from pathlib import Path
from typing import List, Optional, Dict, Any
import numpy as np


class SimpleVectorStore:
    """Simple vector store using JSON/pickle - works on USB drives."""
    
    def __init__(self, storage_path: str = "./data/vector_store"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        self.index_file = self.storage_path / "index.json"
        self.vectors_file = self.storage_path / "vectors.pkl"
        
        self.documents = []
        self.vectors = []
        self._load()
    
    def _load(self):
        try:
            if self.index_file.exists():
                with open(self.index_file, 'r', encoding='utf-8') as f:
                    self.documents = json.load(f)
            if self.vectors_file.exists():
                with open(self.vectors_file, 'rb') as f:
                    self.vectors = pickle.load(f)
        except Exception:
            self.documents = []
            self.vectors = []
    
    def _save(self):
        with open(self.index_file, 'w', encoding='utf-8') as f:
            json.dump(self.documents, f, ensure_ascii=False, indent=2)
        with open(self.vectors_file, 'wb') as f:
            pickle.dump(self.vectors, f)
    
    def add(self, texts: List[str], embeddings: List[np.ndarray], metadata: List[Dict] = None):
        if metadata is None:
            metadata = [{}] * len(texts)
        
        for i, (text, emb) in enumerate(zip(texts, embeddings)):
            self.documents.append({
                "id": len(self.documents),
                "text": text,
                "metadata": metadata[i] if i < len(metadata) else {}
            })
            self.vectors.append(emb)
        self._save()
    
    def search(self, query_embedding: np.ndarray, top_k: int = 5, min_score: float = 0.2) -> List[Dict]:
        """
        Search with similarity threshold.
        min_score filters out irrelevant chunks.
        """
        if not self.vectors:
            return []
        
        query_norm = query_embedding / np.linalg.norm(query_embedding)
        similarities = []
        
        for i, vec in enumerate(self.vectors):
            vec_norm = vec / np.linalg.norm(vec)
            sim = np.dot(query_norm, vec_norm)
            # Only include if above threshold
            if sim >= min_score:
                similarities.append((i, sim))
        
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        results = []
        for idx, score in similarities[:top_k]:
            doc = self.documents[idx].copy()
            doc["score"] = float(score)
            results.append(doc)
        return results
    
    def count(self) -> int:
        return len(self.documents)
    
    def clear(self):
        self.documents = []
        self.vectors = []
        self._save()


class SimpleRAGEngine:
    """Simple RAG engine with section-aware chunking - works on USB drives."""
    
    def __init__(self, storage_path: str = "./data/simple_rag"):
        self.storage_path = Path(storage_path)
        self.vector_store = SimpleVectorStore(str(self.storage_path / "vectors"))
        self._embed_model = None
    
    def _get_embed_model(self):
        if self._embed_model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._embed_model = SentenceTransformer('all-MiniLM-L6-v2')
            except ImportError:
                raise RuntimeError("Please install: pip install sentence-transformers")
        return self._embed_model
    
    # ==============================================================================
    # SECTION-AWARE CHUNKING
    # ==============================================================================
    
    # Patterns that indicate a new section boundary
    SECTION_PATTERNS = [
        r'^(?:---+\s*)(.+?)(?:\s*---+)$',              # --- SECTION ---
        r'^Exhaustive List of .+:$',                     # Exhaustive List of ...
        r'^(?:THE\s+)?[A-Z][A-Z\s,]+(?:\d{4}[–-]\d{4})?$',  # ALL-CAPS HEADINGS
        r'^(?:User Query|Quick Reference|Administration|Heads of Department)',  # key headings
        r'^Document:',                                   # Document: ...
        r'^About ',                                      # About ...
    ]
    
    def _is_section_header(self, line: str) -> bool:
        """Check if a line looks like a section header."""
        stripped = line.strip()
        if not stripped or len(stripped) < 5:
            return False
        for pattern in self.SECTION_PATTERNS:
            if re.match(pattern, stripped, re.IGNORECASE):
                return True
        return False
    
    def _chunk_text(self, text: str, chunk_size: int = 1200, overlap: int = 100) -> List[str]:
        """
        Section-aware chunking:
        1. First try to split on section boundaries
        2. If a section is too large, split it further with overlap
        3. Preserve section headers in each chunk for context
        """
        lines = text.split('\n')
        
        # Step 1: Split into sections based on header patterns
        sections = []
        current_section_lines = []
        current_header = ""
        
        for line in lines:
            if self._is_section_header(line):
                # Save current section if non-empty
                if current_section_lines:
                    section_text = '\n'.join(current_section_lines).strip()
                    if section_text and len(section_text) > 30:
                        sections.append(section_text)
                current_section_lines = [line]
                current_header = line.strip()
            else:
                current_section_lines.append(line)
        
        # Don't forget the last section
        if current_section_lines:
            section_text = '\n'.join(current_section_lines).strip()
            if section_text and len(section_text) > 30:
                sections.append(section_text)
        
        # If no sections detected, fall back to simple chunking
        if len(sections) <= 1:
            return self._simple_chunk(text, chunk_size, overlap)
        
        # Step 2: Further split large sections, keep small ones whole
        chunks = []
        for section in sections:
            if len(section) <= chunk_size:
                chunks.append(section)
            else:
                # Split large section preserving some overlap
                sub_chunks = self._simple_chunk(section, chunk_size, overlap)
                chunks.extend(sub_chunks)
        
        return [c for c in chunks if c.strip() and len(c.strip()) > 50]
    
    def _simple_chunk(self, text: str, chunk_size: int = 1200, overlap: int = 100) -> List[str]:
        """Fallback: split text into overlapping chunks on line boundaries."""
        lines = text.split('\n')
        chunks = []
        current_chunk_lines = []
        current_len = 0
        
        for line in lines:
            line_len = len(line) + 1  # +1 for newline
            
            if current_len + line_len > chunk_size and current_chunk_lines:
                chunk_text = '\n'.join(current_chunk_lines).strip()
                if chunk_text and len(chunk_text) > 50:
                    chunks.append(chunk_text)
                # Keep last few lines as overlap
                overlap_chars = 0
                overlap_lines = []
                for prev_line in reversed(current_chunk_lines):
                    overlap_chars += len(prev_line) + 1
                    overlap_lines.insert(0, prev_line)
                    if overlap_chars >= overlap:
                        break
                current_chunk_lines = overlap_lines
                current_len = overlap_chars
            
            current_chunk_lines.append(line)
            current_len += line_len
        
        # Last chunk
        if current_chunk_lines:
            chunk_text = '\n'.join(current_chunk_lines).strip()
            if chunk_text and len(chunk_text) > 50:
                chunks.append(chunk_text)
        
        return chunks
    
    # ==============================================================================
    # FILE EXTRACTION
    # ==============================================================================
    
    def _extract_pdf_text(self, file_bytes: bytes) -> str:
        """Extract text from PDF using PyMuPDF (fitz)."""
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            text_parts = []
            for page in doc:
                text_parts.append(page.get_text())
            doc.close()
            return "\n".join(text_parts)
        except ImportError:
            try:
                import pdfplumber
                import io
                with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                    text_parts = []
                    for page in pdf.pages:
                        text_parts.append(page.extract_text() or "")
                    return "\n".join(text_parts)
            except ImportError:
                return ""
    
    def _extract_docx_text(self, file_bytes: bytes) -> str:
        """Extract text from DOCX."""
        try:
            from docx import Document
            import io
            doc = Document(io.BytesIO(file_bytes))
            return "\n".join([para.text for para in doc.paragraphs])
        except ImportError:
            return ""
    
    def _is_clean_text(self, text: str) -> bool:
        """Check if text is clean (not binary garbage)."""
        if not text or len(text.strip()) < 50:
            return False
        printable = sum(c.isprintable() or c.isspace() for c in text[:1000])
        return (printable / min(len(text), 1000)) > 0.85
    
    # ==============================================================================
    # INGEST
    # ==============================================================================
    
    def ingest_text(self, text: str, metadata: Dict = None) -> Dict[str, Any]:
        try:
            chunks = self._chunk_text(text)
            if not chunks:
                return {"success": False, "message": "No valid chunks", "chunks": 0}
            
            model = self._get_embed_model()
            embeddings = model.encode(chunks, convert_to_numpy=True)
            self.vector_store.add(
                texts=chunks, 
                embeddings=list(embeddings), 
                metadata=[metadata or {}] * len(chunks)
            )
            
            return {"success": True, "message": f"Ingested {len(chunks)} chunks", "chunks": len(chunks)}
        except Exception as e:
            return {"success": False, "message": str(e), "chunks": 0}
    
    def ingest_files(self, file_list: List[Any]) -> Dict[str, Any]:
        """Ingest uploaded files with proper format handling."""
        if not file_list:
            return {"success": False, "message": "No files", "documents_loaded": 0}
        
        total_chunks = 0
        files_processed = 0
        errors = []
        
        for uploaded_file in file_list:
            content = ""
            filename = uploaded_file.name.lower()
            
            try:
                uploaded_file.seek(0)
                file_bytes = uploaded_file.read()
                
                if filename.endswith('.pdf'):
                    content = self._extract_pdf_text(file_bytes)
                    if not content:
                        errors.append(f"Could not extract text from {uploaded_file.name}")
                        continue
                
                elif filename.endswith('.docx'):
                    content = self._extract_docx_text(file_bytes)
                    if not content:
                        errors.append(f"Could not extract text from {uploaded_file.name}")
                        continue
                
                elif filename.endswith(('.txt', '.md', '.csv', '.json')):
                    content = file_bytes.decode('utf-8', errors='ignore')
                
                else:
                    continue
                
                if not self._is_clean_text(content):
                    errors.append(f"Skipping {uploaded_file.name}: appears to be binary/corrupted")
                    continue
                
                result = self.ingest_text(content, metadata={"filename": uploaded_file.name})
                if result["success"]:
                    total_chunks += result["chunks"]
                    files_processed += 1
                    
            except Exception as e:
                errors.append(f"Error processing {uploaded_file.name}: {str(e)}")
                continue
        
        return {
            "success": files_processed > 0,
            "message": f"Processed {files_processed} files, {total_chunks} chunks",
            "documents_loaded": files_processed,
            "nodes_created": total_chunks,
            "errors": errors
        }
    
    # ==============================================================================
    # SEARCH (hybrid: semantic + keyword boost)
    # ==============================================================================
    
    def search(self, query: str, top_k: int = 5, min_score: float = 0.2) -> List[Dict]:
        """
        Hybrid search: semantic similarity + keyword boosting.
        Returns list of results: [{'text': '...', 'metadata': {...}, 'score': 0.85}, ...]
        """
        if self.vector_store.count() == 0:
            return []
        try:
            model = self._get_embed_model()
            query_embedding = model.encode([query], convert_to_numpy=True)[0]
            
            # Get more candidates than needed for keyword re-ranking
            candidates = self.vector_store.search(query_embedding, top_k=top_k * 2, min_score=min_score)
            
            if not candidates:
                return []
            
            # Keyword boosting: extract important words from the query
            query_lower = query.lower()
            keywords = [w for w in re.split(r'\W+', query_lower) if len(w) > 2 and w not in {
                'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'can', 'her',
                'was', 'one', 'our', 'out', 'day', 'had', 'has', 'his', 'how', 'its',
                'may', 'new', 'now', 'old', 'see', 'way', 'who', 'boy', 'did', 'get',
                'let', 'say', 'she', 'too', 'use', 'what', 'this', 'that', 'with',
                'have', 'from', 'they', 'been', 'said', 'each', 'which', 'their',
                'will', 'other', 'about', 'many', 'then', 'them', 'these', 'some',
                'could', 'list', 'offered', 'offer', 'please', 'give', 'tell'
            }]
            
            # Re-score with keyword boost
            for candidate in candidates:
                text_lower = candidate['text'].lower()
                keyword_hits = sum(1 for kw in keywords if kw in text_lower)
                # Boost score by up to 20% based on keyword overlap
                boost = min(keyword_hits * 0.05, 0.2)
                candidate['score'] = candidate['score'] + boost
            
            # Re-sort by boosted score
            candidates.sort(key=lambda x: x['score'], reverse=True)
            
            return candidates[:top_k]
        except Exception as e:
            print(f"RAG Search Error: {e}")
            return []
    
    def get_context(self, query: str, top_k: int = 5, min_score: float = 0.2) -> str:
        """
        Get relevant context for a query.
        Returns up to top_k chunks with similarity >= min_score.
        """
        if self.vector_store.count() == 0:
            return ""
        try:
            results = self.search(query, top_k=top_k, min_score=min_score)
            if not results:
                return ""
            
            # Include score in output for debugging
            context_parts = []
            for r in results:
                context_parts.append(f"[Relevance: {r['score']:.2f}]\n{r['text']}")
            
            return "\n\n---\n\n".join(context_parts)
        except Exception as e:
            return ""
    
    def get_stats(self) -> Dict[str, Any]:
        return {
            "total_vectors": self.vector_store.count(),
            "has_data": self.vector_store.count() > 0,
            "storage_path": str(self.storage_path)
        }
    
    def clear(self):
        self.vector_store.clear()


# Module-level cached instance
_rag_engine_cache = {}

def get_rag_engine(storage_path: str = "./data/simple_rag") -> SimpleRAGEngine:
    if storage_path not in _rag_engine_cache:
        _rag_engine_cache[storage_path] = SimpleRAGEngine(storage_path=storage_path)
    return _rag_engine_cache[storage_path]
