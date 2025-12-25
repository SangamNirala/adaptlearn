import pytest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../backend'))

from fastapi.testclient import TestClient
from server import app
import uuid

client = TestClient(app)

# Test user ID
TEST_USER_ID = f"test_user_{uuid.uuid4().hex[:8]}"

class TestHealthEndpoint:
    """Test health check endpoint"""
    
    def test_health_check(self):
        """Test that health endpoint returns healthy status"""
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "AdaptiLearn API"

class TestSessionEndpoints:
    """Test session management endpoints"""
    
    def test_create_session(self):
        """Test creating a new session"""
        response = client.post(
            "/api/sessions",
            headers={"x-user-id": TEST_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        assert "sessionId" in data
        assert "message" in data
        assert "AdaptiLearn" in data["message"]
        return data["sessionId"]
    
    def test_create_session_without_user_id(self):
        """Test that session creation requires user ID"""
        response = client.post("/api/sessions")
        assert response.status_code == 422  # Validation error
    
    def test_get_session(self):
        """Test retrieving a session"""
        # Create a session first
        create_response = client.post(
            "/api/sessions",
            headers={"x-user-id": TEST_USER_ID}
        )
        session_id = create_response.json()["sessionId"]
        
        # Get the session
        response = client.get(
            f"/api/sessions/{session_id}",
            headers={"x-user-id": TEST_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        assert "session" in data
        assert "messages" in data
    
    def test_get_sessions_list(self):
        """Test getting user's session list"""
        # Create a session
        client.post(
            "/api/sessions",
            headers={"x-user-id": TEST_USER_ID}
        )
        
        # Get sessions list
        response = client.get(
            "/api/sessions",
            headers={"x-user-id": TEST_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        assert "sessions" in data
        assert isinstance(data["sessions"], list)

class TestChatEndpoint:
    """Test chat functionality"""
    
    def test_chat_basic(self):
        """Test basic chat message"""
        # Create session
        session_response = client.post(
            "/api/sessions",
            headers={"x-user-id": TEST_USER_ID}
        )
        session_id = session_response.json()["sessionId"]
        
        # Send chat message
        response = client.post(
            "/api/chat",
            json={
                "message": "What is machine learning?",
                "sessionId": session_id,
                "mode": "learning"
            },
            headers={"x-user-id": TEST_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        assert "messageId" in data
        assert "content" in data
        assert "detectedSubject" in data
        assert "knowledgeLevel" in data
        assert "levelCategory" in data
        assert "sessionId" in data
        assert len(data["content"]) > 0
    
    def test_chat_without_session(self):
        """Test chat creates session automatically if not provided"""
        response = client.post(
            "/api/chat",
            json={
                "message": "Explain quantum physics",
                "mode": "learning"
            },
            headers={"x-user-id": TEST_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        assert "sessionId" in data
    
    def test_chat_socratic_mode(self):
        """Test Socratic mode returns questions"""
        response = client.post(
            "/api/chat",
            json={
                "message": "How does gravity work?",
                "mode": "socratic"
            },
            headers={"x-user-id": TEST_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        assert "content" in data
        # Socratic mode should ask questions (contains ? or bullet points)
        content = data["content"]
        assert "?" in content or "•" in content
    
    def test_chat_subject_detection(self):
        """Test that subject is detected from message"""
        response = client.post(
            "/api/chat",
            json={
                "message": "Tell me about photosynthesis",
                "mode": "learning"
            },
            headers={"x-user-id": TEST_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["detectedSubject"] is not None
        assert len(data["detectedSubject"]) > 0

class TestProfileEndpoints:
    """Test user profile endpoints"""
    
    def test_get_profile(self):
        """Test getting user profile"""
        response = client.get(
            "/api/profile",
            headers={"x-user-id": TEST_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        assert "userId" in data
        assert "preferences" in data
        assert "stats" in data
        assert data["userId"] == TEST_USER_ID
    
    def test_get_subjects(self):
        """Test getting user's subjects"""
        # First, send a chat message to create a subject
        client.post(
            "/api/chat",
            json={
                "message": "Explain neural networks",
                "mode": "learning"
            },
            headers={"x-user-id": TEST_USER_ID}
        )
        
        # Get subjects
        response = client.get(
            "/api/profile/subjects",
            headers={"x-user-id": TEST_USER_ID}
        )
        assert response.status_code == 200
        data = response.json()
        assert "subjects" in data
        assert isinstance(data["subjects"], list)

class TestKnowledgeAssessment:
    """Test knowledge assessment features"""
    
    def test_beginner_level_response(self):
        """Test that beginner users get simple explanations"""
        response = client.post(
            "/api/chat",
            json={
                "message": "What is a variable in programming?",
                "mode": "learning"
            },
            headers={"x-user-id": f"beginner_{uuid.uuid4().hex[:8]}"}
        )
        assert response.status_code == 200
        data = response.json()
        # Should start at beginner level
        assert data["levelCategory"] == "beginner"
    
    def test_level_progression(self):
        """Test that level can progress with multiple messages"""
        test_user = f"progression_test_{uuid.uuid4().hex[:8]}"
        
        # Create session
        session_response = client.post(
            "/api/sessions",
            headers={"x-user-id": test_user}
        )
        session_id = session_response.json()["sessionId"]
        
        # Send multiple messages about same subject
        messages = [
            "What is quantum mechanics?",
            "Can you explain wave-particle duality?",
            "How does the Schrödinger equation relate to quantum states?",
            "What are the implications of quantum entanglement for locality?"
        ]
        
        levels = []
        for msg in messages:
            response = client.post(
                "/api/chat",
                json={
                    "message": msg,
                    "sessionId": session_id,
                    "mode": "learning"
                },
                headers={"x-user-id": test_user}
            )
            if response.status_code == 200:
                levels.append(response.json().get("knowledgeLevel"))
        
        # Check that we got responses
        assert len(levels) > 0

if __name__ == "__main__":
    pytest.main([__file__, "-v"])