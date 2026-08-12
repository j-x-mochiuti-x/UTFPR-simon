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
        self.ollama_params = {
            'temperature': ollama_cfg.get('temperature', 0.0),
            'top_p': ollama_cfg.get('top_p', 1.0),
            'top_k': ollama_cfg.get('top_k', None),
            'seed': ollama_cfg.get('seed', None)
        }

        self.vision_analyzer = VisionAnalyzer(
            model=model_cfg['vision_model'],
            base_url=ollama_cfg['base_url'],
            timeout=ollama_cfg['timeout'],
            ollama_params=self.ollama_params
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
            timeout=ollama_cfg['timeout'],
            ollama_params={'temperature': 0.0}   # <- confirme se isso já existe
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
            logger.info(f"Ollama inference params: {self.ollama_params}")

            # Step 0: Convert all PDFs to images and save permanently
            logger.info("\n--- PHASE 0: Converting PDFs to Images ---")
            self._convert_all_pdfs_to_images()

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

    def _get_images_dir(self, class_label: str) -> Path:
        """
        Get permanent images directory for a given class label.
        Args:
            class_label: 'KEEP', 'REMOVE', 'TRIM', or 'unknown'
        Returns:
            Path to the images directory for that class
        """

        base_images_dir = Path(self.config['output']['images_dir'])
        class_dir = base_images_dir / class_label
        class_dir.mkdir(parents=True, exist_ok=True)
        return class_dir

    def _convert_pdf_to_permanent_images(
        self,
        pdf_path: Path,
        class_label: str
    ) -> List[Path]:
        """
        Convert a single PDF to images and save permanently by class.
        Skips conversion if images already exist for this PDF.
        Args:
            pdf_path: Path to the PDF file
            class_label: Class label used to determine output folder
        Returns:
            List of paths to saved images
        """

        images_dir = self._get_images_dir(class_label)
        pdf_stem = pdf_path.stem

        # Check if images already exist (skip if already converted)
        existing_images = sorted(images_dir.glob(f"{pdf_stem}_page_*.png"))

        if existing_images:
            logger.debug(f"Images already exist for {pdf_stem}, skipping conversion")
            return existing_images

        # Convert PDF to temporary images
        temp_image_paths = self.pdf_processor.pdf_to_images(pdf_path)

        # Copy images to permanent location
        permanent_paths = []
        for temp_path in temp_image_paths:
            permanent_path = images_dir / temp_path.name
            permanent_path.write_bytes(temp_path.read_bytes())
            permanent_paths.append(permanent_path)
            logger.debug(f"Saved image: {permanent_path}")

        # Cleanup temporary images
        self.pdf_processor.cleanup_temp_images(temp_image_paths)

        return permanent_paths

    def _convert_all_pdfs_to_images(self) -> None:
        """
        Phase 0: Convert all PDFs (examples + unknowns) to images.
        Images are saved permanently organized by class:
            output/images/KEEP/
            output/images/REMOVE/
            output/images/TRIM/
            output/images/unknown/
        """
        folders_cfg = self.config['folders']

        # Map folder → class label (including unknown)
        folders_to_convert = [
            (folders_cfg['good'],    'KEEP'),
            (folders_cfg['bad'],     'REMOVE'),
            (folders_cfg['trim'],    'TRIM'),
            (folders_cfg['unknown'], 'unknown'),
        ]

        total_converted = 0
        total_skipped = 0

        for folder_name, class_label in folders_to_convert:
            folder_path = get_full_path(self.base_dir, folder_name)
            pdf_files = get_pdf_files(folder_path)

            logger.info(f"\nConverting {class_label} PDFs ({len(pdf_files)} files) → output/images/{class_label}/")

            for pdf_path in tqdm(pdf_files, desc=f"Converting {class_label}"):
                try:
                    images_dir = self._get_images_dir(class_label)
                    existing = sorted(images_dir.glob(f"{pdf_path.stem}_page_*.png"))

                    if existing:
                        logger.debug(f"Skipping {pdf_path.stem}: already converted ({len(existing)} images)")
                        total_skipped += 1
                        continue

                    permanent_paths = self._convert_pdf_to_permanent_images(pdf_path, class_label)
                    total_converted += 1
                    logger.debug(f"Converted {pdf_path.stem}: {len(permanent_paths)} images saved")

                except Exception as e:
                    logger.error(f"Failed to convert {pdf_path}: {e}")

                    continue

        logger.info(f"\nPDF conversion complete: {total_converted} converted, {total_skipped} already existed")

    def _get_image_bytes_from_permanent(
        self,
        pdf_stem: str,
        class_label: str
    ) -> List[bytes]:

        """
        Load image bytes from permanent storage for a given PDF.
        Args:
            pdf_stem: PDF filename stem
            class_label: Class label to find the right folder
        Returns:
            List of image bytes, one per page
        """
        images_dir = self._get_images_dir(class_label)
        image_paths = sorted(images_dir.glob(f"{pdf_stem}_page_*.png"))

        if not image_paths:
            raise FileNotFoundError(
                f"No permanent images found for {pdf_stem} in {images_dir}. "
                f"Phase 0 may have failed for this file."
            )

        return [self.pdf_processor.get_image_bytes(p) for p in image_paths]

    def _process_examples(self) -> None:
        """Process example PDFs and build vector store."""
        folders_cfg = self.config['folders']
        cache_cfg = self.config['cache']

        example_classes = [
            (folders_cfg['good'],  'KEEP'),
            (folders_cfg['bad'],   'REMOVE'),
            (folders_cfg['trim'],  'TRIM')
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
                        # Load images from permanent storage (saved in Phase 0)
                        image_bytes_list = self._get_image_bytes_from_permanent(pdf_stem, class_label)

                        # Analyze with vision model
                        description = self.vision_analyzer.analyze_pdf_images(
                            image_bytes_list,
                            VISION_ANALYSIS_PROMPT,
                            file_id=pdf_stem
                        )
                        # Save to cache
                        save_description(pdf_stem, description, cache_cfg['descriptions_dir'])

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
                    # Load images from permanent storage (saved in Phase 0)
                    image_bytes_list = self._get_image_bytes_from_permanent(pdf_stem, 'unknown')

                    # Analyze with vision model
                    description = self.vision_analyzer.analyze_pdf_images(
                        image_bytes_list,
                        VISION_ANALYSIS_PROMPT,
                        file_id=pdf_stem
                    )

                    # Save to cache
                    save_description(pdf_stem, description, cache_cfg['descriptions_dir'])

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
