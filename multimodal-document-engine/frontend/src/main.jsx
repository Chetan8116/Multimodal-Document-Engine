import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import axios from 'axios';
import { Document, Page, pdfjs } from 'react-pdf';
import './style.css';

pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  'pdfjs-dist/build/pdf.worker.min.mjs',
  import.meta.url
).toString();

const base = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const api = axios.create({ baseURL: base });

function App() {
  const [docs, setDocs] = useState([]);
  const [id, setId] = useState('');
  const [page, setPage] = useState(1);
  const [zoom, setZoom] = useState(1);
  const [question, setQuestion] = useState('');
  const [chat, setChat] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [box, setBox] = useState(null);
  const [size, setSize] = useState(null);

  const doc = docs.find((item) => item.id === id);

  const refresh = () =>
    api
      .get('/api/documents')
      .then((response) => setDocs(response.data))
      .catch((e) => setError(e.message));

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 2500);
    return () => clearInterval(timer);
  }, []);

  function select(value) {
    setId(value);
    setPage(1);
    setChat([]);
    setBox(null);
    setError('');
  }

  const fail = (e) =>
    setError(e.response?.data?.detail || e.message);

  async function upload(file) {
    if (!file) return;
    setBusy(true);
    setError('');
    try {
      const form = new FormData();
      form.append('file', file);
      const response = await api.post('/api/documents', form);
      select(response.data.id);
      await refresh();
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  }

  async function ask(e) {
    e.preventDefault();
    if (!question.trim()) return;
    setBusy(true);
    setError('');
    try {
      const response = await api.post(
        `/api/documents/${id}/ask`,
        { question }
      );
      setChat((current) => [...current, response.data]);
      setQuestion('');
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  }

  function go(nextPage, nextBox = null) {
    setPage(nextPage);
    setBox(nextBox);
  }

  async function removeDocument() {
    if (!doc) return;
    try {
      await api.delete(`/api/documents/${id}`);
      select('');
      await refresh();
    } catch (e) {
      fail(e);
    }
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">DI</div>
          <div>
            <h1>Document Intelligence</h1>
            <p>Evidence-grounded workspace</p>
          </div>
        </div>
        {doc && (
          <div className="header-status">
            <span className={`status-dot ${doc.status}`} />
            <span>{doc.status}</span>
          </div>
        )}
      </header>

      {error && (
        <div className="error-banner" role="alert">
          <span>{String(error)}</span>
          <button aria-label="Dismiss error" onClick={() => setError('')}>Close</button>
        </div>
      )}

      <div className="workspace">
        <aside className="document-panel">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">Workspace</span>
              <h2>Documents</h2>
            </div>
            <label className="icon-button" title="Upload PDF">
              +
              <input
                type="file"
                accept="application/pdf"
                disabled={busy}
                onChange={(e) => upload(e.target.files[0])}
              />
            </label>
          </div>

          <label className={`upload-zone ${busy ? 'disabled' : ''}`}>
            <input
              type="file"
              accept="application/pdf"
              disabled={busy}
              onChange={(e) => upload(e.target.files[0])}
            />
            <div className="upload-icon">PDF</div>
            <div>
              <strong>{busy ? 'Processing upload...' : 'Upload a PDF'}</strong>
              <span>Maximum 30 MB</span>
            </div>
          </label>

          <div className="document-list">
            {docs.map((item) => (
              <button
                key={item.id}
                className={`document-row ${item.id === id ? 'active' : ''}`}
                onClick={() => select(item.id)}
              >
                <div className="document-icon">PDF</div>
                <div className="document-meta">
                  <strong>{item.name}</strong>
                  <span>{item.pages} pages · {item.status}</span>
                </div>
                <span className={`status-dot ${item.status}`} />
              </button>
            ))}
            {!docs.length && (
              <div className="empty-documents">
                <p>No documents yet</p>
                <span>Upload a PDF to begin.</span>
              </div>
            )}
          </div>
        </aside>

        <section className="viewer-panel">
          {doc ? (
            <>
              <div className="viewer-toolbar">
                <div className="document-title">
                  <strong>{doc.name}</strong>
                  <span>
                    {doc.status === 'completed'
                      ? 'Ready to ask'
                      : doc.status === 'processing'
                        ? 'Processing document'
                        : doc.status}
                  </span>
                </div>
                <div className="viewer-actions">
                  <button
                    disabled={page <= 1}
                    onClick={() => go(Math.max(1, page - 1))}
                    aria-label="Previous page"
                  >
                    ‹
                  </button>
                  <span>{page} / {doc.pages}</span>
                  <button
                    disabled={page >= doc.pages}
                    onClick={() => go(Math.min(doc.pages, page + 1))}
                    aria-label="Next page"
                  >
                    ›
                  </button>
                  <div className="zoom-actions">
                    <button
                      onClick={() => setZoom((value) => Math.max(0.5, value - 0.2))}
                      aria-label="Zoom out"
                    >
                      −
                    </button>
                    <button
                      onClick={() => setZoom((value) => Math.min(2, value + 0.2))}
                      aria-label="Zoom in"
                    >
                      +
                    </button>
                  </div>
                  <button
                    className="delete-button"
                    disabled={busy || ['pending', 'processing'].includes(doc.status)}
                    onClick={removeDocument}
                  >
                    Delete
                  </button>
                </div>
              </div>

              <div className="viewer">
                <Document
                  file={`${base}/api/documents/${id}/file`}
                  onLoadError={fail}
                  loading={<div className="viewer-loading">Loading PDF...</div>}
                >
                  <div className="pdf-page">
                    <Page
                      pageNumber={page}
                      width={500 * zoom}
                      renderTextLayer={false}
                      renderAnnotationLayer={false}
                      onLoadSuccess={(pdfPage) =>
                        setSize([pdfPage.originalWidth, pdfPage.originalHeight])
                      }
                    />
                    {box && size && (
                      <div
                        className="evidence-highlight"
                        style={{
                          left: `${box[0] / size[0] * 100}%`,
                          top: `${box[1] / size[1] * 100}%`,
                          width: `${(box[2] - box[0]) / size[0] * 100}%`,
                          height: `${(box[3] - box[1]) / size[1] * 100}%`
                        }}
                      />
                    )}
                  </div>
                </Document>
              </div>
            </>
          ) : (
            <div className="viewer-empty">
              <div className="empty-icon">PDF</div>
              <h2>Open a document</h2>
              <p>Upload a PDF or select one from your workspace.</p>
            </div>
          )}
        </section>

        <section className="chat-panel">
          <div className="chat-heading">
            <div>
              <span className="eyebrow">Ask</span>
              <h2>Document chat</h2>
            </div>
            {doc && <span className="chat-status">{doc.status}</span>}
          </div>

          <div className="messages">
            {!chat.length && (
              <div className="chat-empty">
                <div className="chat-empty-icon">AI</div>
                <h3>{doc ? 'What would you like to know?' : 'Select a document first'}</h3>
                <p>
                  {doc
                    ? 'Ask about text, tables, charts, figures, or calculations.'
                    : 'Upload or choose a PDF to start an evidence-grounded conversation.'}
                </p>
              </div>
            )}

            {chat.map((result, index) => (
              <article className="chat-turn" key={index}>
                <div className="user-message">{result.question}</div>
                <div className="assistant-message">
                  <div className="answer-label">
                    <span>Answer</span>
                    <span className={`answer-status ${result.evidence_status}`}>
                      {result.evidence_status}
                    </span>
                  </div>
                  <p>{result.answer}</p>

                  <div className="source-pages">
                    {result.source_pages.map((sourcePage) => (
                      <button key={sourcePage} onClick={() => go(sourcePage)}>
                        Page {sourcePage}
                      </button>
                    ))}
                  </div>

                  {result.evidence.length > 0 && (
                    <div className="evidence-list">
                      {result.evidence.map((evidence, evidenceIndex) => (
                        <button
                          className="evidence-card"
                          key={evidenceIndex}
                          onClick={() => go(evidence.page_number, evidence.bounding_box)}
                        >
                          <div className="evidence-meta">
                            <strong>Page {evidence.page_number}</strong>
                            <span>{evidence.content_type}</span>
                          </div>
                          <p>{evidence.content}</p>
                        </button>
                      ))}
                    </div>
                  )}

                  {result.calculation && (
                    <pre className="calculation">
                      {JSON.stringify(result.calculation, null, 2)}
                    </pre>
                  )}

                  {result.latency_ms && (
                    <span className="latency">{Math.round(result.latency_ms)} ms</span>
                  )}
                </div>
              </article>
            ))}

            {busy && (
              <div className="thinking">
                <span />
                <span />
                <span />
                <p>Analyzing evidence</p>
              </div>
            )}
          </div>

          <form className="question-form" onSubmit={ask}>
            <textarea
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about text, tables or charts..."
              required
              maxLength={2000}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  e.currentTarget.form?.requestSubmit();
                }
              }}
            />
            <button
              className="send-button"
              disabled={busy || doc?.status !== 'completed' || !question.trim()}
            >
              Send
            </button>
          </form>
        </section>
      </div>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<App />);
