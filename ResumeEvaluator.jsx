import React, { useState } from 'react';

function ResumeEvaluator() {
  const [jd, setJd] = useState('');
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file || !jd) {
      setError('Please provide both job description and resume file.');
      return;
    }

    setLoading(true);
    setError('');
    setResult(null);

    const formData = new FormData();
    formData.append('resume', file);
    formData.append('jd', jd);

    try {
      const response = await fetch('http://localhost:5000/extract_skills', {
        method: 'POST',
        body: formData,
      });

      const data = await response.json();

      if (!response.ok || data.error) {
        // Handle API error responses
        setError(data.error || 'An error occurred while processing the resume.');
        setResult(null);
      } else {
        // Success - display results
        setResult(data);
        setError('');
      }
    } catch (err) {
      setError('Network error. Please check your connection and try again.');
    } finally {
      setLoading(false);
    }
  };

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile && !['application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'].includes(selectedFile.type)) {
      setError('Please select a PDF or DOCX file.');
      setFile(null);
    } else {
      setFile(selectedFile);
      setError('');
    }
  };

  return (
    <div style={{ maxWidth: '800px', margin: '0 auto', padding: '20px', fontFamily: 'Arial, sans-serif' }}>
      <h1>Resume ATS Evaluator</h1>

      <form onSubmit={handleSubmit} style={{ marginBottom: '20px' }}>
        <div style={{ marginBottom: '15px' }}>
          <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
            Job Description:
          </label>
          <textarea
            value={jd}
            onChange={(e) => setJd(e.target.value)}
            placeholder="Paste the job description here..."
            required
            style={{
              width: '100%',
              height: '150px',
              padding: '10px',
              border: '1px solid #ccc',
              borderRadius: '4px',
              fontSize: '14px'
            }}
          />
        </div>

        <div style={{ marginBottom: '15px' }}>
          <label style={{ display: 'block', marginBottom: '5px', fontWeight: 'bold' }}>
            Resume File (PDF or DOCX):
          </label>
          <input
            type="file"
            accept=".pdf,.docx"
            onChange={handleFileChange}
            required
            style={{
              width: '100%',
              padding: '10px',
              border: '1px solid #ccc',
              borderRadius: '4px'
            }}
          />
        </div>

        <button
          type="submit"
          disabled={loading}
          style={{
            backgroundColor: loading ? '#ccc' : '#4CAF50',
            color: 'white',
            padding: '12px 20px',
            border: 'none',
            borderRadius: '4px',
            cursor: loading ? 'not-allowed' : 'pointer',
            fontSize: '16px',
            width: '100%'
          }}
        >
          {loading ? 'Evaluating...' : 'Evaluate Resume'}
        </button>
      </form>

      {error && (
        <div style={{
          backgroundColor: '#ffebee',
          color: '#c62828',
          padding: '15px',
          borderRadius: '4px',
          border: '1px solid #ffcdd2',
          marginBottom: '20px'
        }}>
          <strong>Error:</strong> {error}
        </div>
      )}

      {result && (
        <div style={{
          backgroundColor: '#e8f5e8',
          padding: '20px',
          borderRadius: '4px',
          border: '1px solid #c8e6c9'
        }}>
          <h2>Evaluation Results</h2>

          <div style={{ marginBottom: '15px' }}>
            <h3>Resume Confidence Score: {result.confidence.toFixed(1)}%</h3>
            <div style={{
              width: '100%',
              height: '20px',
              backgroundColor: '#e0e0e0',
              borderRadius: '10px',
              overflow: 'hidden'
            }}>
              <div style={{
                width: `${result.confidence}%`,
                height: '100%',
                backgroundColor: result.confidence >= 70 ? '#4CAF50' : result.confidence >= 50 ? '#FF9800' : '#f44336',
                transition: 'width 0.3s ease'
              }} />
            </div>
          </div>

          <div style={{ marginBottom: '15px' }}>
            <h3>Skills Found:</h3>
            <ul>
              {result.skills.map((skill, index) => (
                <li key={index}>{skill}</li>
              ))}
            </ul>
          </div>

          <div style={{ marginBottom: '15px' }}>
            <h3>ATS Match Score: {result.match_score}/100</h3>
            <div style={{
              width: '100%',
              height: '20px',
              backgroundColor: '#e0e0e0',
              borderRadius: '10px',
              overflow: 'hidden'
            }}>
              <div style={{
                width: `${result.match_score}%`,
                height: '100%',
                backgroundColor: result.match_score >= 70 ? '#4CAF50' : result.match_score >= 50 ? '#FF9800' : '#f44336',
                transition: 'width 0.3s ease'
              }} />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default ResumeEvaluator;