"""Integration tests for AdaptiLearn"""
import pytest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../backend'))

from fastapi.testclient import TestClient
from server import app
import uuid

client = TestClient(app)

class TestCompleteUserFlow:
    """Test complete user journey through the application"""
    
    def test_complete_learning_session(self):
        """Test a complete learning session from start to finish"""
        user_id = f"flow_test_{uuid.uuid4().hex[:8]}"
        
        # Step 1: Create a session
        session_response = client.post(
            "/api/sessions",
            headers={"x-user-id": user_id}
        )
        assert session_response.status_code == 200
        session_id = session_response.json()["sessionId"]
        
        # Step 2: Get initial profile
        profile_response = client.get(
            "/api/profile",
            headers={"x-user-id": user_id}
        )
        assert profile_response.status_code == 200
        initial_subjects = profile_response.json()["stats"]["subjectsExplored"]
        
        # Step 3: Send first learning message
        chat1_response = client.post(
            "/api/chat",
            json={
                "message": "What is artificial intelligence?",
                "sessionId": session_id,
                "mode": "learning"
            },
            headers={"x-user-id": user_id}
        )
        assert chat1_response.status_code == 200
        chat1_data = chat1_response.json()
        assert chat1_data["detectedSubject"] is not None
        first_subject = chat1_data["detectedSubject"]
        
        # Step 4: Send follow-up message on same subject
        chat2_response = client.post(
            "/api/chat",
            json={
                "message": "Can you explain machine learning?",
                "sessionId": session_id,
                "mode": "learning"
            },
            headers={"x-user-id": user_id}
        )
        assert chat2_response.status_code == 200
        
        # Step 5: Switch to different subject
        chat3_response = client.post(
            "/api/chat",
            json={
                "message": "Tell me about cooking pasta",
                "sessionId": session_id,
                "mode": "learning"
            },
            headers={"x-user-id": user_id}
        )
        assert chat3_response.status_code == 200
        chat3_data = chat3_response.json()
        # Should be a different subject
        assert chat3_data["detectedSubject"] != first_subject
        
        # Step 6: Get updated profile
        final_profile = client.get(
            "/api/profile",
            headers={"x-user-id": user_id}
        )
        assert final_profile.status_code == 200
        final_subjects = final_profile.json()["stats"]["subjectsExplored"]
        # Should have explored subjects now
        assert final_subjects >= initial_subjects
        
        # Step 7: Get subjects list
        subjects_response = client.get(
            "/api/profile/subjects",
            headers={"x-user-id": user_id}
        )
        assert subjects_response.status_code == 200
        subjects = subjects_response.json()["subjects"]
        assert len(subjects) > 0
        # Each subject should have required fields
        for subject in subjects:
            assert "subjectId" in subject
            assert "displayName" in subject
            assert "knowledgeLevel" in subject
            assert "levelCategory" in subject
        
        # Step 8: Get session details
        session_details = client.get(
            f"/api/sessions/{session_id}",
            headers={"x-user-id": user_id}
        )
        assert session_details.status_code == 200
        session_data = session_details.json()
        assert "session" in session_data
        assert "messages" in session_data
        # Should have multiple messages (initial + 3 user + 3 assistant = 7)
        assert len(session_data["messages"]) >= 6

class TestSocraticMode:
    """Test Socratic dialogue mode functionality"""
    
    def test_socratic_mode_workflow(self):
        """Test Socratic mode conversation flow"""
        user_id = f"socratic_test_{uuid.uuid4().hex[:8]}"
        
        # Create session
        session_response = client.post(
            "/api/sessions",
            headers={"x-user-id": user_id}
        )
        session_id = session_response.json()["sessionId"]
        
        # Ask a question in Socratic mode
        response = client.post(
            "/api/chat",
            json={
                "message": "Why does ice float on water?",
                "sessionId": session_id,
                "mode": "socratic"
            },
            headers={"x-user-id": user_id}
        )
        assert response.status_code == 200
        data = response.json()
        content = data["content"]
        
        # Should contain questions (? or bullet points)
        assert "?" in content or "•" in content
        # Should not directly answer (heuristic: no definitive statements)
        # Socratic responses guide with questions

class TestMultiSubjectTracking:
    """Test tracking multiple subjects"""
    
    def test_multiple_subjects(self):
        """Test that different subjects are tracked separately"""
        user_id = f"multi_subject_{uuid.uuid4().hex[:8]}"
        
        subjects_to_test = [
            "What is calculus?",
            "How do you bake bread?",
            "Explain blockchain technology",
            "What is classical music?"
        ]
        
        for question in subjects_to_test:
            response = client.post(
                "/api/chat",
                json={
                    "message": question,
                    "mode": "learning"
                },
                headers={"x-user-id": user_id}
            )
            assert response.status_code == 200
        
        # Get subjects
        subjects_response = client.get(
            "/api/profile/subjects",
            headers={"x-user-id": user_id}
        )
        assert subjects_response.status_code == 200
        subjects = subjects_response.json()["subjects"]
        
        # Should have multiple different subjects
        assert len(subjects) >= 2
        subject_names = [s["displayName"] for s in subjects]
        # Check uniqueness
        assert len(subject_names) == len(set(subject_names))

class TestErrorHandling:
    """Test error handling and edge cases"""
    
    def test_invalid_session_id(self):
        """Test getting invalid session"""
        response = client.get(
            "/api/sessions/invalid-session-id",
            headers={"x-user-id": "test_user"}
        )
        assert response.status_code == 404
    
    def test_empty_message(self):
        """Test sending empty message"""
        response = client.post(
            "/api/chat",
            json={
                "message": "",
                "mode": "learning"
            },
            headers={"x-user-id": "test_user"}
        )
        # Should handle gracefully (either 200 with error message or 422)
        assert response.status_code in [200, 422]
    
    def test_missing_user_id(self):
        """Test requests without user ID"""
        response = client.post(
            "/api/chat",
            json={
                "message": "Test message",
                "mode": "learning"
            }
        )
        assert response.status_code == 422

if __name__ == "__main__":
    pytest.main([__file__, "-v"])