from flask import Flask, request, jsonify
import pdfplumber
import spacy
import os
import sqlite3
import json
from datetime import datetime
from docx import Document
import pickle
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score

app = Flask(__name__)

# Predefined skills list
SKILLS = [
    "python", "java", "sql", "html", "css", "javascript", "react",
    "node", "machine learning", "data analysis", "flask", "django",
    "git", "api", "aws", "docker", "c++", "c#", ".net", "azure",
    "kubernetes", "tensorflow", "pytorch", "pandas", "numpy"
]

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    # Download if not available
    import subprocess
    subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"])
    nlp = spacy.load("en_core_web_sm")

# ML Model for resume classification
MODEL_PATH = 'resume_classifier.pkl'
VECTORIZER_PATH = 'tfidf_vectorizer.pkl'

def create_sample_data():
    # Sample resume texts
    resumes = [
        "John Doe\nEducation: Bachelor's in Computer Science\nExperience: Software Engineer at XYZ Corp\nSkills: Python, Java, SQL\nProjects: Built web app using Flask",
        "Jane Smith\nSummary: Experienced data analyst\nEducation: Master's in Statistics\nExperience: Data Analyst 3 years\nSkills: Python, R, Machine Learning\nContact: jane@email.com",
        "Mike Johnson\nObjective: Seeking software development role\nEducation: BS Computer Engineering\nExperience: Intern at Tech Co\nSkills: JavaScript, React, Node.js\nReferences: Available upon request"
    ]
    
    # Sample non-resume texts
    non_resumes = [
        "The weather today is sunny and warm. I went to the store to buy groceries. The market had fresh vegetables and fruits.",
        "Recipe for chocolate cake: Mix flour, sugar, cocoa. Bake at 350 degrees for 30 minutes. Enjoy with ice cream.",
        "News: Stock market is up today. Technology stocks are performing well. Investors are optimistic about future growth.",
        "Shopping list: Milk, bread, eggs, cheese, apples, bananas. Don't forget the detergent and cleaning supplies."
    ]
    
    return resumes, non_resumes

def train_resume_classifier():
    resumes, non_resumes = create_sample_data()
    
    # Labels: 1 for resume, 0 for non-resume
    texts = resumes + non_resumes
    labels = [1] * len(resumes) + [0] * len(non_resumes)
    
    # TF-IDF Vectorization
    vectorizer = TfidfVectorizer(max_features=1000, stop_words='english')
    X = vectorizer.fit_transform(texts)
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(X, labels, test_size=0.2, random_state=42)
    
    # Train Logistic Regression
    model = LogisticRegression(random_state=42)
    model.fit(X_train, y_train)
    
    # Evaluate
    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    print(f"Model Accuracy: {accuracy:.2f}")
    
    # Save model and vectorizer
    with open(MODEL_PATH, 'wb') as f:
        pickle.dump(model, f)
    with open(VECTORIZER_PATH, 'wb') as f:
        pickle.dump(vectorizer, f)
    
    return model, vectorizer

# Load or train model
if os.path.exists(MODEL_PATH) and os.path.exists(VECTORIZER_PATH):
    with open(MODEL_PATH, 'rb') as f:
        resume_model = pickle.load(f)
    with open(VECTORIZER_PATH, 'rb') as f:
        vectorizer = pickle.load(f)
else:
    resume_model, vectorizer = train_resume_classifier()

# Database setup
DB_PATH = 'resumes.db'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS resumes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    skills TEXT NOT NULL,
                    match_score INTEGER NOT NULL,
                    upload_date TEXT NOT NULL
                )''')
    conn.commit()
    conn.close()

init_db()

def extract_text(file_path, file_type):
    text = ""
    try:
        if file_type == 'pdf':
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + " "
        elif file_type == 'docx':
            doc = Document(file_path)
            for para in doc.paragraphs:
                text += para.text + " "
        else:
            raise ValueError("Unsupported file type")
    except Exception as e:
        raise ValueError(f"Error extracting text: {str(e)}")
    return text.strip()

def clean_text(text):
    import re
    return re.sub(r'[^a-zA-Z0-9+# ]', ' ', text.lower())

def calculate_ats(resume_text, jd_text):
    resume = clean_text(resume_text)
    jd = clean_text(jd_text)

    resume_words = set(resume.split())
    jd_words = set(jd.split())

    # Ignore very small words
    jd_keywords = {w for w in jd_words if len(w) > 3}

    if not jd_keywords:
        return 30  # default score if JD is too small

    matched = resume_words & jd_keywords

    # Scoring Logic
    match_ratio = len(matched) / len(jd_keywords)
    base_score = 30
    variable_score = int(match_ratio * 70)
    final_score = base_score + variable_score

    return min(final_score, 100)

def is_resume(text):
    """
    Check if a document is a resume by scoring common resume sections.
    Returns the total score (0-12) indicating resume likelihood.
    Handles empty or invalid text safely.
    """
    if not text or not isinstance(text, str):
        print("DEBUG: Text is empty or not a string")
        return 0
    
    # Resume sections with assigned scores
    section_scores = {
        "education": 2,
        "experience": 2, 
        "skills": 1,
        "projects": 1,
        "summary": 1,
        "objective": 1,
        "contact": 1,
        "references": 1,
        "work": 1,
        "professional": 1
    }
    
    text_lower = text.lower()
    total_score = 0
    found_sections = []
    
    for section, score in section_scores.items():
        if section in text_lower:
            total_score += score
            found_sections.append(f"{section}({score})")
    
    print(f"DEBUG: Resume sections found with scores: {found_sections}")
    print(f"DEBUG: Total score: {total_score}")
    
    return total_score

def extract_skills(text):
    if not text:
        return []
    try:
        doc = nlp(text.lower())
        extracted_skills = []
        for token in doc:
            if token.text in SKILLS and token.text not in extracted_skills:
                extracted_skills.append(token.text)
        return extracted_skills
    except Exception as e:
        raise ValueError(f"Error processing text with spaCy: {str(e)}")

def save_to_db(filename, skills, score):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO resumes (filename, skills, match_score, upload_date) VALUES (?, ?, ?, ?)",
              (filename, json.dumps(skills), score, datetime.now().isoformat()))
    conn.commit()
    conn.close()

@app.route('/extract_skills', methods=['POST'])
def extract_skills_api():
    try:
        if 'resume' not in request.files:
            return jsonify({"error": "No resume file provided"}), 400
        
        jd = request.form.get('jd', '')
        if not jd:
            return jsonify({"error": "Job description is required"}), 400
        
        file = request.files['resume']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        filename = file.filename.lower()
        if not (filename.endswith('.pdf') or filename.endswith('.docx')):
            return jsonify({"error": "Invalid file type. Please upload a PDF or DOCX file."}), 400
        
        file_type = 'pdf' if filename.endswith('.pdf') else 'docx'
        
        # Save temporarily
        temp_path = f"temp_{os.urandom(8).hex()}.{file_type}"
        file.save(temp_path)
        
        try:
            resume_text = extract_text(temp_path, file_type)
            print(f"DEBUG: Extracted text (first 300 chars): {resume_text[:300]}")
            
            # Check if it's a resume
            resume_score = is_resume(resume_text)
            confidence = min(100, (resume_score / 12) * 100)  # Max score is 12
            print(f"DEBUG: Resume confidence: {confidence:.1f}%")
            
            if confidence < 50:
                return jsonify({"error": f"Document does not appear to be a resume (confidence: {confidence:.1f}%)"}), 400
            
            skills = extract_skills(resume_text)
            score = calculate_ats(resume_text, jd)
            
            # Save to database
            save_to_db(file.filename, skills, score)
            
            return jsonify({"skills": skills, "match_score": score, "confidence": confidence})
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"Internal server error: {str(e)}"}), 500

@app.route('/history', methods=['GET'])
def get_history():
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT id, filename, skills, match_score, upload_date FROM resumes ORDER BY upload_date DESC")
        rows = c.fetchall()
        conn.close()
        
        history = []
        for row in rows:
            history.append({
                "id": row[0],
                "filename": row[1],
                "skills": json.loads(row[2]),
                "match_score": row[3],
                "upload_date": row[4]
            })
        
        return jsonify({"history": history})
    except Exception as e:
        return jsonify({"error": f"Error retrieving history: {str(e)}"}), 500

if __name__ == "__main__":
    app.run(debug=True)

if __name__ == "__main__":
    app.run(debug=True)