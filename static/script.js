(() => {
  const $ = id => document.getElementById(id);
  let mode;
  let quiz;
  let activeDoc = null;
  let useUploaded = true;

  const hideError = () => {
    $('errorCard').hidden = true;
    $('errorText').textContent = '';
  };

  const hideHomeError = () => {
    $('homeUploadError').hidden = true;
    $('homeUploadError').textContent = '';
  };

  const showHomeError = m => {
    $('homeUploadError').textContent = m;
    $('homeUploadError').hidden = false;
  };

  const clearPanels = () => {
    hideError();
    hideHomeError();
    $('resultCard').hidden = true;
    $('quizCard').hidden = true;
    $('ragResultCard').hidden = true;
  };

  const escapeHtml = s => s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');

  const inlineMd = s => escapeHtml(s)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>');

  const formatMarkdown = text => {
    const lines = (text || '').split(/\r?\n/);
    const out = [];
    let inList = false;
    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line) {
        if (inList) { out.push('</ul>'); inList = false; }
        continue;
      }
      if (/^#{2,3}\s+/.test(line)) {
        if (inList) { out.push('</ul>'); inList = false; }
        const level = line.startsWith('###') ? 'h3' : 'h2';
        out.push(`<${level}>${inlineMd(line.replace(/^#{2,3}\s+/, ''))}</${level}>`);
      } else if (/^[-*]\s+/.test(line)) {
        if (!inList) { out.push('<ul>'); inList = true; }
        out.push(`<li>${inlineMd(line.replace(/^[-*]\s+/, ''))}</li>`);
      } else {
        if (inList) { out.push('</ul>'); inList = false; }
        out.push(`<p>${inlineMd(line)}</p>`);
      }
    }
    if (inList) out.push('</ul>');
    return out.join('');
  };

  const error = m => {
    $('errorText').textContent = m;
    $('errorCard').hidden = false;
  };

  const setBusy = (btn, busy, idleText, busyText) => {
    btn.disabled = busy;
    btn.textContent = busy ? busyText : idleText;
  };

  const req = async (u, o) => {
    const r = await fetch(u, o);
    const d = await r.json().catch(() => null);
    if (!r.ok || !d?.success) throw Error(d?.error || 'Something went wrong. Please try again.');
    return d;
  };

  const syncUploadUI = () => {
    const hasDoc = Boolean(activeDoc);
    $('hero').classList.toggle('has-doc', hasDoc);
    $('activeDocBar').hidden = !hasDoc;
    $('homeUploadControls').hidden = hasDoc;
    if (hasDoc) {
      const pageLabel = activeDoc.pages === 1 ? '1 page' : `${activeDoc.pages} pages`;
      const chunkLabel = activeDoc.chunks === 1 ? '1 section' : `${activeDoc.chunks} sections`;
      $('activeDocText').textContent = `${activeDoc.filename} • ${pageLabel} • ${chunkLabel} ready across all tools`;
      $('uploadStatus').textContent = `${activeDoc.filename} is ready (${activeDoc.chunks} sections processed).`;
    } else {
      $('activeDocText').textContent = '';
      $('uploadStatus').textContent = '';
      $('homeFileName').textContent = 'No file chosen';
    }
  };

  const syncWorkspaceSource = () => {
    const showBanner = Boolean(activeDoc) && mode !== 'rag';
    $('docSourceBanner').hidden = !showBanner;

    if (!showBanner) {
      $('standardLabel').textContent = 'Your content';
      $('contentInput').placeholder = 'Paste your notes, concept, or answer here...';
      $('generateBtn').textContent = 'Generate';
      $('quizLabel').textContent = 'Study notes';
      $('quizContent').placeholder = 'Paste your study notes here to generate a quiz...';
      $('quizBtn').textContent = 'Generate Quiz';
      return;
    }

    const usingPdf = useUploaded;
    $('docSourceBanner').classList.toggle('is-manual', !usingPdf);
    $('docSourceTag').textContent = usingPdf ? 'Using Uploaded File' : 'Manual Text Mode';
    $('docSourceName').textContent = usingPdf
      ? `${activeDoc.filename} (${activeDoc.pages} ${activeDoc.pages === 1 ? 'page' : 'pages'})`
      : `Uploaded file paused (${activeDoc.filename})`;
    $('sourceToggleBtn').textContent = usingPdf ? 'Use manual text instead' : 'Use uploaded file';

    if (mode === 'summarize') {
      $('standardLabel').textContent = usingPdf ? 'Optional focus instructions' : 'Your content';
      $('contentInput').placeholder = usingPdf
        ? 'Optional: leave blank to summarize the whole uploaded file, or add specific topics to focus on...'
        : 'Paste your notes here to summarize...';
      $('generateBtn').textContent = usingPdf ? 'Summarize File' : 'Generate';
    } else if (mode === 'explain') {
      $('standardLabel').textContent = usingPdf ? 'Concept from your file (optional)' : 'Your content';
      $('contentInput').placeholder = usingPdf
        ? 'Enter a concept from your uploaded file (or leave blank to explain the main concepts)...'
        : 'Enter a concept or topic you want explained...';
      $('generateBtn').textContent = usingPdf ? 'Explain from File' : 'Generate';
    } else if (mode === 'improve') {
      $('standardLabel').textContent = usingPdf ? 'Your written answer (verified against your uploaded file)' : 'Your content';
      $('contentInput').placeholder = usingPdf
        ? 'Write or paste your answer (at least 10 characters) to improve using your uploaded notes...'
        : 'Paste your written answer here (at least 10 characters)...';
      $('generateBtn').textContent = usingPdf ? 'Improve with File' : 'Generate';
    } else if (mode === 'quiz') {
      $('quizLabel').textContent = usingPdf ? 'Optional topic focus' : 'Study notes';
      $('quizContent').placeholder = usingPdf
        ? 'Optional: leave blank to generate questions from the entire uploaded file, or specify a topic...'
        : 'Paste your study notes here to generate a quiz...';
      $('quizBtn').textContent = usingPdf ? 'Generate Quiz from File' : 'Generate Quiz';
    }
  };

  const uploadFile = async (file, btn, idleText, onError) => {
    if (!file || !/\.(pdf|txt)$/i.test(file.name) || file.size > 10485760) {
      return onError('Please upload a PDF or TXT file smaller than 10 MB.');
    }
    const f = new FormData();
    f.append('file', file);
    setBusy(btn, true, idleText, 'Uploading...');
    try {
      const d = await req('/api/rag/upload', { method: 'POST', body: f });
      activeDoc = {
        filename: d.filename,
        pages: d.pages || 1,
        chunks: d.chunks,
        char_count: d.char_count || 0,
      };
      useUploaded = true;
      syncUploadUI();
      if (!$('workspace').hidden) syncWorkspaceSource();
    } catch (e) {
      onError(e.message);
    } finally {
      setBusy(btn, false, idleText, 'Uploading...');
    }
  };

  const goHome = () => {
    clearPanels();
    $('workspace').hidden = true;
    $('hero').hidden = false;
    $('homeBtn').hidden = true;
    window.scrollTo(0, 0);
  };

  $('homeStudyFile').onchange = () => {
    hideHomeError();
    const f = $('homeStudyFile').files[0];
    $('homeFileName').textContent = f ? f.name : 'No file chosen';
  };

  $('homeUploadBtn').onclick = () => {
    hideHomeError();
    uploadFile($('homeStudyFile').files[0], $('homeUploadBtn'), 'Upload & Unlock', showHomeError);
  };

  $('replaceDocBtn').onclick = () => {
    hideHomeError();
    $('homeUploadControls').hidden = false;
    $('homeStudyFile').click();
  };

  $('clearDocBtn').onclick = async () => {
    hideHomeError();
    await fetch('/api/rag/clear', { method: 'POST' }).catch(() => null);
    activeDoc = null;
    $('homeStudyFile').value = '';
    $('studyFile').value = '';
    syncUploadUI();
  };

  $('sourceToggleBtn').onclick = () => {
    useUploaded = !useUploaded;
    hideError();
    syncWorkspaceSource();
  };

  $('modeGrid').onclick = e => {
    const c = e.target.closest('.mode-card');
    if (!c) return;
    mode = c.dataset.mode;
    useUploaded = Boolean(activeDoc);
    clearPanels();
    $('contentInput').value = '';
    $('charCount').textContent = '0 / 6000';
    $('wsIcon').textContent = c.dataset.icon;
    $('wsTitle').textContent = c.dataset.title;
    $('wsDesc').textContent = c.dataset.desc;
    $('standardPanel').hidden = mode === 'quiz' || mode === 'rag';
    $('quizPanel').hidden = mode !== 'quiz';
    $('ragPanel').hidden = mode !== 'rag';
    syncWorkspaceSource();
    $('hero').hidden = true;
    $('workspace').hidden = false;
    $('homeBtn').hidden = false;
    window.scrollTo(0, 0);
  };

  $('backBtn').onclick = goHome;
  $('homeBtn').onclick = goHome;
  $('brandHome').onclick = goHome;

  $('contentInput').oninput = e => $('charCount').textContent = `${e.target.value.length} / 6000`;

  $('clearBtn').onclick = () => {
    $('contentInput').value = '';
    $('charCount').textContent = '0 / 6000';
    hideError();
    $('resultCard').hidden = true;
  };

  $('generateBtn').onclick = async () => {
    hideError();
    const v = $('contentInput').value.trim();
    const usingPdf = Boolean(activeDoc) && useUploaded;
    if (!usingPdf && v.length < 10) return error('Please provide a little more content.');
    if (usingPdf && mode === 'improve' && v.length < 10) {
      return error('Please enter your written answer (at least 10 characters) to improve.');
    }
    const btn = $('generateBtn');
    const idleText = btn.textContent;
    setBusy(btn, true, idleText, 'Generating...');
    try {
      const d = await req('/api/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode, content: v, use_uploaded: usingPdf }),
      });
      $('resultContent').innerHTML = formatMarkdown(d.response);
      $('resultCard').hidden = false;
    } catch (e) {
      error(e.message);
    } finally {
      setBusy(btn, false, idleText, 'Generating...');
    }
  };

  $('copyBtn').onclick = () => navigator.clipboard.writeText($('resultContent').innerText);

  $('quizBtn').onclick = async () => {
    hideError();
    const v = $('quizContent').value.trim();
    const usingPdf = Boolean(activeDoc) && useUploaded;
    if (!usingPdf && v.length < 10) return error('Please provide a little more study material.');
    const btn = $('quizBtn');
    const idleText = btn.textContent;
    setBusy(btn, true, idleText, 'Generating...');
    try {
      const d = await req('/api/quiz', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          content: v,
          num_questions: +$('quizCount').value,
          difficulty: $('quizDifficulty').value,
          use_uploaded: usingPdf,
        }),
      });
      quiz = d.quiz.questions;
      renderQuiz();
    } catch (e) {
      error(e.message);
    } finally {
      setBusy(btn, false, idleText, 'Generating...');
    }
  };

  $('newQuizBtn').onclick = () => {
    $('quizContent').value = '';
    hideError();
    $('quizCard').hidden = true;
  };

  $('generateNewQuizBtn').onclick = () => $('quizBtn').click();

  function renderQuiz() {
    const f = $('quizForm');
    f.innerHTML = '';
    quiz.forEach((q, i) => {
      const s = document.createElement('fieldset');
      s.className = 'quiz-question';
      const l = document.createElement('legend');
      l.textContent = `${i + 1}. ${q.question}`;
      s.append(l);
      q.options.forEach((o, j) => {
        const x = document.createElement('label');
        x.className = 'quiz-option';
        x.innerHTML = `<input type="radio" name="q${i}" value="${j}"> `;
        x.append(document.createTextNode(o));
        s.append(x);
      });
      const fb = document.createElement('div');
      fb.id = 'feedback' + i;
      fb.className = 'quiz-feedback';
      s.append(fb);
      f.append(s);
    });
    $('quizScore').hidden = true;
    $('submitQuizBtn').hidden = false;
    $('quizCard').hidden = false;
  }

  $('submitQuizBtn').onclick = () => {
    let score = 0;
    quiz.forEach((q, i) => {
      const x = document.querySelector(`input[name=q${i}]:checked`);
      const ok = x && +x.value === q.correct_answer;
      if (ok) score++;
      const fb = $('feedback' + i);
      fb.textContent = `${ok ? 'Correct.' : 'Incorrect.'} Correct answer: ${q.options[q.correct_answer]}. ${q.explanation}`;
      fb.className = 'quiz-feedback ' + (ok ? 'is-correct' : 'is-wrong');
    });
    $('quizScore').textContent = `Your score: ${score} / ${quiz.length}`;
    $('quizScore').hidden = false;
    $('submitQuizBtn').hidden = true;
  };

  $('uploadBtn').onclick = () => {
    hideError();
    uploadFile($('studyFile').files[0], $('uploadBtn'), 'Upload Notes', error);
  };

  $('askBtn').onclick = async () => {
    hideError();
    const q = $('ragQuestion').value.trim();
    if (!q) return error('Please enter a question.');
    const btn = $('askBtn');
    setBusy(btn, true, 'Ask Question', 'Asking...');
    try {
      const d = await req('/api/rag/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q }),
      });
      $('ragAnswer').innerHTML = formatMarkdown(d.answer);
      $('ragSources').textContent = 'Sources: ' + d.sources.map(s => `${s.filename}, page ${s.page}`).join('; ');
      $('ragResultCard').hidden = false;
    } catch (e) {
      error(e.message);
    } finally {
      setBusy(btn, false, 'Ask Question', 'Asking...');
    }
  };

  req('/api/rag/status', { method: 'GET' })
    .then(d => {
      if (d.document) {
        activeDoc = d.document;
        syncUploadUI();
      }
    })
    .catch(() => null);
})();
