"""
Vector database module - manages ChromaDB for example storage and similarity search.
"""

import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


class VectorStore:
    """Manage ChromaDB for TE example storage and retrieval."""
    
    def __init__(
        self,
        persist_dir: str,
        collection_name: str,
        embedding_model: str = "BAAI/bge-large-en-v1.5",
        device: str = "cpu"
    ):
        """
        Initialize vector store with connection validation.
        
        Args:
            persist_dir: Directory for ChromaDB persistence
            collection_name: Name of collection to create/use
            embedding_model: HuggingFace model ID for embeddings
            device: 'cpu' or 'cuda'
        
        Raises:
            RuntimeError: If embedding model cannot be loaded or tested
            Exception: If ChromaDB initialization fails
        """
        self.persist_dir = persist_dir
        self.collection_name = collection_name
        self.device = device
        
        # Initialize ChromaDB
        try:
            Path(persist_dir).mkdir(parents=True, exist_ok=True)
            self.client = chromadb.PersistentClient(path=persist_dir)
            logger.info(f"Initialized ChromaDB at {persist_dir}")
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB: {e}")
            raise
        
        # Initialize and test embeddings model
        self.embedding_model = self._load_and_test_embedding_model(embedding_model, device)
        
        # Get or create collection
        try:
            self.collection = self.client.get_or_create_collection(
                name=collection_name,
                metadata={"hnsw:space": "cosine"}
            )
            logger.info(f"Collection '{collection_name}' ready")
        except Exception as e:
            logger.error(f"Failed to create/get collection '{collection_name}': {e}")
            raise
    
    def _load_and_test_embedding_model(self, embedding_model: str, device: str) -> SentenceTransformer:
        """
        Load embedding model and verify it works with a test encoding.
        
        Args:
            embedding_model: HuggingFace model ID
            device: Device to use ('cpu' or 'cuda')
        
        Returns:
            Loaded SentenceTransformer model
        
        Raises:
            RuntimeError: If model cannot be loaded or fails test encoding
        """
        try:
            logger.info(f"Loading embeddings model: {embedding_model} on device: {device}")
            model = SentenceTransformer(embedding_model, device=device)
            logger.info("Embeddings model loaded successfully")
            
            # Test the model with a simple encoding
            try:
                test_text = "test encoding"
                test_embedding = model.encode(test_text, convert_to_tensor=False)
                embedding_dim = len(test_embedding)
                logger.info(f"Embedding model test successful (dimension: {embedding_dim})")
                return model
            except Exception as e:
                logger.error(f"Embedding model test encoding failed: {e}")
                raise RuntimeError(f"Embedding model test failed: {e}") from e
        
        except Exception as e:
            logger.error(f"Failed to load embeddings model '{embedding_model}': {e}")
            raise RuntimeError(f"Cannot load embedding model: {e}") from e
    
    def add_example(
        self,
        file_stem: str,
        classification: str,
        description: Dict[str, Any],
        file_path: str
    ) -> None:
        """
        Add example to vector store.
        
        Args:
            file_stem: PDF filename stem (unique ID)
            classification: Class label (KEEP, REMOVE, TRIM)
            description: Visual description dictionary
            file_path: Full path to PDF
        
        Raises:
            ValueError: If description is empty or invalid
            RuntimeError: If embedding or storage fails
        """
        # Validate and convert description to text
        text = self._description_to_text(description)
        if not text or text.isspace():
            logger.warning(f"Skipping {file_stem}: empty description after conversion")
            raise ValueError(f"Empty description for {file_stem}")
        
        # Generate embedding with error handling
        try:
            embedding = self.embedding_model.encode(text, convert_to_tensor=False).tolist()
        except Exception as e:
            logger.error(f"Failed to encode embedding for {file_stem}: {e}")
            raise RuntimeError(f"Embedding failed for {file_stem}: {e}") from e
        
        # Add to collection with error handling
        try:
            self.collection.upsert(
                ids=[file_stem],
                embeddings=[embedding],
                documents=[text],
                metadatas=[{
                    "class": classification,
                    "file": file_path,
                    "coverage": description.get("coverage", "")[:200],
                    "quality": description.get("overall_quality", "")[:200]
                }]
            )
            logger.info(f"Added {file_stem} as {classification}")
        except Exception as e:
            logger.error(f"Failed to add {file_stem} to collection: {e}")
            raise RuntimeError(f"Failed to store example: {e}") from e
    
    def search_similar(
        self,
        description: Dict[str, Any],
        top_k: int = 5
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Search for similar examples by class.
        
        Args:
            description: Visual description to match
            top_k: Number of results per class
        
        Returns:
            Dictionary with 'KEEP', 'REMOVE', 'TRIM' keys containing similar examples
            Example:
            {
                'KEEP': [{'id': '...', 'file': '...', 'similarity': 0.95, ...}, ...],
                'REMOVE': [...],
                'TRIM': [...]
            }
        """
        # Convert query to text and generate embedding
        text = self._description_to_text(description)
        if not text or text.isspace():
            logger.warning("Empty query description, returning empty results")
            return {"KEEP": [], "REMOVE": [], "TRIM": []}
        
        try:
            query_embedding = self.embedding_model.encode(text, convert_to_tensor=False).tolist()
        except Exception as e:
            logger.error(f"Failed to encode query embedding: {e}")
            return {"KEEP": [], "REMOVE": [], "TRIM": []}
        
        # Search in collection
        try:
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k * 3  # Get more results to filter by class
            )
        except Exception as e:
            logger.error(f"Vector search failed: {e}")
            return {"KEEP": [], "REMOVE": [], "TRIM": []}
        
        # Organize by class
        by_class = {"KEEP": [], "REMOVE": [], "TRIM": []}
        
        if results and results['ids'] and len(results['ids']) > 0:
            for i, doc_id in enumerate(results['ids'][0]):
                metadata = results['metadatas'][0][i]
                class_label = metadata.get('class', 'UNKNOWN')
                
                # Calculate similarity with proper clamping to [0, 1]
                distance = results['distances'][0][i] if results['distances'] else 1.0
                similarity = 1.0 - distance
                similarity = max(0.0, min(1.0, similarity))  # Clamp to [0, 1]
                
                example = {
                    'id': doc_id,
                    'file': metadata.get('file', ''),
                    'description': results['documents'][0][i],
                    'distance': distance,
                    'similarity': similarity
                }
                
                if class_label in by_class and len(by_class[class_label]) < top_k:
                    by_class[class_label].append(example)
        
        total_found = sum(len(v) for v in by_class.values())
        logger.info(f"Found {total_found} similar examples (KEEP: {len(by_class['KEEP'])}, REMOVE: {len(by_class['REMOVE'])}, TRIM: {len(by_class['TRIM'])})")
        return by_class
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the collection.
        
        Returns:
            Dictionary with collection statistics:
            {
                'total_items': int,
                'class_distribution': {'KEEP': int, 'REMOVE': int, 'TRIM': int, ...}
            }
        """
        try:
            count = self.collection.count()
            
            # Get class distribution
            all_items = self.collection.get()
            class_dist = {}
            if all_items and all_items['metadatas']:
                for metadata in all_items['metadatas']:
                    class_label = metadata.get('class', 'UNKNOWN')
                    class_dist[class_label] = class_dist.get(class_label, 0) + 1
            
            return {
                'total_items': count,
                'class_distribution': class_dist
            }
        except Exception as e:
            logger.error(f"Failed to get collection stats: {e}")
            return {
                'total_items': 0,
                'class_distribution': {}
            }
    
    def _description_to_text(self, description: Dict[str, Any]) -> str:
        """
        Convert description dictionary to text for embedding.
        
        Extracts relevant fields from description dict and concatenates them
        into a single text representation suitable for embedding.
        
        Args:
            description: Visual description dictionary
        
        Returns:
            Text representation (may be empty if description is empty)
        """
        if not description or not isinstance(description, dict):
            logger.debug("Empty or invalid description provided")
            return ""
        
        parts = []
        
        # Include all standard fields from vision model output
        for key in ['coverage', 'continuity', 'terminal_regions', 'dotplot',
                   'protein_domains', 'truncation_signs', 'chimerism_signs',
                   'overall_quality']:
            if key in description:
                value = description[key]
                if isinstance(value, str) and value.strip():
                    parts.append(f"{key}: {value}")
        
        # Include signals if present
        if 'signals' in description and isinstance(description['signals'], list):
            signals = [s for s in description['signals'] if isinstance(s, str) and s.strip()]
            if signals:
                parts.append("signals: " + ", ".join(signals))
        
        return " ".join(parts)
    
    def clear_collection(self) -> None:
        """
        Delete all items in collection and recreate it empty.
        
        Use this when starting fresh or resetting the vector store.
        
        Raises:
            RuntimeError: If collection deletion/recreation fails
        """
        try:
            self.client.delete_collection(name=self.collection_name)
            logger.info(f"Deleted collection '{self.collection_name}'")
            
            self.collection = self.client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"}
            )
            logger.info(f"Collection '{self.collection_name}' recreated empty")
        except Exception as e:
            logger.error(f"Failed to clear collection: {e}")
            raise RuntimeError(f"Failed to clear collection: {e}") from e
