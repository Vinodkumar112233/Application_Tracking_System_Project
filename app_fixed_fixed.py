from flask import Flask, request, jsonify, render_template
from werkzeug.utils import secure_filename
from PyPDF2 import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import os
import re
import base64
import json

app = Flask(__name__)

UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

EMAIL_REGEX = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE_REGEX = re.compile(r'\b(?:\+?91[ -]?)?[6-9]\d{9}\b|\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}\b')
CLEAN_TEXT_REGEX = re.compile(r'[^a-zA-Z0-9+# ]')
RESUME_KEYWORDS = ['education', 'experience', 'skills', 'projects', 'summary', 'objective', 'certifications', 'employment']
RESUME_KEYWORD_REGEXES = [re.compile(r'\b' + kw + r'\b') for kw in RESUME_KEYWORDS]
NAME_SPLIT_REGEX = re.compile(r'[+|]|\s-\s|(?:\b\d{5,}\b)|(?:[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})')
NAME_CLEAN_REGEX = re.compile(r'[^a-zA-Z\s]+$')

def extract_text_from_pdf(pdf_path):
    text_chunks = []
    try:
        reader = PdfReader(pdf_path)
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_chunks.append(page_text)
    except Exception as e:
        print(f"Error reading PDF: {e}")
    return " ".join(text_chunks).strip()

def clean_text(text):
    if not text:
        return ""
    return CLEAN_TEXT_REGEX.sub(' ', text.lower())

def is_resume(text):
    if not text or not isinstance(text, str):
        return False
    has_email = bool(EMAIL_REGEX.search(text))
    has_phone = bool(PHONE_REGEX.search(text))
    text_lower = text.lower()
    count = sum(1 for kw_regex in RESUME_KEYWORD_REGEXES if kw_regex.search(text_lower))
    if (has_email or has_phone) and count >= 3:
        return True
    if count >= 5:
        return True
    return False

def calculate_ats_score(resume_text, jd_text):
    resume_clean = clean_text(resume_text)
    jd_clean = clean_text(jd_text)
    if not resume_clean.strip() or not jd_clean.strip():
        return 0
    vectorizer = TfidfVectorizer(stop_words='english')
    try:
        tfidf_matrix = vectorizer.fit_transform([jd_clean, resume_clean])
        similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
        return int(similarity * 100)
    except ValueError:
        return 0

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/contacts')
def contacts():
    return render_template('contacts.html')

@app.route('/evaluate', methods=['GET', 'POST'])
def evaluate():
    if request.method == 'GET':
        return render_template('evaluate.html', jd="")
    jd = request.form.get('jd', '')
    if 'resume_pdf' not in request.files:
        return render_template('evaluate.html', error="No resume file provided.", jd=jd)
    file = request.files['resume_pdf']
    if file.filename == '' or not file.filename.lower().endswith('.pdf'):
        return render_template('evaluate.html', error="Please upload a valid PDF file.", jd=jd)
    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    try:
        resume_text = extract_text_from_pdf(filepath)
        if not resume_text:
            return render_template('evaluate.html', error="Could not extract text from the PDF.", jd=jd)
        if not is_resume(resume_text):
            return render_template('evaluate.html', error="The uploaded file does not appear to be a valid resume.", jd=jd)
        score = calculate_ats_score(resume_text, jd)
        contact_info = {}
        email_match = EMAIL_REGEX.search(resume_text)
        if email_match:
            contact_info['email'] = email_match.group(0)
        phone_match = PHONE_REGEX.search(resume_text)
        if phone_match:
            contact_info['phone'] = phone_match.group(0)
        lines = resume_text.strip().split('\n')
        if lines:
            first_line = lines[0].strip()
            name_part = NAME_SPLIT_REGEX.split(first_line)[0]
            name_part = NAME_CLEAN_REGEX.sub('', name_part.strip()).strip()
            contact_info['name'] = name_part[:50] if name_part else first_line[:50]
        GENERIC_WORDS = {'professional', 'project', 'projects', 'experience', 'work', 'team', 'skills', 'skill', 'education', 'use', 'develop', 'years', 'strong', 'good', 'excellent'}
        jd_words = set(clean_text(jd).split())
        resume_words = set(clean_text(resume_text).split())
        all_keywords = {w for w in jd_words if len(w) > 3}
        jd_keywords = all_keywords - GENERIC_WORDS
        matched_skills = sorted(list((jd_keywords & resume_words)), key=str.lower)
        missing_skills = sorted(list(jd_keywords - resume_words), key=str.lower)
        tips = []
        api_key = os.environ.get("OPENAI_API_KEY")
        if api_key:
            try:
                import openai
                client = openai.OpenAI(api_key=api_key)
                prompt = f"""You are an ATS resume parser.
Analyze the RESUME for formatting issues that may affect ATS readability.

RESUME:
{resume_text[:4000]}

Tasks:
1. Identify formatting problems
2. Check if sections are clear
3. Suggest improvements

Output:
- Issues Found:
- ATS Compatibility Score (0-100%)
- Suggestions:"""
                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=250,
                    temperature=0.3
                )
                ai_output = response.choices[0].message.content.strip()
                tips = [line for line in ai_output.split('\n') if line.strip()]
            except Exception as e:
                tips = [f"Error contacting OpenAI: {str(e)}"]
        else:
            if score < 50:
                tips.append("Your resume needs significant improvement to match the JD.")
            elif score < 75:
                tips.append("Your resume is okay, but adding missing keywords will help.")
            else:
                tips.append("Great match! Your resume is highly relevant to this job.")
            if missing_skills:
                tips.append(f"Consider adding these keywords: {', '.join(missing_skills[:5])}")
        svg = f'''<svg viewBox="0 0 32 32" xmlns="http://www.w3.org/2000/svg">
  <circle r="16" cx="16" cy="16" fill="#e0e0e0"></circle>
  <circle r="15.91549431" cx="16" cy="16" fill="transparent"
          stroke="#4CAF50"
          stroke-width="32"
          stroke-dasharray="{score} {100-score}"
          transform="rotate(-90 16 16)"></circle>
</svg>'''
        graph_uri = f"data:image/svg+xml;base64,{base64.b64encode(svg.encode('utf-8')).decode('utf-8')}"
        return render_template('evaluate.html', 
                               jd=jd, 
                               score=score, 
                               matched=matched_skills, 
                               missing=missing_skills,
                               resume_text=resume_text[:4000],
                               tips=tips, 
                               contact_info=contact_info, 
                               graph=graph_uri)
    except Exception as e:
        return render_template('evaluate.html', error=f"An error occurred: {str(e)}", jd=jd)
    finally:
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
            except OSError:
                pass

@app.route('/regenerate_ai', methods=['POST'])
def regenerate_ai():
    """Bulletproof AI tips endpoint - always returns valid JSON"""
    print("DEBUG: /regenerate_ai called")
    
    try:
        data = request.get_json(force=True) or {}
        print(f"DEBUG: Received data keys: {list(data.keys())}")
        
        resume_text = (data.get('resume_text', '') or '')[:4000]
        jd = data.get('jd', '') or ''
        score = int(data.get('score', 0) or 0)
        missing_skills_raw = data.get('missing_skills', [])
        missing_skills = list(missing_skills_raw) if isinstance(missing_skills_raw, list) else []
        
        print(f"DEBUG: score={score}, missing_skills len={len(missing_skills)}")
        
        tips = [
            f"🎯 Target Score 80%+ (Current: {score}%)",
            "✅ Use standard fonts (Arial/Calibri 10-12pt)",
            "📄 Save as PDF for ATS compatibility",
            "🔤 Match JD keywords exactly (no abbreviations)",
            "📝 Bold section headers: Experience, Skills, Education"
        ]
        
        if missing_skills:
            top_missing = missing_skills[:5]
            tips.insert(1, f"➕ Add Skills: {', '.join(top_missing)}")
        
        api_key = os.environ.get("OPENAI_API_KEY")
        if api_key:
            try:
                import openai
                client = openai.OpenAI(api_key=api_key)
                prompt = f"""You are a professional ATS Resume Coach. Analyze this resume against the JD and provide specific, actionable improvements to increase ATS score and job match.

ATS SCORE: {score}%
JD: {jd[:1000]}
MISSING KEYWORDS: {', '.join(missing_skills[:10])}

RESUME EXCERPT: {resume_text[:3000]}

Provide NEW professional suggestions in this EXACT format (use emojis):

🔧 **QUICK WINS** (3 bullets - add these keywords)
• Bullet 1
• Bullet 2  
• Bullet 3

📝 **SUMMARY REWRITE** (1 optimized version)
Original: [extract 1 sentence]
New: [better version with JD keywords]

💼 **EXPERIENCE UPGRADE** (2 bullets - quantify achievements)
• Original: [example]
• Improved: [ATS-optimized]

🎯 **EXPECTED IMPACT**: +{15+score//10}% score boost

Keep concise, professional, ATS-focused."""
                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=500,
                    temperature=0.2
                )
                ai_tips = [line.strip() for line in response.choices[0].message.content.strip().split('\n') if line.strip()]
                tips = ai_tips + tips[:2]
                print(f"DEBUG: OpenAI success, got {len(ai_tips)} tips")
            except Exception as e:
                print(f"DEBUG: OpenAI failed: {str(e)}")
                tips.append("⚠️ OpenAI unavailable - using expert ATS tips")
        else:
            print("DEBUG: No OPENAI_API_KEY - using fallback tips")
        
        print(f"DEBUG: Returning {len(tips)} tips")
        return jsonify({'tips': tips})
        
    except Exception as e:
        print(f"ERROR in /regenerate_ai: {str(e)}")
        return jsonify({'tips': [f"⚠️ Service temporarily unavailable: {str(e)}", "💡 Try again or contact support"]})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
