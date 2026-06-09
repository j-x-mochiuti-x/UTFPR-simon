"""
Main orchestration module for TE classification system.
"""

import logging
import csv
import argparse
from pathlib import Path
from typing import Dict, List, Any, Tuple
from tqdm import tqdm

from utils import (
    load_config, get_full_path, create_directories, 
    load_processed_list, save_processed_list,
    load_description, save_description,
    setup_logging, get_pdf_files, check_device
)
from pdf_processor import PDFProcessor
from vision_analyzer import VisionAnalyzer
from vector_store import VectorStore
from classifier import TEClassifier
from prompts import VISION_ANALYSIS_PROMPT, EXPERT_DECISION_PROMPT

logger = logging.getLogger(__name__)


class TEClassificationPipeline:
    """Main pipeline for TE classification."""
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize pipeline.
        
        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.base_dir = config['base_dir']
        self.device = check_device()
        
        # Initialize components
        pdf_cfg = config['pdf_processing']
        self.pdf_processor = PDFProcessor(
            dpi=pdf_cfg['dpi'],
            max_pages=pdf_cfg.get('max_pages', 10)
        )
        
        model_cfg = config['models']
        ollama_cfg = config['ollama']
        self.vision_analyzer = VisionAnalyzer(
            model=model_cfg['vision_model'],
            base_url=ollama_cfg['base_url'],
            timeout=ollama_cfg['timeout']
        )
        
        self.vector_store = VectorStore(
            persist_dir=config['vectordb']['persist_directory'],
            collection_name=config['vectordb']['collection_name'],
            embedding_model=config['embeddings']['model'],
            device=self.device
        )
        
        self.classifier = TEClassifier(
            model=model_cfg['reason_model'],
            base_url=ollama_cfg['base_url'],
            timeout=ollama_cfg['timeout']
        )
        
        # Load cache
        self.processed_stems = load_processed_list(config['cache']['processed_file'])
        
        # Results storage
        self.results = []
    
    def run(self) -> None:
        """Run complete classification pipeline."""
        try:
            logger.info("="*60)
            logger.info("Starting TE Classification Pipeline")
            logger.info("="*60)
            
            # Step 1-3: Process examples and build vector store
            logger.info("\n--- PHASE 1: Learning from Examples ---")
            self._process_examples()
            
            # Step 4-7: Classify unknown elements
            logger.info("\n--- PHASE 2: Classifying Unknown Elements ---")
            self._classify_unknowns()
            
            # Generate output
            logger.info("\n--- PHASE 3: Generating Output ---")
            self._save_results()
            
            logger.info("="*60)
            logger.info("Pipeline completed successfully")
            logger.info("="*60)
        
        except Exception as e:
            logger.error(f"Pipeline failed: {e}", exc_info=True)
            raise
    
    def _process_examples(self) -> None:
        """Process example PDFs and build vector store."""
        folders_cfg = self.config['folders']
        cache_cfg = self.config['cache']
        
        example_classes = [
            (folders_cfg['good'], 'KEEP'),
            (folders_cfg['bad'], 'REMOVE'),
            (folders_cfg['trim'], 'TRIM')
        ]
        
        total_examples = 0
        for folder_name, class_label in example_classes:
            folder_path = get_full_path(self.base_dir, folder_name)
            pdf_files = get_pdf_files(folder_path)
            
            logger.info(f"\nProcessing {class_label} examples ({len(pdf_files)} files)...")
            
            for pdf_path in tqdm(pdf_files, desc=f"{class_label} examples"):
                try:
                    pdf_stem = pdf_path.stem
                    
                    # Check if already processed
                    if pdf_stem in self.processed_stems:
                        logger.debug(f"Skipping already processed: {pdf_stem}")
                        continue
                    
                    # Try to load cached description
                    description = load_description(pdf_stem, cache_cfg['descriptions_dir'])
                    
                    if not description:
                        # Extract images and analyze
                        image_paths = self.pdf_processor.pdf_to_images(pdf_path)
                        image_bytes_list = [
                            self.pdf_processor.get_image_bytes(img) for img in image_paths
                        ]
                        
                        # Analyze with vision model
                        description = self.vision_analyzer.analyze_pdf_images(
                            image_bytes_list,
                            VISION_ANALYSIS_PROMPT
                        )
                        
                        # Save to cache
                        save_description(pdf_stem, description, cache_cfg['descriptions_dir'])
                        
                        # Cleanup temporary images
                        self.pdf_processor.cleanup_temp_images(image_paths)
                    
                    # Add to vector store
                    self.vector_store.add_example(
                        file_stem=pdf_stem,
                        classification=class_label,
                        description=description,
                        file_path=str(pdf_path)
                    )
                    
                    # Mark as processed
                    self.processed_stems.add(pdf_stem)
                    total_examples += 1
                
                except Exception as e:
                    logger.error(f"Failed to process {pdf_path}: {e}")
                    continue
        
        # Save processed list
        save_processed_list(cache_cfg['processed_file'], self.processed_stems)
        
        logger.info(f"\nProcessed {total_examples} examples")
        
        # Show vector store stats
        stats = self.vector_store.get_collection_stats()
        logger.info(f"Vector store: {stats['total_items']} items")
        for class_label, count in stats['class_distribution'].items():
            logger.info(f"  {class_label}: {count}")
    
    def _classify_unknowns(self) -> None:
        """Classify unknown TE elements."""
        folders_cfg = self.config['folders']
        cache_cfg = self.config['cache']
        embeddings_cfg = self.config['embeddings']
        
        folder_path = get_full_path(self.base_dir, folders_cfg['unknown'])
        pdf_files = get_pdf_files(folder_path)
        
        logger.info(f"\nClassifying {len(pdf_files)} unknown elements...")
        
        for pdf_path in tqdm(pdf_files, desc="Classifying unknowns"):
            try:
                pdf_stem = pdf_path.stem
                
                # Try to load cached description
                description = load_description(pdf_stem, cache_cfg['descriptions_dir'])
                
                if not description:
                    # Extract images and analyze
                    image_paths = self.pdf_processor.pdf_to_images(pdf_path)
                    image_bytes_list = [
                        self.pdf_processor.get_image_bytes(img) for img in image_paths
                    ]
                    
                    # Analyze with vision model
                    description = self.vision_analyzer.analyze_pdf_images(
                        image_bytes_list,
                        VISION_ANALYSIS_PROMPT
                    )
                    
                    # Save to cache
                    save_description(pdf_stem, description, cache_cfg['descriptions_dir'])
                    
                    # Cleanup temporary images
                    self.pdf_processor.cleanup_temp_images(image_paths)
                
                # Search for similar examples
                similar_examples = self.vector_store.search_similar(
                    description,
                    top_k=embeddings_cfg['top_k']
                )
                
                # Classify using expert decision
                classification = self.classifier.classify(
                    current_description=description,
                    similar_examples=similar_examples,
                    expert_prompt=EXPERT_DECISION_PROMPT,
                    max_retries=self.config['ollama']['max_retries']
                )
                
                # Store result
                self.results.append({
                    'TE_id': pdf_stem,
                    'Decision': classification['decision'],
                    'Confidence': f"{classification['confidence']:.2f}",
                    'Reasoning': classification['reasoning']
                })
                
                logger.debug(f"{pdf_stem}: {classification['decision']} ({classification['confidence']:.2f})")
            
            except Exception as e:
                logger.error(f"Failed to classify {pdf_path}: {e}")
                # Add error result
                self.results.append({
                    'TE_id': pdf_path.stem,
                    'Decision': 'REMOVE',
                    'Confidence': '0.00',
                    'Reasoning': f'Classification error: {str(e)[:50]}'
                })
                continue
    
    def _save_results(self) -> None:
        """Save classification results to CSV."""
        output_file = Path(self.config['output']['results_file'])
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_file, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['TE_id', 'Decision', 'Confidence', 'Reasoning'])
            writer.writeheader()
            writer.writerows(self.results)
        
        logger.info(f"\nSaved {len(self.results)} results to {output_file}")
        
        # Print summary
        decision_counts = {}
        for result in self.results:
            decision = result['Decision']
            decision_counts[decision] = decision_counts.get(decision, 0) + 1
        
        logger.info("\nClassification Summary:")
        for decision in ['KEEP', 'REMOVE', 'TRIM']:
            count = decision_counts.get(decision, 0)
            pct = (count / len(self.results) * 100) if self.results else 0
            logger.info(f"  {decision}: {count} ({pct:.1f}%)")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Automatic Transposable Element classification system"
    )
    parser.add_argument('--config', default='config.yaml', help='Config file path')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    
    args = parser.parse_args()
    
    # Load config
    config = load_config(args.config)
    
    # Setup logging
    if args.debug:
        config['logging']['level'] = 'DEBUG'
    setup_logging(config)
    
    # Create directories
    create_directories(config)
    
    # Run pipeline
    pipeline = TEClassificationPipeline(config)
    pipeline.run()


if __name__ == '__main__':
    main()
