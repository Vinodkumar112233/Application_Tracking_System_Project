// Professional ATS Script - Enhanced AI Coach
document.addEventListener('DOMContentLoaded', function() {
    // Accordion toggle
    document.querySelectorAll('.accordion').forEach(acc => {
        acc.addEventListener('click', () => acc.classList.toggle('active'));
    });

    // Form loading state
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        form.addEventListener('submit', function() {
            const btn = this.querySelector('button[type="submit"]');
            const original = btn.innerHTML;
            btn.innerHTML = '<span class="loading"></span> AI Scan...';
            btn.disabled = true;
        });
    });

    // Functional AI Regenerate
    document.querySelectorAll('.regenerate-btn').forEach(btn => {
        btn.addEventListener('click', async function() {
            console.log('New Analysis clicked');
            const aiSection = this.closest('.ai-section');
            const dataAttr = aiSection.dataset;
            console.log('Data attrs:', Object.fromEntries(Object.entries(dataAttr).map(([k,v]) => [k, v?.substring(0,50)+'...'])));
            
            console.log('Data available:', {hasResume: !!dataAttr.resumeText, hasJd: !!dataAttr.jd});
            if (!dataAttr.resumeText || !dataAttr.jd) {
                contentDiv.innerHTML = '<div class="error" style="padding:1rem;background:#fee;color:#dc2626;border-left:4px solid #dc2626;border-radius:0 8px 8px 0;">First complete analysis. No data available.</div>';
                return;
            }

            const original = this.innerHTML;
            this.innerHTML = '<span class="loading"></span> Regenerating...';
            this.disabled = true;

            try {
                console.log('Calling /regenerate_ai...');
                const response = await fetch('/regenerate_ai', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        resume_text: dataAttr.resumeText,
                        jd: dataAttr.jd,
                        score: parseInt(dataAttr.score || 0),
                        missing_skills: JSON.parse(dataAttr.missingSkills || '[]')
                    })
                });
                if (!response.ok) {
                    throw new Error(`Server error: ${response.status}`);
                }
                const result = await response.json();
                console.log('Regenerate response:', result);
                if (!result.tips || !Array.isArray(result.tips)) {
                    throw new Error('Invalid tips format');
                }
                
                const contentDiv = aiSection.querySelector('#ai-tips');
                // Pro structured display with icons
                contentDiv.innerHTML = result.tips.map(tip => {
                    let icon = '💡';
                    if (tip.includes('QUICK WINS') || tip.includes('🔧')) icon = '🔧';
                    else if (tip.includes('SUMMARY') || tip.includes('📝')) icon = '📝';
                    else if (tip.includes('EXPERIENCE') || tip.includes('💼')) icon = '💼';
                    else if (tip.includes('IMPACT') || tip.includes('🎯')) icon = '🎯';
                    return `<div style="padding:1.5rem 1rem;border-left:6px solid #3b82f6;background:linear-gradient(135deg,#eff6ff,#dbeafe);margin:1rem 0;border-radius:0 12px 12px 0;box-shadow:0 4px 12px rgba(59,130,246,0.15);">
                        <strong>${icon} ${tip}</strong>
                    </div>`;
                }).join('');
            } catch (e) {
                console.group('Regenerate Error Details:');
                console.error('Error:', e);
                
                // Enhanced error diagnostics
                if ('response' in e) {
                    console.log('Status:', e.response.status);
                    console.log('Status Text:', e.response.statusText);
                    console.log('Content-Type:', e.response.headers.get('content-type'));
                }
                
                let errorMsg = `Error: ${e.message}`;
                if (e.name === 'SyntaxError') {
                    errorMsg += ' (JSON parse failed - server sent invalid JSON)';
                } else if (e.message.includes('Server error: 5')) {
                    errorMsg += ' (Server issue - check Flask console)';
                } else if (e.message.includes('Server error: 4')) {
errorMsg += ` (HTTP ${e.message.match(/\\d+/)?.[0] || '4xx'} - route missing? Restart server with app_fixed.py`);
                }
                errorMsg += '. Open browser DevTools → Network tab.';
                
                const contentDiv = aiSection.querySelector('#ai-tips');
                contentDiv.innerHTML = 
                    `<div class="error" style="padding:1.5rem;background:#fee2e2;color:#dc2626;border-left:6px solid #dc2626;border-radius:0 12px 12px 0;box-shadow:0 4px 12px rgba(220,38,38,0.15);">
                        <strong>⚠️ ${errorMsg}</strong><br>
                        <small>Flask logs: Terminal • Network: F12 → Network → regenerate_ai</small>
                    </div>`;
                console.groupEnd();
            }

            this.innerHTML = original;
            this.disabled = false;
        });
    });
});
