/* ChatPanel.js — Streaming chat interface with MediMinder agent */

(function () {
  'use strict';

  const QUICK_PROMPTS = [
    'Check my interactions',
    "What's due today?",
    'Log a symptom',
    'Refill status',
  ];

  function formatTime(date) {
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }

  function MessageBubble({ message }) {
    const isUser = message.role === 'user';
    return (
      <div className={`chat-message ${isUser ? 'user' : 'agent'}`}>
        {!isUser && (
          <div className="chat-avatar agent-avatar" aria-hidden="true">
            💊
          </div>
        )}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4, maxWidth: '100%' }}>
          <div className={isUser ? 'bubble-user' : 'bubble-agent'}>
            {message.text}
          </div>
          <div className="chat-time">{formatTime(message.timestamp)}</div>
        </div>
        {isUser && (
          <div className="chat-avatar user-avatar" aria-hidden="true">
            👤
          </div>
        )}
      </div>
    );
  }

  function TypingIndicator() {
    return (
      <div className="chat-message agent" aria-label="MediMinder is typing" aria-live="polite">
        <div className="chat-avatar agent-avatar" aria-hidden="true">💊</div>
        <div className="typing-indicator" role="status">
          <div className="typing-dot" />
          <div className="typing-dot" />
          <div className="typing-dot" />
        </div>
      </div>
    );
  }

  function ChatPanel({ sessionId }) {
    const [messages, setMessages] = React.useState([
      {
        id: 'welcome',
        role: 'agent',
        text: "Hi! I'm MediMinder. I can help you check drug interactions, review your schedule, log symptoms, and more. How can I help you today?",
        timestamp: new Date(),
      }
    ]);
    const [input, setInput] = React.useState('');
    const [typing, setTyping] = React.useState(false);
    const [error, setError] = React.useState(null);
    const [showQuickPrompts, setShowQuickPrompts] = React.useState(true);
    const messagesEndRef = React.useRef(null);
    const inputRef = React.useRef(null);
    const sid = sessionId || React.useRef('session_' + Date.now()).current;

    function scrollToBottom() {
      messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }

    React.useEffect(() => {
      scrollToBottom();
    }, [messages, typing]);

    async function sendMessage(text) {
      if (!text.trim()) return;
      const userMsg = {
        id: 'u_' + Date.now(),
        role: 'user',
        text: text.trim(),
        timestamp: new Date(),
      };
      setMessages(prev => [...prev, userMsg]);
      setInput('');
      setTyping(true);
      setError(null);
      setShowQuickPrompts(false);

      // Create a placeholder for agent response
      const agentMsgId = 'a_' + Date.now();
      let fullText = '';

      try {
        // Use the global API module (injected via window by api.js loaded as module)
        const gen = window.__api.sendChatMessage(text.trim(), sid);

        let firstChunk = true;
        for await (const chunk of gen) {
          if (firstChunk) {
            setTyping(false);
            setMessages(prev => [...prev, {
              id: agentMsgId,
              role: 'agent',
              text: chunk,
              timestamp: new Date(),
            }]);
            firstChunk = false;
          } else {
            fullText += chunk;
            setMessages(prev => prev.map(m =>
              m.id === agentMsgId
                ? { ...m, text: m.text + chunk }
                : m
            ));
          }
        }

        if (firstChunk) {
          // No chunks received
          setTyping(false);
          setError('No response received from the agent.');
        }
      } catch (err) {
        console.error('Chat error:', err);
        setTyping(false);
        setError('Could not connect to MediMinder agent. Make sure the server is running.');
      }
    }

    function handleKeyDown(e) {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage(input);
      }
    }

    return (
      <div className="page-fade-in" style={{ display: 'flex', flexDirection: 'column', height: 'calc(100vh - 120px)', minHeight: 400 }}>
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <h2 className="page-title">MediMinder Chat</h2>
          <p className="page-subtitle">Ask questions about your medications and health</p>
        </div>

        <div className="card" style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden', padding: 0 }}>
          {/* Messages */}
          <div
            className="chat-messages"
            role="log"
            aria-label="Chat messages"
            aria-live="polite"
          >
            {messages.map(msg => (
              <MessageBubble key={msg.id} message={msg} />
            ))}
            {typing && <TypingIndicator />}
            {error && (
              <div className="alert-banner critical" role="alert" style={{ margin: 'var(--space-2) 0' }}>
                <span className="alert-banner-icon" aria-hidden="true">⚠️</span>
                <div className="alert-banner-content">
                  <div className="alert-banner-message">{error}</div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input area */}
          <div className="chat-input-bar">
            {showQuickPrompts && (
              <div className="chat-quick-prompts" role="group" aria-label="Quick prompts">
                {QUICK_PROMPTS.map(prompt => (
                  <button
                    key={prompt}
                    className="chat-quick-prompt"
                    onClick={() => sendMessage(prompt)}
                    aria-label={`Quick prompt: ${prompt}`}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            )}

            <div className="chat-input-row">
              <label htmlFor="chat-input-field" className="sr-only">Type your message</label>
              <textarea
                ref={inputRef}
                id="chat-input-field"
                className="chat-input"
                placeholder="Ask about your medications…"
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                rows={1}
                aria-label="Message input"
                aria-multiline="false"
                disabled={typing}
              />
              <button
                className="chat-send-btn"
                onClick={() => sendMessage(input)}
                disabled={!input.trim() || typing}
                aria-label="Send message"
              >
                ➤
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  window.ChatPanel = ChatPanel;
})();
