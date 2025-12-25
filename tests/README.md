# AdaptiLearn Test Suite

Comprehensive tests for the AdaptiLearn AI-powered adaptive tutoring system.

## Test Files

### 1. test_backend.py
Unit tests for backend API endpoints:
- Health check endpoint
- Session management (create, get, list)
- Chat functionality (learning and Socratic modes)
- Profile management
- Subject tracking
- Knowledge assessment

### 2. test_integration.py
Integration tests for complete user flows:
- Complete learning session workflow
- Socratic mode conversation flow
- Multi-subject tracking
- Error handling and edge cases

## Running Tests

### Run all tests:
```bash
cd /app/tests
python -m pytest -v
```

### Run specific test file:
```bash
python -m pytest test_backend.py -v
python -m pytest test_integration.py -v
```

### Run specific test class:
```bash
python -m pytest test_backend.py::TestChatEndpoint -v
```

### Run specific test:
```bash
python -m pytest test_backend.py::TestChatEndpoint::test_chat_basic -v
```

### Run with coverage:
```bash
python -m pytest --cov=../backend --cov-report=html
```

## Test Coverage

### Backend Endpoints Tested:
- ✅ GET /api/health
- ✅ POST /api/sessions
- ✅ GET /api/sessions/{session_id}
- ✅ GET /api/sessions
- ✅ POST /api/chat
- ✅ GET /api/profile
- ✅ GET /api/profile/subjects

### Features Tested:
1. **Automatic Subject Detection**
   - Detects subject from user messages
   - Handles subject continuity
   - Tracks multiple subjects separately

2. **Knowledge Assessment**
   - Starts at beginner level
   - Adapts to user sophistication
   - Tracks progress over time

3. **Adaptive Responses**
   - Generates beginner-friendly explanations
   - Adjusts complexity based on level
   - Uses appropriate analogies

4. **Socratic Mode**
   - Asks guiding questions
   - Avoids direct answers
   - Encourages discovery

5. **Session Management**
   - Creates and tracks sessions
   - Maintains conversation history
   - Links messages to subjects

6. **Profile & Progress**
   - Tracks user statistics
   - Lists explored subjects
   - Shows knowledge levels

## Test Data

Tests use randomly generated user IDs to avoid conflicts:
- `test_user_{random}` for basic tests
- `flow_test_{random}` for integration tests
- `socratic_test_{random}` for Socratic mode tests
- `multi_subject_{random}` for multi-subject tests

## Expected Results

All tests should pass with:
- ✅ All API endpoints returning correct status codes
- ✅ Correct data structures in responses
- ✅ Proper subject detection
- ✅ Appropriate knowledge level assignment
- ✅ Functional Socratic mode
- ✅ Multi-subject tracking
- ✅ Error handling for edge cases

## Troubleshooting

### If tests fail:

1. **Check backend is running:**
   ```bash
   curl http://localhost:8001/api/health
   ```

2. **Check MongoDB connection:**
   ```bash
   mongosh --eval "db.runCommand({ ping: 1 })"
   ```

3. **Check environment variables:**
   ```bash
   cat /app/backend/.env
   ```

4. **Check backend logs:**
   ```bash
   tail -f /var/log/supervisor/backend.err.log
   ```

5. **Restart services:**
   ```bash
   sudo supervisorctl restart backend
   ```

## Notes

- Tests use FastAPI TestClient for endpoint testing
- Some tests may take longer due to AI response generation
- Gemini API calls are made during tests (ensure API key is valid)
- Tests create temporary data in MongoDB that can be cleaned up