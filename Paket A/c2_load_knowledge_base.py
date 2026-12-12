# C2 - PEMBACA DOKUMEN KNOWLEDGE BASE 

# Konsepnya: 
# Setiap dokumen KB berupa file .txt dibaca dengan dua bagian:
# 1. blok metadata di atas, dibatasi baris "---"  -> info sumber
# 2. isi dokumen, dibagi menjadi bagian-bagian berjudul "## ..."
# - Untuk RAG, tiap bagian ("section") bisa menjadi satu chunk sedangkan 
#   metadata ikut disimpan agar jawaban chatbot bisa menyebut sumbernya

# Cara menjalankan pada tahap RAG: from c2_load_knowledge_base import load_all_sections

import os
KB_FOLDER = os.path.join(".", "knowledge_base")

def read_one_document(file_path):
    """Membaca satu file KB. Mengembalikan (metadata dict, daftar section)"""
    with open(file_path, encoding="utf-8") as f:
        text = f.read()

    parts = text.split("---")                
    metadata_text = parts[1]
    body_text = "---".join(parts[2:])        

    metadata = {}
    for line in metadata_text.strip().split("\n"):
        key, value = line.split(":", 1)       
        metadata[key.strip()] = value.strip()

    sections = []
    current_title = None
    current_lines = []
    for line in body_text.split("\n"):
        if line.startswith("## "):
            if current_title is not None:
                sections.append({"section_title": current_title, "text": "\n".join(current_lines).strip()})
            current_title = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)
    if current_title is not None:                 
        sections.append({"section_title": current_title, "text": "\n".join(current_lines).strip()})
    return metadata, sections

def load_all_sections():
    """Mengembalikan list dictionary: satu per section, lengkap dengan metadata sumber"""
    all_sections = []
    for file_name in sorted(os.listdir(KB_FOLDER)):
        if not file_name.endswith(".txt"):
            continue
        metadata, sections = read_one_document(os.path.join(KB_FOLDER, file_name))
        for section in sections:
            all_sections.append({
                "doc_id": metadata["doc_id"],
                "title": metadata["title"],
                "source_name": metadata["source_name"],
                "source_url": metadata["source_url"],
                "section_title": section["section_title"],
                "text": section["text"],
            })
    return all_sections

if __name__ == "__main__":
    sections = load_all_sections()
    print("Jumlah section:", len(sections))
    for item in sections:
        print(item["doc_id"], "|", item["section_title"], "|", len(item["text"].split()), "kata")