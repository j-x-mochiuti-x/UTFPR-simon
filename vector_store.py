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
        Initialize vector store.
        
        Args:
            persist_dir: Directory for ChromaDB persistence
            collection_name: Name of collection to create/use
            embedding_model: HuggingFace model ID for embeddings
            device: 'cpu' or 'cuda'
        """
        self.persist_dir = persist_dir
        self.collection_name = collection_name
        self.device = device
        
        # Initialize ChromaDB
        Path(persist_dir).mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=persist_dir)
        logger.info(f"Initialized ChromaDB at {persist_dir}")
        
        # Initialize embeddings model
        logger.info(f"Loading embeddings model: {embedding_model}")
        self.embedding_model = SentenceTransformer(embedding_model, device=device)
        logger.info("Embeddings model loaded")
        
        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        logger.info(f"Collection '{collection_name}' ready")
    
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
        """
        # Convert description to text for embedding
        text = self._description_to_text(description)
        
        # Generate embedding
        embedding = self.embedding_model.encode(text, convert_to_tensor=False).tolist()
        
        # Add to collection
        self.collection.add(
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
        """
        # Convert query to text and generate embedding
        text = self._description_to_text(description)
        query_embedding = self.embedding_model.encode(text, convert_to_tensor=False).tolist()
        
        # Search in collection
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k * 3  # Get more results to filter by class
        )
        
        # Organize by class
        by_class = {"KEEP": [], "REMOVE": [], "TRIM": []}
        
        if results and results['ids'] and len(results['ids']) > 0:
            for i, doc_id in enumerate(results['ids'][0]):
                metadata = results['metadatas'][0][i]
                class_label = metadata.get('class', 'UNKNOWN')
                
                example = {
                    'id': doc_id,
                    'file': metadata.get('file', ''),
                    'description': results['documents'][0][i],
                    'distance': results['distances'][0][i] if results['distances'] else 0.0,
                    'similarity': 1.0 - (results['distances'][0][i] if results['distances'] else 1.0)
                }
                
                if class_label in by_class and len(by_class[class_label]) < top_k:
                    by_class[class_label].append(example)
        
        logger.info(f"Found {sum(len(v) for v in by_class.values())} similar examples")
        return by_class
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the collection.
        
        Returns:
            Dictionary with collection statistics
        """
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
    
    def _description_to_text(self, description: Dict[str, Any]) -> str:
        """
        Convert description dictionary to text for embedding.
        
        Args:
            description: Visual description
        
        Returns:
            Text representation
        """
        parts = []
        
        for key in ['coverage', 'continuity', 'terminal_regions', 'dotplot',
                   'protein_domains', 'truncation_signs', 'chimerism_signs',
                   'overall_quality']:
            if key in description:
                value = description[key]
                if isinstance(value, str):
                    parts.append(f"{key}: {value}")
        
        if 'signals' in description and isinstance(description['signals'], list):
            parts.append("signals: " + ", ".join(description['signals']))
        
        return " ".join(parts)
    
    def clear_collection(self) -> None:
        """Delete all items in collection."""
        self.client.delete_collection(name=self.collection_name)
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        logger.info("Collection cleared")
