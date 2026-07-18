document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('research-form');
    const queryInput = document.getElementById('query');
    const sendBtn = document.getElementById('send-btn');
    const stopBtn = document.getElementById('stop-btn');
    const landingView = document.getElementById('landing-view');
    const responseView = document.getElementById('response-view');
    const userQueryDisplay = document.getElementById('user-query-display');
    const geminiLoading = document.getElementById('gemini-loading');
    const liveReportContainer = document.getElementById('live-report-container');
    const pipelineStatus = document.getElementById('pipeline-status');
    const downloadCard = document.getElementById('download-card');
    const suggestionCards = document.querySelectorAll('.suggestion-card');
    const newChatBtn = document.getElementById('new-chat-btn');
    const historyList = document.getElementById('history-list');
    
    // Interactive Log Expander elements
    const logsExpanderDetails = document.getElementById('logs-expander-details');
    const logsCountBadge = document.getElementById('logs-count');
    const reportPreviewBox = document.getElementById('report-preview-box');
    const reportPreviewText = document.getElementById('report-preview-text');
    const chatScrollWrapper = document.getElementById('chat-scroll-wrapper');

    // Custom Popover Selector elements
    const depthPillBtn = document.getElementById('depth-pill-btn');
    const depthPopoverMenu = document.getElementById('depth-popover-menu');
    const activeDepthLabel = document.getElementById('active-depth-label');
    const maxIterationsInput = document.getElementById('max_iterations');
    const depthSelectorContainer = document.querySelector('.depth-selector-container');
    const popoverItems = document.querySelectorAll('.popover-item');

    let eventSource = null;
    let logLineCount = 0;

    // Toggle popover visibility
    depthPillBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        depthSelectorContainer.classList.toggle('open');
        depthPopoverMenu.classList.toggle('hidden');
    });

    // Close popover when clicking anywhere else
    document.addEventListener('click', () => {
        depthSelectorContainer.classList.remove('open');
        depthPopoverMenu.classList.add('hidden');
    });

    // Prevent popover close on clicking menu wrapper
    depthPopoverMenu.addEventListener('click', (e) => {
        e.stopPropagation();
    });

    // Handle option click
    popoverItems.forEach(item => {
        item.addEventListener('click', () => {
            const val = item.getAttribute('data-value');
            maxIterationsInput.value = val;
            
            popoverItems.forEach(i => i.classList.remove('active'));
            item.classList.add('active');

            const badgeText = item.querySelector('.popover-item-badge').textContent;
            const titleText = item.querySelector('.popover-item-title').textContent;
            activeDepthLabel.textContent = `${titleText} (${badgeText})`;

            depthSelectorContainer.classList.remove('open');
            depthPopoverMenu.classList.add('hidden');
        });
    });

    // Helper to visually update custom depth selection active states
    function updateSelectedDepthUI(iterations) {
        maxIterationsInput.value = iterations;
        popoverItems.forEach(item => {
            if (item.getAttribute('data-value') == iterations) {
                item.classList.add('active');
                const badgeText = item.querySelector('.popover-item-badge').textContent;
                const titleText = item.querySelector('.popover-item-title').textContent;
                activeDepthLabel.textContent = `${titleText} (${badgeText})`;
            } else {
                item.classList.remove('active');
            }
        });
    }

    // Check status on load to prevent losing data on refresh
    checkActiveSession();
    refreshHistory();


    // Expand textarea height dynamically as user types
    queryInput.addEventListener('input', () => {
        queryInput.style.height = 'auto';
        queryInput.style.height = `${queryInput.scrollHeight}px`;
    });

    // Helper to auto-scroll main chat window to bottom
    function scrollToBottom() {
        if (chatScrollWrapper) {
            chatScrollWrapper.scrollTop = chatScrollWrapper.scrollHeight;
        }
    }

    // Helper to log structured lines to console container
    function appendLog(text, type = 'system') {
        const line = document.createElement('div');
        line.className = `log-line ${type}-line`;
        line.textContent = text;
        liveReportContainer.appendChild(line);
        liveReportContainer.scrollTop = liveReportContainer.scrollHeight;
        
        // Increment log line count and update interactive badge
        logLineCount++;
        logsCountBadge.textContent = `${logLineCount} lines`;

        // Auto scroll main chat panel to keep newest entries visible
        scrollToBottom();
    }

    // Set state back to fresh landing page
    function resetToLanding() {
        if (eventSource) {
            eventSource.close();
        }
        fetch('/status')
            .then(res => res.json())
            .then(data => {
                if (data.status !== 'running') {
                    landingView.classList.remove('hidden');
                    responseView.classList.add('hidden');
                    downloadCard.classList.add('hidden');
                    geminiLoading.classList.add('hidden');
                    reportPreviewBox.classList.add('hidden');
                    queryInput.value = '';
                    queryInput.style.height = 'auto';
                    sendBtn.disabled = false;
                } else {
                    alert("A deep research pipeline is currently running. Please wait for completion before starting a new chat.");
                }
            });
    }

    newChatBtn.addEventListener('click', resetToLanding);

    // Support suggestion cards selection
    suggestionCards.forEach(card => {
        card.addEventListener('click', () => {
            const query = card.getAttribute('data-query');
            queryInput.value = query;
            queryInput.style.height = `${queryInput.scrollHeight}px`;
            queryInput.focus();
        });
    });

    // Check backend state on page load/refresh
    function checkActiveSession() {
        fetch('/status')
            .then(res => res.json())
            .then(data => {
                if (data.max_iterations) {
                    updateSelectedDepthUI(data.max_iterations);
                }
                if (data.status === 'running') {
                    restoreView(data.query, true);
                    connectSSE(data.query, data.max_iterations);
                } else if (data.status === 'completed') {
                    restoreView(data.query, false);
                    connectSSE(data.query, data.max_iterations);
                    fetchAndRenderPreview();
                } else if (data.status === 'error') {
                    restoreView(data.query, false);
                    connectSSE(data.query, data.max_iterations);
                }
            })
            .catch(err => {
                console.log("Session state check: Unauthorized or inactive.", err);
            });
    }

    // ---------------------------------------------------------------------------
    // Persistent history sidebar
    // ---------------------------------------------------------------------------

    let activeHistorySessionId = null;

    function refreshHistory() {
        fetch('/api/history')
            .then(res => res.ok ? res.json() : [])
            .then(sessions => {
                historyList.innerHTML = '';
                if (!sessions.length) {
                    const empty = document.createElement('div');
                    empty.className = 'history-empty';
                    empty.textContent = 'No research history yet.';
                    historyList.appendChild(empty);
                    return;
                }
                sessions.forEach(s => {
                    const item = document.createElement('div');
                    item.className = 'history-item';
                    if (s.session_id === activeHistorySessionId) item.classList.add('active');

                    // Date badge
                    const date = new Date(s.timestamp);
                    const label = date.toLocaleDateString('en-IN', { month: 'short', day: 'numeric' });

                    item.innerHTML = `
                        <span class="history-query">${s.user_query.length > 28 ? s.user_query.substring(0,28)+'...' : s.user_query}</span>
                        <span class="history-date">${label}</span>
                    `;
                    item.addEventListener('click', () => loadHistorySession(s.session_id, item));
                    historyList.appendChild(item);
                });
            })
            .catch(() => {});
    }

    function loadHistorySession(sessionId, itemEl) {
        activeHistorySessionId = sessionId;
        // Mark active
        document.querySelectorAll('.history-item').forEach(i => i.classList.remove('active'));
        if (itemEl) itemEl.classList.add('active');

        fetch(`/api/session/${sessionId}`)
            .then(res => res.ok ? res.json() : null)
            .then(rec => {
                if (!rec) return;

                // Restore the view layout
                landingView.classList.add('hidden');
                responseView.classList.remove('hidden');
                userQueryDisplay.textContent = rec.user_query;
                geminiLoading.classList.add('hidden');
                downloadCard.classList.remove('hidden');
                reportPreviewBox.classList.add('hidden');
                pipelineStatus.textContent = 'Research completed.';
                sendBtn.classList.remove('hidden');
                stopBtn.classList.add('hidden');

                // Replay logs
                liveReportContainer.innerHTML = '';
                logLineCount = 0;
                logsCountBadge.textContent = '0 lines';
                (rec.logs || []).forEach(line => {
                    let type = 'system';
                    if (line.startsWith('[OK]') || line.includes('complete')) type = 'success';
                    else if (line.startsWith('[Phase') || line.startsWith('---') || line.startsWith('===')) type = 'info';
                    else if (line.startsWith('[ERROR]')) type = 'error';
                    appendLog(line, type);
                });
                logsExpanderDetails.setAttribute('open', '');

                // Update download buttons to use session_id
                const dlPdf = document.getElementById('dl-pdf-btn');
                const dlTxt = document.getElementById('dl-txt-btn');
                if (dlPdf) dlPdf.href = `/download_pdf?session_id=${sessionId}`;
                if (dlTxt) dlTxt.href = `/download_report?session_id=${sessionId}`;

                // Fetch and render the report preview if txt_path exists
                if (rec.txt_path) {
                    fetch(`/download_report?session_id=${sessionId}`)
                        .then(r => r.ok ? r.text() : null)
                        .then(mdText => {
                            if (!mdText) return;
                            let html = mdText
                                .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
                                .replace(/^# (.*$)/gim,'<h2 class="preview-title">$1</h2>')
                                .replace(/^## (.*$)/gim,'<h3 class="preview-section-title">$1</h3>')
                                .replace(/^### (.*$)/gim,'<h4 class="preview-subsection-title">$1</h4>')
                                .replace(/\*\*(.*?)\*\*/g,'<strong>$1</strong>')
                                .replace(/\*(.*?)\*/g,'<em>$1</em>')
                                .replace(/- (.*$)/gim,'<li>$1</li>')
                                .replace(/\n/g,'<br>');
                            reportPreviewText.innerHTML = html;
                            reportPreviewBox.classList.remove('hidden');
                        })
                        .catch(() => {});
                }
            })
            .catch(() => {});
    }

    // Restores GUI layout according to active state
    function restoreView(query, isRunning) {
        landingView.classList.add('hidden');
        responseView.classList.remove('hidden');
        userQueryDisplay.textContent = query;
        liveReportContainer.innerHTML = '';
        downloadCard.classList.add('hidden');
        reportPreviewBox.classList.add('hidden');
        logLineCount = 0;
        logsCountBadge.textContent = '0 lines';

        if (isRunning) {
            geminiLoading.classList.remove('hidden');
            pipelineStatus.textContent = 'Resuming active research...';
            sendBtn.classList.add('hidden');
            stopBtn.classList.remove('hidden');
            // Close expander details on active run to match clean look
            logsExpanderDetails.removeAttribute('open');
        } else {
            geminiLoading.classList.add('hidden');
            pipelineStatus.textContent = 'Research completed.';
            downloadCard.classList.remove('hidden');
            sendBtn.classList.remove('hidden');
            stopBtn.classList.add('hidden');
            // Open log details on complete state for reference
            logsExpanderDetails.setAttribute('open', '');
        }

        // Refresh history sidebar to reflect new session
        refreshHistory();
    }

    // Dynamic markdown renderer helper for live preview panel
    function fetchAndRenderPreview() {
        fetch('/download_report')
            .then(res => {
                if (!res.ok) throw new Error("File not found");
                return res.text();
            })
            .then(mdText => {
                if (mdText && mdText.trim()) {
                    // Simple Regex-based Markdown to HTML renderer for clean UI layout
                    let html = mdText
                        .replace(/&/g, '&amp;')
                        .replace(/</g, '&lt;')
                        .replace(/>/g, '&gt;')
                        .replace(/^# (.*$)/gim, '<h2 class="preview-title">$1</h2>')
                        .replace(/^## (.*$)/gim, '<h3 class="preview-section-title">$1</h3>')
                        .replace(/^### (.*$)/gim, '<h4 class="preview-subsection-title">$1</h4>')
                        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                        .replace(/\*(.*?)\*/g, '<em>$1</em>')
                        .replace(/- (.*$)/gim, '<li>$1</li>')
                        .replace(/\n/g, '<br>');
                    
                    reportPreviewText.innerHTML = html;
                    reportPreviewBox.classList.remove('hidden');
                    scrollToBottom();
                }
            })
            .catch(err => {
                console.log("Report preview not compiled yet or download unavailable.", err);
            });
    }

    // Establishes connection to EventSource
    function connectSSE(query, maxIterations) {
        const params = new URLSearchParams({
            query: query,
            max_iterations: maxIterations
        });

        if (eventSource) {
            eventSource.close();
        }

        eventSource = new EventSource(`/run_research?${params.toString()}`);

        eventSource.onmessage = (event) => {
            const data = JSON.parse(event.data);
            const msg = data.message;
            const isError = data.error;

            if (isError) {
                appendLog(msg, 'error');
                pipelineStatus.textContent = 'Pipeline Failure';
                geminiLoading.classList.add('hidden');
                restoreView(query, false);
                eventSource.close();
                return;
            }

            // Determine line coloring
            let type = 'system';
            if (msg.startsWith('[OK]') || msg.includes('complete') || msg.includes('successful')) {
                type = 'success';
            } else if (msg.startsWith('[Phase') || msg.startsWith('---') || msg.startsWith('===')) {
                type = 'info';
            }

            appendLog(msg, type);

            // Update status text dynamically
            if (msg.includes('[Phase 1: Planning]')) {
                pipelineStatus.textContent = 'Analyzing objective & drafting research vectors...';
            } else if (msg.includes('RESEARCH ITERATION')) {
                const match = msg.match(/ITERATION \d/);
                pipelineStatus.textContent = match ? `Executing Research Loop ${match[0]}...` : 'Extracting sources...';
            } else if (msg.includes('[Phase 3: Deep Synthesis]')) {
                pipelineStatus.textContent = 'Generating 5-page PDF document...';
            }

            // Research Completed state
            if (msg.includes('Deep Research complete!')) {
                pipelineStatus.textContent = 'Research completed successfully.';
                geminiLoading.classList.add('hidden');
                downloadCard.classList.remove('hidden');
                restoreView(query, false);
                eventSource.close();
                fetchAndRenderPreview(); // Immediately load preview
            }
        };

        eventSource.onerror = () => {
            const logsText = liveReportContainer.textContent;
            if (logsText.includes('Deep Research complete!')) {
                pipelineStatus.textContent = 'Research completed.';
                geminiLoading.classList.add('hidden');
                downloadCard.classList.remove('hidden');
                fetchAndRenderPreview();
            } else {
                pipelineStatus.textContent = 'Session paused. Checking connection...';
            }
            restoreView(query, false);
            eventSource.close();
        };
    }

    // Stop Generation button click handler
    stopBtn.addEventListener('click', () => {
        pipelineStatus.textContent = 'Stopping research task...';
        stopBtn.disabled = true;
        fetch('/cancel_research', { method: 'POST' })
            .then(res => res.json())
            .then(data => {
                appendLog('[System] Research task cancelled by user request.', 'error');
                pipelineStatus.textContent = 'Research cancelled.';
                geminiLoading.classList.add('hidden');
                sendBtn.classList.remove('hidden');
                stopBtn.classList.add('hidden');
                stopBtn.disabled = false;
                if (eventSource) {
                    eventSource.close();
                }
            })
            .catch(err => {
                console.error("Error cancelling research:", err);
                stopBtn.disabled = false;
            });
    });

    // Form submission triggers SSE log stream
    form.addEventListener('submit', (e) => {
        e.preventDefault();

        const query = queryInput.value.trim();
        const maxIterations = document.getElementById('max_iterations').value;

        if (!query) return;

        // Clear query prompt immediately in input box
        queryInput.value = '';
        queryInput.style.height = 'auto';

        // Transition views cleanly like Gemini
        restoreView(query, true);

        // Connect and execute
        connectSSE(query, maxIterations);
    });
});
