import os
import numpy as np 
from sentence_transformers import SentenceTransformer
import chromadb
from chromadb.config import Settings
import uuid #any thing added to vectorDB will have some ID 
from typing import List, Dict, Any, Tuple
from sklearn.metrics.pairwise import cosine_similarity
from langchain_core.documents import Document
class EmbeddingManager:
    def __init__(self,model_name: str = "all-MiniLM-L6-v2"):
        """Initialise the embedding manager 
        Args:
            model name : HuggingFace Model name for sentence embeddings 
        """
        self.model_name = model_name
        self.model = None
        self._load_model()
    def _load_model(self):
        """Load the SentenceTransformer model"""
        try:
            print(f"Loading embedding model:{self.model_name}")
            self.model = SentenceTransformer(self.model_name)
            print(f"Model loaded succesfully. Embedding dimension: {self.model.get_sentence_embedding_dimension()}")
        except Exception as e:
            print(f"Error loading model {self.model_name}:{e}")
            raise
    def generate_embeddings(self,texts: List[str]) -> np.ndarray:
        """Generate embeddings for a list of texts
        Args:
        texts: list of tet strings to embed
        Returns:
        numpy arrays of embeddings with shape(len(texts), embedding_dim)
        """
        if not self.model:
            raise ValueError("Model not loaded")
        print(f"Generating embeddings for {len(texts)} texts..")
        embeddings = self.model.encode(texts, show_progress_bar=True)
        print(f"Generated embeddings with shape: {embeddings.shape}")
        return embeddings 

#initilaize the embedding manager 
embedding_manager = EmbeddingManager() 
print(embedding_manager)
                         
#vectorstoreDB
class VectorStore:
    """Manages Document embeddings in a chromaDb vector store"""
    def __init__(self, collection_name: str = "pdf_document", persist_directory: str = r"C:\Users\Himanshi\OneDrive\Desktop\rtl_chatbot\vector_store"):
         """Initialize the vector store 
        Args:
        collection_name: Name of the chromadb collection 
        persist_directory: directory to persist the vector store
        """
         self.collection_name = collection_name
         self.persist_directory = persist_directory
         self.client = None
         self.collection = None
         self._initialize_store()
    def _initialize_store(self):
        """Initialize ChromaDB client and collection"""
        try:
            # Create persistent ChromaDB client
            os.makedirs(self.persist_directory, exist_ok=True)
            self.client = chromadb.PersistentClient(path=self.persist_directory)

            # Get or create collection
            self.collection = self.client.get_or_create_collection(
                name=self.collection_name,
                metadata={"description": "PDF document embeddings for RAG"}
            )
            print(f"Vector store initialized. Collection: {self.collection_name}")
            print(f"Existing documents in collection: {self.collection.count()}")

        except Exception as e:
            print(f"Error initializing vector store: {e}")
            raise
    def add_documents(self, documents: List[Any], embeddings: np.ndarray):
        """
        Add documents and their embeddings to the vector store
        
        Args:
            documents: List of LangChain documents
            embeddings: Corresponding embeddings for the documents
        """
        if len(documents) != len(embeddings):
            raise ValueError("Number of documents must match number of embeddings")
            
        print(f"Adding {len(documents)} documents to vector store...")
        
        # Prepare data for ChromaDB
        ids = []
        metadatas = []
        documents_text = []
        embeddings_list = []
        
        for i, (doc, embedding) in enumerate(zip(documents, embeddings)):
            # Generate unique ID
            doc_id = f"doc_{uuid.uuid4().hex[:8]}_{i}"
            ids.append(doc_id)
            
            # Prepare metadata
            metadata = dict(doc.metadata)
            metadata['doc_index'] = i
            metadata['content_length'] = len(doc.page_content)
            metadatas.append(metadata)
            
            # Document content
            documents_text.append(doc.page_content)
            
            # Embedding
            embeddings_list.append(embedding.tolist())
            
        # Add to collection
        try:
            self.collection.add(
                ids=ids,
                embeddings=embeddings_list,
                metadatas=metadatas,
                documents=documents_text
            )
            print(f"Successfully added {len(documents)} documents to vector store")
            print(f"Total documents in collection: {self.collection.count()}")
            
        except Exception as e:
            print(f"Error adding documents to vector store: {e}")
            raise  

if __name__ == "__main__":
    embedding_manager = EmbeddingManager()
    vectorstore = VectorStore()
    sentences = ["The full of VLSI - Very Large Scale Integration",
                "In this there is interigation of billions of transistors onto a single semiconductor chip.",
                "It uses CMOS logic which is known for its high speed, noise immunity and power consumption",
                "It has succeeded SSI and LSI capabilities.",
                "It is foundation for every electrical appliance like smartphones, laptops and many more."]
    chunks = [Document(page_content=text, metadata={"source": "vlsi_test"}) for text in sentences]
    print("VLSI :")
    texts = [doc.page_content for doc in chunks]
    embeddings = embedding_manager.generate_embeddings(sentences)
    print(f"Final Embeddings Shape: {embeddings.shape}")
    print("Run similarity test:")
    vec_a = embeddings[0]
    vec_b = embeddings[1]
    dot_product = np.dot(vec_a,vec_b)
    print("Result of dot product is: ",dot_product)
    vectorstore.add_documents(chunks, embeddings)