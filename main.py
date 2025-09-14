from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi import FastAPI, UploadFile, File
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from llm_util import process_file, answer_question
import os
from init_db import init_db, document_table, chat_table
import sqlite3, uuid
import logging

logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("chatbot.log"),  
        logging.StreamHandler()              
    ]
)
logger = logging.getLogger(__name__)

init_db()
document_table()
chat_table()

DB_PATH = "chatbot.db"


class Question(BaseModel):
    question : str


app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
retriever = None
current_session_id = None 


class Question(BaseModel):
    question: str


@app.get("/")
def home():
    global current_session_id
    try:
        session_id, session_name = create_session()
        current_session_id = session_id

        with open("index.html", "r", encoding="UTF-8") as file:
            html_content = file.read()
        logger.info(f"Session created: {session_name} (ID: {session_id})")
        return HTMLResponse(content=html_content)

    except Exception as e:
        logger.error(f"Error in home endpoint: {e}")
        return HTMLResponse(content="Error loading home page.", status_code=500)


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    global retriever
    try:
        os.makedirs("uploaded_file", exist_ok=True)

        content = await file.read()
        file_name = file.filename
        file_path = f"uploaded_file/{file_name}"
        with open(file_path, "wb") as f:
            f.write(content)

        insert_document(current_session_id, file_name, file_path)
        retriever = process_file(file_path)

        logger.info(f"File uploaded and processed successfully: {file_name}")
        return {"message": f"{file_name} uploaded and processed successfully"}

    except Exception as e:
        logger.error(f"Error uploading file {file.filename}: {e}")
        return {"message": f"{file.filename} uploaded, but processing failed", "error": str(e)}


@app.post("/ask")
def ask(q: Question):
    global retriever
    try:
        if retriever is None:
            logger.warning("Ask endpoint called before uploading a document.")
            return {"error": "No document uploaded. Please upload a file first."}

        question = q.question
        answer = answer_question(question, retriever)
        insert_chat(current_session_id, question, answer)

        logger.info(f"Question answered: {question}")
        return {"question": question, "answer": answer}

    except Exception as e:
        logger.error(f"Error in ask endpoint for question '{q.question}': {e}")
        return {"error": f"Failed to process the question: {str(e)}"}




def create_session():
    session_id = None
    session_name = str(uuid.uuid4())
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO sessions (session_name) VALUES (?)", (session_name,))
        conn.commit()
        session_id = cursor.lastrowid
        logger.info(f"Created new session: {session_name} (ID: {session_id})")
    except sqlite3.Error as e:
        logger.error(f"Error creating session: {e}")
    finally:
        conn.close()
    return session_id, session_name


def insert_document(session_id, file_name, file_path):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO documents(session_id, file_name, file_path) VALUES (?, ?, ?)",
            (session_id, file_name, file_path)
        )
        conn.commit()
        logger.info(f"Inserted {file_name} into documents table for session ID {session_id}.")
    except sqlite3.Error as e:
        logger.error(f"Error inserting document {file_name}: {e}")
    finally:
        conn.close()


def insert_chat(session_id, question, answer):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO chats(session_id, question, answer) VALUES (?, ?, ?)",
            (session_id, question, answer)
        )
        conn.commit()
        logger.info(f"Inserted Q: {question} | A: {answer} into chat table for session ID {session_id}.")
    except sqlite3.Error as e:
        logger.error(f"Error inserting chat Q:{question} A:{answer}: {e}")
    finally:
        conn.close()



          

