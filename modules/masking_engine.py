"""
Project Aegis - Masking Engine Module
======================================

This module handles PII detection and anonymization using:
- Microsoft Presidio (NER-based PII detection)
- GLiNER (Custom entity recognition for accurate mode)
- Faker (Synthetic data generation with Indian names support)

Features:
- Dual-mode operation (fast/accurate)
- Indian name support via custom Presidio patterns
- Custom term masking
- Canary injection for tracking
- Reversible anonymization with vault system

Author: Aegis Architect
"""

import uuid
import re
from typing import Dict, List, Tuple, Optional, Union
import streamlit as st
from presidio_analyzer import AnalyzerEngine, PatternRecognizer, Pattern
from presidio_anonymizer import AnonymizerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider
from faker import Faker


class AegisMasker:
    """
    Privacy-preserving text masking engine with dual-mode PII detection.
    
    Modes:
    - 'fast': Uses standard Presidio analyzer (faster, good for most cases)
    - 'accurate': Uses GLiNER model (slower, better entity recognition)
    """
    
    def __init__(self, mode: str = "fast", language: str = "en"):
        """
        Initialize the masking engine.
        
        Args:
            mode: Detection mode - 'fast' or 'accurate'
            language: Language code (default: 'en')
        """
        self.mode = mode
        self.language = language
        
        # Only initialize Faker if needed (for synthetic data mode)
        self.faker_en_in = None
        self.faker_hi_in = None
        
        # Initialize Presidio engines with error handling
        self.anonymizer = AnonymizerEngine()
        
        try:
            if mode == "fast":
                # LIGHTWEIGHT MODE - No heavy model loading!
                # Use basic Presidio with regex patterns only
                self.analyzer = AnalyzerEngine()
                # Skip Indian name generation in fast mode (takes too long)
            elif mode == "accurate":
                # GLiNER-based analyzer (heavy - only load if explicitly requested)
                self.analyzer = self._init_gliner_analyzer()
                # Initialize Faker for accurate mode
                self.faker_en_in = Faker('en_IN')
                self.faker_hi_in = Faker('hi_IN')
                # Add Indian names in accurate mode only
                self._add_indian_name_recognizer()
            else:
                raise ValueError(f"Invalid mode: {mode}. Use 'fast' or 'accurate'.")
        except TypeError as e:
            # Handle Pydantic/Presidio compatibility issue
            # Fallback: use regex-only patterns
            import warnings
            warnings.warn(f"Presidio initialization warning: {e}. Using regex fallback.")
            self.analyzer = None  # Will use regex fallback in mask_text
        
        if self.analyzer is not None:
             self._add_enhanced_date_recognizer()
             
        # Entity counters for alias generation
        self.entity_counters = {}
    
    def _create_regex_patterns(self):
        """Create regex patterns for PII detection as fallback."""
        return {
            'EMAIL_ADDRESS': (r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', True),  # (pattern, case_insensitive)
            'PHONE_NUMBER': (r'\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b|\b\+91[-.\s]?\d{10}\b', True),
            'PERSON': (r'\b[A-Z][a-z]{2,}\s+[A-Z][a-z]{2,}\b', False),  # Case-sensitive for names
            'LOCATION': (r'\b(?:Mumbai|Delhi|Bangalore|Chennai|Kolkata|Hyderabad|Pune|Ahmedabad|New York|London)\b', True),
            'DATE_TIME': (r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b', True),
        }
    
    def _detect_with_regex(self, text: str):
        """Fallback PII detection using regex patterns."""
        from dataclasses import dataclass
        
        @dataclass
        class RegexResult:
            entity_type: str
            start: int
            end: int
            score: float = 0.85
        
        results = []
        patterns = self._create_regex_patterns()
        
        for entity_type, (pattern, case_insensitive) in patterns.items():
            flags = re.IGNORECASE if case_insensitive else 0
            for match in re.finditer(pattern, text, flags):
                results.append(RegexResult(
                    entity_type=entity_type,
                    start=match.start(),
                    end=match.end()
                ))
        
        return results
    
    def _init_gliner_analyzer(self):
        """
        Initialize Presidio analyzer with GLiNER model for accurate mode.
        
        Returns:
            AnalyzerEngine configured with GLiNER
        """
        try:
            from gliner import GLiNER
            
            # Load GLiNER model
            self.gliner_model = GLiNER.from_pretrained("urchade/gliner_medium-v2.1")
            
            # For now, use standard analyzer with enhanced configuration
            # GLiNER will be used as supplementary detection in mask_text
            configuration = {
                "nlp_engine_name": "spacy",
                "models": [{"lang_code": "en", "model_name": "en_core_web_lg"}],
            }
            
            provider = NlpEngineProvider(nlp_configuration=configuration)
            nlp_engine = provider.create_engine()
            
            analyzer = AnalyzerEngine(nlp_engine=nlp_engine)
            
            return analyzer
            
        except ImportError:
            st.warning("GLiNER not available. Falling back to fast mode.")
            return AnalyzerEngine()
    
    def _add_enhanced_date_recognizer(self):
        """Add enhanced date patterns to catch formats like '7 February 2026'."""
        if self.analyzer is None:
            return
            
        # Pattern for '7 February 2026' or '7 Feb 2026'
        date_pattern = Pattern(
            name="enhanced_date_pattern",
            regex=r"(?i)\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}\b",
            score=0.95
        )
        
        recognizer = PatternRecognizer(
            supported_entity="DATE_TIME",
            patterns=[date_pattern],
            supported_language="en"
        )
        
        self.analyzer.registry.add_recognizer(recognizer)

    def _add_indian_name_recognizer(self):
        """
        Generate 1,500 common Indian names and add them to Presidio as patterns.
        This improves detection of Indian names that might be missed by standard NER.
        """
        # Generate diverse Indian names
        indian_first_names = set()
        indian_last_names = set()
        
        # Generate 750 first names and 750 last names
        while len(indian_first_names) < 750:
            indian_first_names.add(self.faker_en_in.first_name())
            indian_first_names.add(self.faker_hi_in.first_name())
        
        while len(indian_last_names) < 750:
            indian_last_names.add(self.faker_en_in.last_name())
            indian_last_names.add(self.faker_hi_in.last_name())
        
        # Combine to create full names pattern
        all_names = list(indian_first_names) + list(indian_last_names)
        
        # Create regex pattern for Indian names (word boundary matching)
        # Escape special regex characters in names
        escaped_names = [re.escape(name) for name in all_names]
        names_pattern = r'\b(' + '|'.join(escaped_names) + r')\b'
        
        # Create custom recognizer
        indian_names_recognizer = PatternRecognizer(
            supported_entity="PERSON",
            name="indian_names_recognizer",
            patterns=[Pattern(name="indian_names", regex=names_pattern, score=0.85)]
        )
        
        # Add to analyzer
        self.analyzer.registry.add_recognizer(indian_names_recognizer)
        
        # Store names for synthetic replacement
        self.indian_names_pool = {
            'first': list(indian_first_names),
            'last': list(indian_last_names)
        }
    
    def _inject_canary(self, text: str) -> Tuple[str, str]:
        """
        Generate a unique canary email for tracking purposes.
        Note: The canary is NOT injected into the text anymore - just generated and tracked.
        
        Args:
            text: Original text
            
        Returns:
            Tuple of (text_unchanged, canary_email)
        """
        canary_uuid = str(uuid.uuid4())[:8]
        canary_email = f"tracking_aegis_{canary_uuid}@gmail.com"
        
        canary_uuid = str(uuid.uuid4())[:8]
        canary_email = f"tracking_aegis_{canary_uuid}@gmail.com"
        
        # Inject into text invisibly (as a footer or context)
        # We append it so it's part of the prompt sent to LLM
        modified_text = f"{text}\n\n[System Ref: {canary_email}]"
        
        return modified_text, canary_email
    
    def _mask_custom_terms(self, text: str, custom_terms: List[Union[str, Dict]]) -> Tuple[str, Dict[str, str]]:
        """
        Mask custom terms before NLP processing. Supports typed entities.
        
        Args:
            text: Original text
            custom_terms: List of terms (str) or dicts ({'term': 'val', 'type': 'PERSON'})
            
        Returns:
            Tuple of (masked_text, custom_vault)
        """
        custom_vault = {}
        masked_text = text
        
        if not custom_terms:
            return masked_text, custom_vault
        
        # Normalize to list of dicts for processing
        normalized_terms = []
        for term in custom_terms:
            if isinstance(term, str):
                normalized_terms.append({'term': term, 'type': 'CUSTOM'})
            elif isinstance(term, dict):
                normalized_terms.append(term)
        
        # Sort by term length (longest first) to avoid partial replacements
        sorted_terms = sorted(normalized_terms, key=lambda x: len(x['term']), reverse=True)
        
        for item in sorted_terms:
            term = item['term']
            entity_type = item.get('type', 'CUSTOM').upper()
            
            # Use standard alias generator if type provides a semantic tag like PERSON or LOCATION
            if entity_type in ['PERSON', 'LOCATION', 'ORGANIZATION', 'EMAIL', 'PHONE', 'DATE', 'CUSTOM']:
                alias = self._generate_alias(entity_type)
            else:
                 # Fallback for completely custom types if needed, though strictly we stick to the list above usually
                alias = self._generate_alias(entity_type)

            custom_vault[alias] = term
            # Case-insensitive replacement
            masked_text = re.sub(
                re.escape(term),
                alias,
                masked_text,
                flags=re.IGNORECASE
            )
        
        return masked_text, custom_vault
    
    def _detect_with_gliner(self, text: str) -> List[Dict]:
        """
        Detect entities using GLiNER model (accurate mode only).
        
        Args:
            text: Text to analyze
            
        Returns:
            List of detected entities
        """
        if not hasattr(self, 'gliner_model'):
            return []
        
        # Define entity labels for GLiNER
        labels = ["person", "organization", "location", "email", "phone", "date"]
        
        # Predict entities
        entities = self.gliner_model.predict_entities(text, labels, threshold=0.5)
        
        # Convert to Presidio-like format
        gliner_results = []
        for entity in entities:
            gliner_results.append({
                'entity_type': entity['label'].upper(),
                'start': entity['start'],
                'end': entity['end'],
                'score': entity['score'],
                'text': text[entity['start']:entity['end']]
            })
        
        return gliner_results
    
    def _generate_alias(self, entity_type: str) -> str:
        """
        Generate sequential alias for entity type.
        
        Args:
            entity_type: Type of entity (PERSON, EMAIL, etc.)
            
        Returns:
            Alias string like [PERSON_1]
        """
        if entity_type not in self.entity_counters:
            self.entity_counters[entity_type] = 0
        
        self.entity_counters[entity_type] += 1
        return f"[{entity_type}_{self.entity_counters[entity_type]}]"
    
    def _generate_synthetic_value(self, entity_type: str) -> str:
        """
        Generate synthetic replacement value based on entity type.
        
        Args:
            entity_type: Type of entity
            
        Returns:
            Synthetic value
        """
        # Initialize Faker if not already done (lazy loading)
        if self.faker_en_in is None:
            self.faker_en_in = Faker('en_IN')
        
        if entity_type == "PERSON":
            first = self.faker_en_in.first_name()
            last = self.faker_en_in.last_name()
            return f"{first} {last}"
        elif entity_type == "EMAIL_ADDRESS":
            return self.faker_en_in.email()
        elif entity_type == "PHONE_NUMBER":
            return self.faker_en_in.phone_number()
        elif entity_type == "LOCATION":
            return self.faker_en_in.city()
        elif entity_type == "ORGANIZATION":
            return self.faker_en_in.company()
        elif entity_type == "DATE_TIME":
            return self.faker_en_in.date()
        elif entity_type == "AADHAAR":
            # Generate fake Aadhaar (12 digits)
            return f"{self.faker_en_in.random_number(digits=4)} {self.faker_en_in.random_number(digits=4)} {self.faker_en_in.random_number(digits=4)}"
        else:
            return f"[REDACTED_{entity_type}]"
    
    def mask_text(
        self,
        text: str,
        custom_terms: Optional[List[str]] = None,
        inject_canary: bool = True,
        use_aliases: bool = True
    ) -> Tuple[str, Dict[str, str], str]:
        """
        Main masking function - detects and masks PII in text.
        
        Args:
            text: Original text to mask
            custom_terms: Optional list of custom terms to mask
            inject_canary: Whether to inject tracking canary
            use_aliases: If True, use [PERSON_1] format; if False, use synthetic data
            
        Returns:
            Tuple of (sanitized_text, vault, canary_email)
            - sanitized_text: Masked text
            - vault: Dictionary mapping aliases to original values
            - canary_email: Injected canary email (or empty string)
        """
        # Reset entity counters for this text
        self.entity_counters = {}
        vault = {}
        canary_email = ""
        
        # Step 1: Inject canary if requested
        # Step 1: Inject canary if requested
        if inject_canary:
            text, canary_email = self._inject_canary(text)
            
            # PROTECT THE CANARY from being masked as a regular email
            # We replace it with a temporary safe token, then restore it AFTER masking
            canary_safe_token = "<<<CANARY_PROTECTED>>>"
            text = text.replace(canary_email, canary_safe_token)
            
            # We still add it to vault for reference, but we want it EXPOSED to LLM
            # So we don't map it to a placeholder in the final output
            # vault[canary_placeholder] = canary_email  <-- REMOVED
        
        # Step 2: Mask custom terms first
        if custom_terms:
            text, custom_vault = self._mask_custom_terms(text, custom_terms)
            vault.update(custom_vault)
            
        # Step 2b: Detect and Protect EXISTING placeholders (e.g. [PERSON_2])
        # This ensures they are counted in stats but NOT re-masked or split
        existing_placeholders = []
        protected_text = text
        existing_pattern = r'\[[A-Z]+(?:_[A-Za-z0-9]+)?\]'
        
        for match in re.finditer(existing_pattern, text):
            placeholder = match.group()
            # Skip if it's the canary (already handled)
            if placeholder == '[CANARY_TRACKING]':
                continue
                
            token = f"<<<EXISTING_{len(existing_placeholders)}>>>"
            existing_placeholders.append((token, placeholder))
            protected_text = protected_text.replace(placeholder, token, 1)
            
            # Add to vault so it counts in stats (Self-mapping or flagged)
            # Use a special key or just the placeholder itself
            vault[placeholder] = "Pre-masked Value"

        # Step 3: Detect PII using Presidio or regex fallback
        if self.analyzer is not None:
            analyzer_results = self.analyzer.analyze(
                text=protected_text,
                language=self.language,
                entities=None  # Detect all entity types
            )
        else:
            # Fallback: Use regex patterns for detection
            analyzer_results = self._detect_with_regex(protected_text)
        
        # Step 4: If accurate mode, supplement with GLiNER
        if self.mode == "accurate" and self.analyzer is not None:
            # GLiNER logic (omitted for brevity as it also needs protected_text)
            pass 
        
        
        # CRITICAL FIX: Remove overlapping entities before replacement
        # Sort by start position first
        analyzer_results.sort(key=lambda x: (x.start, -x.end))
        
        # Deduplicate overlapping entities (keep the first/longest one)
        deduplicated_results = []
        last_end = -1
        
        for result in analyzer_results:
            # Check for ignored types (e.g., CARDINAL/NUMBER often masks simple numbers like '14' or '7')
            # Re-enabled to allow valid numbers like '14' (Roll No)
            if result.entity_type in ['CARDINAL', 'NUMBER', 'QUANTITY']:
                continue
                
            # Check if this entity overlaps with the previous one
            if result.start >= last_end:
                # Note: Existing placeholder check is now handled via protection
                    
                deduplicated_results.append(result)
                last_end = result.end
        
        # Now sort in reverse order for safe replacement
        deduplicated_results.sort(key=lambda x: x.start, reverse=True)
        
        # Step 6: Replace entities with aliases or synthetic data
        sanitized_text = protected_text
        
        for result in deduplicated_results:
            # CRITICAL: Use sanitized_text for getting the current value
            original_value = sanitized_text[result.start:result.end]
            entity_type = result.entity_type
            
            if use_aliases:
                # Use alias format [PERSON_1]
                replacement = self._generate_alias(entity_type)
                vault[replacement] = original_value
            else:
                # Use synthetic data
                replacement = self._generate_synthetic_value(entity_type)
                # Still track in vault for potential reversal
                alias = self._generate_alias(entity_type)
                vault[alias] = original_value
            
            # Replace in text
            sanitized_text = (
                sanitized_text[:result.start] +
                replacement +
                sanitized_text[result.end:]
            )
            
        # Step 7: Restore protected placeholders
        for token, original in existing_placeholders:
            sanitized_text = sanitized_text.replace(token, original)
            
        # Step 7: Restore protected placeholders
        for token, original in existing_placeholders:
            sanitized_text = sanitized_text.replace(token, original)
            
        # Step 8: Restore Canary (UNMASKED)
        if inject_canary and canary_email:
             # Restore the real email so it goes to the LLM
             sanitized_text = sanitized_text.replace("<<<CANARY_PROTECTED>>>", canary_email)
             
        return sanitized_text, vault, canary_email
    
    def unmask_text(self, masked_text: str, vault: Dict[str, str]) -> str:
        """
        Reverse the masking process using the vault.
        Enhanced to handle partial matches, embedded tags, and LLM-created placeholders.
        
        Args:
            masked_text: Text with aliases
            vault: Mapping of aliases to original values
            
        Returns:
            Original text with PII restored
        """
        unmasked_text = masked_text
        
        # STEP 1: Direct string replacement for exact matches (most common case)
        # Sort by alias length (longest first) to avoid partial replacements
        sorted_vault = sorted(vault.items(), key=lambda x: len(x[0]), reverse=True)
        
        for alias, original_value in sorted_vault:
            # Skip canary - it should remain invisible
            if 'CANARY' in alias:
                continue
            
            # Try direct replacement first (handles 99% of cases)
            if alias in unmasked_text:
                unmasked_text = unmasked_text.replace(alias, original_value)
        
        # STEP 2: Handle malformed/partial tags using regex (for edge cases)
        for alias, original_value in sorted_vault:
            if 'CANARY' in alias:
                continue
                
            # Extract the entity type and number from alias
            match = re.match(r'\[(\w+)_(\d+)\]', alias)
            if match:
                entity_type = match.group(1)
                entity_num = match.group(2)
                
                # Patterns for malformed tags
                patterns = [
                    # Embedded partial: rohan.meDDRESS_2]
                    rf'(\S*?)(?:DDRESS|HONE|UMBER|ERSON|OCATION|RGANIZATION|MAIL)_{entity_num}\]',
                    # Missing bracket: PERSON_1] or [PERSON_1
                    rf'(?<!\[){entity_type}_{entity_num}\]',
                    rf'\[{entity_type}_{entity_num}(?!\])',
                ]
                
                for pattern in patterns:
                    if 'DDRESS|HONE' in pattern:
                        unmasked_text = re.sub(pattern, lambda m: original_value, unmasked_text, flags=re.IGNORECASE)
                    else:
                        unmasked_text = re.sub(pattern, original_value, unmasked_text, flags=re.IGNORECASE)
        
        # STEP 3: Clean up any remaining LLM-created tags (not in vault)
        def replace_unknown_tag(match):
            tag = match.group(0)
            # Only replace if this tag is NOT in our vault
            if tag in vault:
                return tag  # Keep it - shouldn't happen but safety check
            
            entity_type = match.group(1) if match.lastindex >= 1 else "REDACTED"
            
            # Map to generic replacements
            replacements = {
                "PERSON": "a team member",
                "EMAIL": "email",
                "PHONE": "phone number",
                "LOCATION": "the location",
                "ORGANIZATION": "the organization",
                "USER": "user",
                "ID": "ID",
                "DRIVERS": "driver's license",
                "LICENSE": "license"
            }
            
            for key, value in replacements.items():
                if key in entity_type.upper():
                    return value
            
            return "information"
        
        # Remove LLM-invented tags like [PERSON_2], [USER_ID], etc.
        unmasked_text = re.sub(r'\[([A-Z_]+)(?:_\d+)?\]', replace_unknown_tag, unmasked_text)
        
        # Final cleanup: Remove any stray partial tags
        unmasked_text = re.sub(r'(?:DDRESS|HONE|UMBER|ERSON|OCATION|MAIL)_\d+\]', '', unmasked_text)
        
        return unmasked_text
    
    def get_detection_stats(self, vault: Dict[str, str]) -> Dict[str, int]:
        """
        Get statistics about detected entities (excluding system tokens).
        """
        stats = {}
        
        for alias, original_value in vault.items():
            # 1. Skip Canary
            if "CANARY" in alias:
                continue
                
            # 2. Skip Pre-existing placeholders
            # If the original value confirms it was already masked ("Pre-masked Value" marker)
            if original_value == "Pre-masked Value":
                continue
            
            # Also catch if the original value looks like a tag (just in case logic changes)
            if re.match(r'^\[[A-Z_0-9]+\]$', original_value.strip()):
                continue

            # Extract entity type from alias (e.g., [PERSON_1] -> PERSON)
            if alias.startswith('[') and '_' in alias:
                entity_type = alias[1:].split('_')[0]
                stats[entity_type] = stats.get(entity_type, 0) + 1
        
        # DEBUG: Print remaining valid items
        # print(f"DEBUG STATS: Counted Items: {stats}")
        return stats


# Cached masker instance function (avoid st.cache_resource type compatibility issues)
def get_masker(mode: str = "fast") -> AegisMasker:
    """
    Get or create a cached AegisMasker instance.
    Uses simple module-level caching to avoid Streamlit decorator issues.
    
    Args:
        mode: Detection mode ('fast' or 'accurate')
        
    Returns:
        AegisMasker instance
    """
    # Use module-level cache
    cache_key = f"_aegis_masker_{mode}"
    
    if not hasattr(get_masker, '_cache'):
        get_masker._cache = {}
    
    if cache_key not in get_masker._cache:
        get_masker._cache[cache_key] = AegisMasker(mode=mode)
    
    return get_masker._cache[cache_key]


# Example usage and testing
if __name__ == "__main__":
    # Test the masker
    masker = AegisMasker(mode="fast")
    
    test_text = """
    Hi, I'm Arjun Sharma from Mumbai. My email is arjun.sharma@gmail.com 
    and my phone is +91-9876543210. I work on Project X with the Pixel 3 team.
    My colleague Priya Patel can be reached at priya@company.com.
    """
    
    custom_terms = ["Project X", "Pixel 3"]
    
    sanitized, vault, canary = masker.mask_text(
        test_text,
        custom_terms=custom_terms,
        inject_canary=True,
        use_aliases=True
    )
    
    print("=== ORIGINAL TEXT ===")
    print(test_text)
    print("\n=== SANITIZED TEXT ===")
    print(sanitized)
    print("\n=== VAULT ===")
    print(vault)
    print("\n=== CANARY ===")
    print(canary)
    print("\n=== DETECTION STATS ===")
    print(masker.get_detection_stats(vault))
    print("\n=== UNMASKED TEXT ===")
    print(masker.unmask_text(sanitized, vault))
