"""
Project Aegis - Simple RAG Engine (USB-Compatible) - FIXED VERSION
===================================================================

Fixes:
1. Proper PDF text extraction using PyMuPDF
2. Binary file detection to skip garbage data  
3. Clean text processing to avoid false PII detection

Author: Aegis Architect
"""

import os
import json
import pickle
from pathlib import Path
from typing import List, Optional, Dict, Any
import streamlit as st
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
    
    def search(self, query_embedding: np.ndarray, top_k: int = 5, min_score: float = 0.3) -> List[Dict]:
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
    """Simple RAG engine with proper PDF support - works on USB drives."""
    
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
                st.error("Please install: pip install sentence-transformers")
                raise
        return self._embed_model
    
    def _chunk_text(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
        """
        Split text into overlapping chunks.
        Larger chunks = more context per retrieval.
        More overlap = better chance of finding relevant info.
        """
        chunks = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]
            
            # Try to break at paragraph or sentence boundary
            if end < len(text):
                # Look for paragraph break first
                last_para = chunk.rfind('\n\n')
                if last_para > chunk_size // 2:
                    end = start + last_para + 2
                    chunk = text[start:end]
                else:
                    # Fall back to sentence break
                    last_period = chunk.rfind('. ')
                    if last_period > chunk_size // 2:
                        end = start + last_period + 2
                        chunk = text[start:end]
            
            chunk = chunk.strip()
            # Only keep chunks with meaningful content (not just whitespace/numbers)
            if chunk and len(chunk) > 50:
                chunks.append(chunk)
            start = end - overlap
        
        return chunks
    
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
        
        for uploaded_file in file_list:
            content = ""
            filename = uploaded_file.name.lower()
            
            try:
                uploaded_file.seek(0)
                file_bytes = uploaded_file.read()
                
                if filename.endswith('.pdf'):
                    content = self._extract_pdf_text(file_bytes)
                    if not content:
                        st.warning(f"Could not extract text from {uploaded_file.name}. Install: pip install pymupdf")
                        continue
                
                elif filename.endswith('.docx'):
                    content = self._extract_docx_text(file_bytes)
                    if not content:
                        st.warning(f"Could not extract text from {uploaded_file.name}. Install: pip install python-docx")
                        continue
                
                elif filename.endswith(('.txt', '.md', '.csv', '.json')):
                    content = file_bytes.decode('utf-8', errors='ignore')
                
                else:
                    continue
                
                if not self._is_clean_text(content):
                    st.warning(f"Skipping {uploaded_file.name}: appears to be binary/corrupted")
                    continue
                
                result = self.ingest_text(content, metadata={"filename": uploaded_file.name})
                if result["success"]:
                    total_chunks += result["chunks"]
                    files_processed += 1
                    
            except Exception as e:
                st.warning(f"Error processing {uploaded_file.name}: {str(e)}")
                continue
        
        return {
            "success": files_processed > 0,
            "message": f"Processed {files_processed} files, {total_chunks} chunks",
            "documents_loaded": files_processed,
            "nodes_created": total_chunks
        }
    
    def search(self, query: str, top_k: int = 5, min_score: float = 0.3) -> List[Dict]:
        """
        Search for relevant context chunks.
        Returns list of results: [{'text': '...', 'metadata': {...}, 'score': 0.85}, ...]
        """
        if self.vector_store.count() == 0:
            return []
        try:
            model = self._get_embed_model()
            query_embedding = model.encode([query], convert_to_numpy=True)[0]
            # Delegate to vector store
            return self.vector_store.search(query_embedding, top_k=top_k, min_score=min_score)
        except Exception as e:
            st.error(f"RAG Search Error: {e}")
            return []
    
    def get_context(self, query: str, top_k: int = 5, min_score: float = 0.3) -> str:
        """
        Get relevant context for a query.
        Returns up to top_k chunks with similarity >= min_score.
        """
        if self.vector_store.count() == 0:
            return ""
        try:
            model = self._get_embed_model()
            query_embedding = model.encode([query], convert_to_numpy=True)[0]
            results = self.vector_store.search(query_embedding, top_k=top_k, min_score=min_score)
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


@st.cache_resource
def get_rag_engine(storage_path: str = "./data/simple_rag") -> SimpleRAGEngine:
    return SimpleRAGEngine(storage_path=storage_path)
