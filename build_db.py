# build_db.py: reads the knowledge files, chunks them, stores them in chroma_db
import os
import shutil

from langchain_community.vectorstores import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

KNOWLEDGE_DIR = "vlsi"
DB_DIR = "chroma_db_dft"        # must match app.py and eval_runner.py

# 1. read every .txt file, and remember which file each text came from
texts = []
sources = []
for name in os.listdir(KNOWLEDGE_DIR):
    if name.endswith(".txt"):
        path = os.path.join(KNOWLEDGE_DIR, name)
        with open(path, encoding="utf-8") as f:
            texts.append(f.read())
        sources.append(name)
print(len(texts), "files read")

# 2. split into chunks of about 800 characters with 100 overlap
splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
chunks = splitter.create_documents(
    texts, metadatas=[{"source": s} for s in sources]
)
print(len(chunks), "chunks created")

# 3. same embedding model that app.py uses
embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

# 4. remove the old database so chunks are not stored twice
if os.path.exists(DB_DIR):
    shutil.rmtree(DB_DIR)

# 5. embed the chunks and save them to disk
Chroma.from_documents(chunks, embeddings, persist_directory=DB_DIR)
print("Database built in", DB_DIR)