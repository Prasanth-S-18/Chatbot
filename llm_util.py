import os
import logging
from langchain.schema import Document
from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_pinecone import PineconeVectorStore
from langchain.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from langchain.chains import RetrievalQA

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.FileHandler("chatbot.log"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

load_dotenv()

# Prompt template
template = """
You are a helpful assistant. Use the following context to answer the question.
If the answer is not found in the context, say "I don't know."

Context:
{context}

Question:
{question}

Answer:
"""
prompt = PromptTemplate(
    input_variables=["context", "question"],
    template=template
)

def process_file(file_path: str):
    """Load a file, split it into chunks, embed it, and create a retriever."""
    try:
        if file_path.lower().endswith("pdf"):
            loader = PyPDFLoader(file_path)
            documents = loader.load()
        elif file_path.lower().endswith(".txt"):
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
                documents = [Document(page_content=text)]
        else:
            raise ValueError("Unsupported file format")

        text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=20)
        chunks = text_splitter.split_documents(documents)

        texts = [chunk.page_content for chunk in chunks]
        embedding = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
        vector_data = PineconeVectorStore.from_texts(texts=texts, embedding=embedding, index_name="index1")

        retriever = vector_data.as_retriever()
        logger.info(f"Processed file '{file_path}' successfully.")
        return retriever

    except Exception as e:
        logger.error(f"Error processing file '{file_path}': {e}")
        raise

def answer_question(query: str, retriever):
    """Answer a question using the given retriever and LLM."""
    try:
        llm = ChatOpenAI(
            openai_api_key=os.environ["PPLX_API_KEY"],
            openai_api_base="https://api.perplexity.ai",
            model="sonar",
            temperature=0
        )

        logger.info(f"Answering question: {query}")

        qa_chain = RetrievalQA.from_chain_type(
            llm=llm,
            retriever=retriever,
            chain_type="stuff",
            chain_type_kwargs={"prompt": prompt},
        )

        result = qa_chain.invoke({"query": query})
        logger.info(f"QA Result: {result}")
        return result["result"]

    except Exception as e:
        logger.error(f"Error answering question '{query}': {e}")
        return "Failed to get an answer due to an internal error."
