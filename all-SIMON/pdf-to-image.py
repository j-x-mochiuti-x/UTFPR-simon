from pathlib import Path
from utils import load_config, create_directories, get_full_path, get_pdf_files
from pdf_processor import PDFProcessor

def convert_pdfs_only(config_path="config.yaml"):
    config = load_config(config_path)
    create_directories(config)

    pdf_cfg = config['pdf_processing']
    base_dir = config['base_dir']
    folders_cfg = config['folders']

    pdf_processor = PDFProcessor(
        dpi=pdf_cfg['dpi'],
        max_pages=pdf_cfg.get('max_pages', 10)
    )

    folders_to_convert = [
        (folders_cfg['good'], "KEEP"),
        (folders_cfg['bad'], "REMOVE"),
        (folders_cfg['trim'], "TRIM"),
        (folders_cfg['unknown'], "unknown"),
    ]

    for folder_name, class_label in folders_to_convert:
        folder_path = get_full_path(base_dir, folder_name)
        pdf_files = get_pdf_files(folder_path)

        print(f"Convertendo {len(pdf_files)} PDFs da classe {class_label}...")
        for pdf_path in pdf_files:
            images = pdf_processor.pdf_to_images(pdf_path)
            out_dir = Path(config['output']['images_dir']) / class_label
            out_dir.mkdir(parents=True, exist_ok=True)
            for img in images:
                out_path = out_dir / img.name
                out_path.write_bytes(img.read_bytes())
            pdf_processor.cleanup_temp_images(images)

if __name__ == "__main__":
    convert_pdfs_only()

