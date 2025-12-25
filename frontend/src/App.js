import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { Send, BookOpen, Brain, MessageCircle, Settings, BarChart3, Sparkles } from 'lucide-react';
import '@/App.css';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

// Generate userId if not exists
const getUserId = () => {
  let userId = localStorage.getItem('adaptlearn_userId');
  if (!userId) {
    userId = 'user_' + Math.random().toString(36).substr(2, 9);
    localStorage.setItem('adaptlearn_userId', userId);
  }
  return userId;
};

function App() {
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [sessionId, setSessionId] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [mode, setMode] = useState('learning');
  const [currentSubject, setCurrentSubject] = useState(null);
  const [knowledgeLevel, setKnowledgeLevel] = useState(null);
  const [levelCategory, setLevelCategory] = useState(null);
  const [showSidebar, setShowSidebar] = useState(false);
  const [profile, setProfile] = useState(null);
  const [subjects, setSubjects] = useState([]);
  const messagesEndRef = useRef(null);
  const userId = getUserId();

  useEffect(() => {
    initializeSession();
    loadProfile();
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const initializeSession = async () => {
    try {
      const response = await axios.post(
        `${API}/sessions`,
        {},
        { headers: { 'x-user-id': userId } }
      );
      setSessionId(response.data.sessionId);
      setMessages([{
        role: 'assistant',
        content: response.data.message,
        timestamp: new Date()
      }]);
    } catch (error) {
      console.error('Failed to initialize session:', error);
    }
  };

  const loadProfile = async () => {
    try {
      const [profileRes, subjectsRes] = await Promise.all([
        axios.get(`${API}/profile`, { headers: { 'x-user-id': userId } }),
        axios.get(`${API}/profile/subjects`, { headers: { 'x-user-id': userId } })
      ]);
      setProfile(profileRes.data);
      setSubjects(subjectsRes.data.subjects);
    } catch (error) {
      console.error('Failed to load profile:', error);
    }
  };

  const sendMessage = async (e) => {
    e.preventDefault();
    if (!inputMessage.trim() || isLoading) return;

    const userMessage = {
      role: 'user',
      content: inputMessage,
      timestamp: new Date()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputMessage('');
    setIsLoading(true);

    try {
      const response = await axios.post(
        `${API}/chat`,
        {
          message: inputMessage,
          sessionId: sessionId,
          mode: mode
        },
        { headers: { 'x-user-id': userId } }
      );

      const assistantMessage = {
        role: 'assistant',
        content: response.data.content,
        timestamp: new Date()
      };

      setMessages(prev => [...prev, assistantMessage]);
      setCurrentSubject(response.data.detectedSubject);
      setKnowledgeLevel(response.data.knowledgeLevel);
      setLevelCategory(response.data.levelCategory);
      
      // Reload subjects
      loadProfile();
    } catch (error) {
      console.error('Failed to send message:', error);
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: 'Sorry, I encountered an error. Please try again.',
        timestamp: new Date()
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const getLevelColor = (category) => {
    switch (category) {
      case 'beginner': return 'text-emerald-500';
      case 'intermediate': return 'text-blue-500';
      case 'advanced': return 'text-purple-500';
      default: return 'text-gray-500';
    }
  };

  return (
    <div className="app-container" data-testid="adaptlearn-app">
      {/* Header */}
      <header className="app-header" data-testid="app-header">
        <div className="header-content">
          <div className="logo-section">
            <Brain className="logo-icon" />
            <h1 className="app-title">AdaptiLearn</h1>
          </div>
          
          <div className="header-controls">
            {currentSubject && (
              <div className="subject-indicator" data-testid="current-subject">
                <BookOpen size={16} />
                <span>{currentSubject}</span>
                {levelCategory && (
                  <span className={`level-badge ${getLevelColor(levelCategory)}`} data-testid="knowledge-level">
                    {levelCategory}
                  </span>)
                }
              </div>
            )}
            
            <button
              className={`mode-toggle ${mode === 'socratic' ? 'active' : ''}`}
              onClick={() => setMode(mode === 'learning' ? 'socratic' : 'learning')}
              data-testid="mode-toggle-btn"
            >
              <Sparkles size={16} />
              <span>{mode === 'learning' ? 'Learning' : 'Socratic'}</span>
            </button>
            
            <button
              className="sidebar-toggle"
              onClick={() => setShowSidebar(!showSidebar)}
              data-testid="sidebar-toggle-btn"
            >
              <BarChart3 size={20} />
            </button>
          </div>
        </div>
      </header>

      <div className="main-content">
        {/* Chat Area */}
        <div className="chat-container" data-testid="chat-container">
          <div className="messages-list">
            {messages.map((msg, idx) => (
              <div
                key={idx}
                className={`message ${msg.role}`}
                data-testid={`message-${msg.role}`}
              >
                <div className="message-avatar">
                  {msg.role === 'assistant' ? <Brain size={20} /> : <MessageCircle size={20} />}
                </div>
                <div className="message-content">
                  <div className="message-text">{msg.content}</div>
                </div>
              </div>
            ))}
            
            {isLoading && (
              <div className="message assistant" data-testid="loading-indicator">
                <div className="message-avatar">
                  <Brain size={20} />
                </div>
                <div className="message-content">
                  <div className="typing-indicator">
                    <span></span>
                    <span></span>
                    <span></span>
                  </div>
                </div>
              </div>
            )}
            
            <div ref={messagesEndRef} />
          </div>

          {/* Input Area */}
          <form className="input-container" onSubmit={sendMessage} data-testid="message-form">
            <input
              type="text"
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              placeholder="Ask me anything... quantum physics, cooking, programming, history..."
              className="message-input"
              disabled={isLoading}
              data-testid="message-input"
            />
            <button
              type="submit"
              className="send-button"
              disabled={isLoading || !inputMessage.trim()}
              data-testid="send-button"
            >
              <Send size={20} />
            </button>
          </form>
        </div>

        {/* Sidebar */}
        {showSidebar && (
          <div className="sidebar" data-testid="sidebar">
            <div className="sidebar-header">
              <h2>Your Progress</h2>
            </div>
            
            <div className="sidebar-content">
              {profile && (
                <div className="stats-section">
                  <h3>Statistics</h3>
                  <div className="stat-item">
                    <span>Subjects Explored</span>
                    <strong data-testid="subjects-count">{profile.stats.subjectsExplored}</strong>
                  </div>
                  <div className="stat-item">
                    <span>Total Conversations</span>
                    <strong>{profile.stats.totalConversations}</strong>
                  </div>
                </div>
              )}
              
              <div className="subjects-section">
                <h3>Subjects You've Explored</h3>
                <div className="subjects-list">
                  {subjects.length === 0 ? (
                    <p className="empty-state">Start chatting to explore subjects!</p>
                  ) : (
                    subjects.map((subject, idx) => (
                      <div key={idx} className="subject-card" data-testid="subject-card">
                        <div className="subject-name">{subject.displayName}</div>
                        <div className="subject-level">
                          <span className={getLevelColor(subject.levelCategory)}>
                            {subject.levelCategory}
                          </span>
                          <span className="level-score">{subject.knowledgeLevel}/100</span>
                        </div>
                        <div className="subject-meta">
                          <span>{subject.totalMessages} messages</span>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;