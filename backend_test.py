#!/usr/bin/env python3
"""
Backend Test Suite for AdaptiLearn Knowledge Level Progression
Tests the knowledge level progression feature as described in the review request.
"""

import requests
import json
import time
from typing import Dict, Any, Optional

# Backend URL from frontend/.env
BACKEND_URL = "https://watermark-free-19.preview.emergentagent.com/api"
TEST_USER_ID = "test_user_progression_123"

class AdaptiLearnTester:
    def __init__(self):
        self.session_id = None
        self.headers = {"x-user-id": TEST_USER_ID}
        self.test_results = []
        
    def log_result(self, test_name: str, success: bool, details: str, data: Optional[Dict] = None):
        """Log test result"""
        result = {
            "test": test_name,
            "success": success,
            "details": details,
            "data": data,
            "timestamp": time.time()
        }
        self.test_results.append(result)
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {details}")
        if data:
            print(f"   Data: {json.dumps(data, indent=2)}")
        print()

    def test_health_check(self) -> bool:
        """Test if backend is accessible"""
        try:
            response = requests.get(f"{BACKEND_URL}/health", timeout=10)
            if response.status_code == 200:
                self.log_result("Health Check", True, "Backend is accessible")
                return True
            else:
                self.log_result("Health Check", False, f"Backend returned status {response.status_code}")
                return False
        except Exception as e:
            self.log_result("Health Check", False, f"Backend not accessible: {str(e)}")
            return False

    def test_create_session(self) -> bool:
        """Test session creation"""
        try:
            response = requests.post(f"{BACKEND_URL}/sessions", headers=self.headers, timeout=10)
            if response.status_code == 200:
                data = response.json()
                self.session_id = data.get("sessionId")
                if self.session_id:
                    self.log_result("Create Session", True, f"Session created successfully", {"sessionId": self.session_id})
                    return True
                else:
                    self.log_result("Create Session", False, "No sessionId in response", data)
                    return False
            else:
                self.log_result("Create Session", False, f"Failed with status {response.status_code}: {response.text}")
                return False
        except Exception as e:
            self.log_result("Create Session", False, f"Exception: {str(e)}")
            return False

    def send_chat_message(self, message: str, expected_assessment: bool = False) -> Optional[Dict]:
        """Send a chat message and return response"""
        try:
            payload = {
                "message": message,
                "sessionId": self.session_id,
                "mode": "learning"
            }
            response = requests.post(f"{BACKEND_URL}/chat", headers=self.headers, json=payload, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                assessment_info = ""
                if expected_assessment:
                    level = data.get("knowledgeLevel")
                    category = data.get("levelCategory")
                    if level is not None and category:
                        assessment_info = f" (Level: {level}, Category: {category})"
                
                self.log_result("Send Message", True, f"Message sent successfully{assessment_info}", {
                    "message": message[:50] + "..." if len(message) > 50 else message,
                    "knowledgeLevel": data.get("knowledgeLevel"),
                    "levelCategory": data.get("levelCategory"),
                    "detectedSubject": data.get("detectedSubject")
                })
                return data
            else:
                self.log_result("Send Message", False, f"Failed with status {response.status_code}: {response.text}")
                return None
        except Exception as e:
            self.log_result("Send Message", False, f"Exception: {str(e)}")
            return None

    def test_knowledge_progression(self) -> bool:
        """Test the complete knowledge level progression scenario"""
        print("=== TESTING KNOWLEDGE LEVEL PROGRESSION ===\n")
        
        # Messages with increasing complexity about quantum physics
        messages = [
            "What is quantum entanglement?",  # Message 1
            "Can you explain it more?",       # Message 2  
            "Tell me about quantum states",   # Message 3 - Should trigger initial assessment
            "How does the superposition collapse relate to the measurement problem in quantum mechanics?",  # Message 4
            "What about the EPR paradox?",    # Message 5
            "Can you explain Bell's inequality theorem?",  # Message 6
            "What are the implications of non-locality for hidden variable theories?",  # Message 7
            "How does quantum decoherence affect the measurement problem?"  # Message 8 - Should trigger reassessment
        ]
        
        responses = []
        initial_level = None
        final_level = None
        initial_category = None
        final_category = None
        
        for i, message in enumerate(messages, 1):
            print(f"--- Sending Message {i} ---")
            
            # Expect assessment after message 3 and 8
            expect_assessment = (i == 3 or i == 8)
            response = self.send_chat_message(message, expect_assessment)
            
            if not response:
                self.log_result("Knowledge Progression", False, f"Failed to send message {i}")
                return False
                
            responses.append(response)
            
            # Capture initial assessment (after message 3)
            if i == 3:
                initial_level = response.get("knowledgeLevel")
                initial_category = response.get("levelCategory")
                
                if initial_level is None:
                    self.log_result("Initial Assessment", False, "No knowledge level in response after 3 messages")
                    return False
                else:
                    self.log_result("Initial Assessment", True, f"Initial assessment completed: Level {initial_level}, Category {initial_category}")
            
            # Capture final assessment (after message 8)
            if i == 8:
                final_level = response.get("knowledgeLevel")
                final_category = response.get("levelCategory")
                
                if final_level is None:
                    self.log_result("Final Assessment", False, "No knowledge level in response after 8 messages")
                    return False
                else:
                    self.log_result("Final Assessment", True, f"Final assessment completed: Level {final_level}, Category {final_category}")
            
            # Small delay between messages
            time.sleep(1)
        
        # Analyze progression
        return self.analyze_progression(initial_level, final_level, initial_category, final_category)

    def analyze_progression(self, initial_level: int, final_level: int, initial_category: str, final_category: str) -> bool:
        """Analyze if knowledge level progression is working correctly"""
        print("=== ANALYZING PROGRESSION ===\n")
        
        success = True
        
        # Check initial level is around 30-35 for beginner questions
        if initial_level < 25 or initial_level > 40:
            self.log_result("Initial Level Range", False, f"Initial level {initial_level} not in expected range 25-40")
            success = False
        else:
            self.log_result("Initial Level Range", True, f"Initial level {initial_level} in expected range")
        
        # Check final level has progressed to 45-65 range
        if final_level < 40 or final_level > 70:
            self.log_result("Final Level Range", False, f"Final level {final_level} not in expected range 40-70")
            success = False
        else:
            self.log_result("Final Level Range", True, f"Final level {final_level} in expected range")
        
        # Check progression occurred
        if final_level <= initial_level:
            self.log_result("Level Progression", False, f"No progression: {initial_level} -> {final_level}")
            success = False
        else:
            progression = final_level - initial_level
            self.log_result("Level Progression", True, f"Level progressed by {progression} points: {initial_level} -> {final_level}")
        
        # Check category progression
        if initial_category == "beginner" and final_category in ["intermediate", "advanced"]:
            self.log_result("Category Progression", True, f"Category progressed: {initial_category} -> {final_category}")
        else:
            self.log_result("Category Progression", False, f"Category did not progress as expected: {initial_category} -> {final_category}")
            success = False
        
        return success

    def test_get_profile_subjects(self) -> bool:
        """Test getting profile subjects to verify stored progress"""
        try:
            response = requests.get(f"{BACKEND_URL}/profile/subjects", headers=self.headers, timeout=10)
            if response.status_code == 200:
                data = response.json()
                subjects = data.get("subjects", [])
                
                # Look for quantum physics related subject
                quantum_subject = None
                for subject in subjects:
                    if "quantum" in subject.get("subjectId", "").lower():
                        quantum_subject = subject
                        break
                
                if quantum_subject:
                    self.log_result("Profile Subjects", True, "Quantum physics subject found in profile", {
                        "subjectId": quantum_subject.get("subjectId"),
                        "knowledgeLevel": quantum_subject.get("knowledgeLevel"),
                        "levelCategory": quantum_subject.get("levelCategory"),
                        "totalMessages": quantum_subject.get("totalMessages")
                    })
                    return True
                else:
                    self.log_result("Profile Subjects", False, "No quantum physics subject found in profile", {"subjects": [s.get("subjectId") for s in subjects]})
                    return False
            else:
                self.log_result("Profile Subjects", False, f"Failed with status {response.status_code}: {response.text}")
                return False
        except Exception as e:
            self.log_result("Profile Subjects", False, f"Exception: {str(e)}")
            return False

    def run_all_tests(self) -> Dict[str, Any]:
        """Run all tests and return summary"""
        print("🧪 Starting AdaptiLearn Knowledge Progression Tests\n")
        
        # Test 1: Health check
        if not self.test_health_check():
            return self.get_summary()
        
        # Test 2: Create session
        if not self.test_create_session():
            return self.get_summary()
        
        # Test 3: Knowledge progression scenario
        progression_success = self.test_knowledge_progression()
        
        # Test 4: Verify stored progress
        profile_success = self.test_get_profile_subjects()
        
        return self.get_summary()

    def get_summary(self) -> Dict[str, Any]:
        """Get test summary"""
        total_tests = len(self.test_results)
        passed_tests = len([r for r in self.test_results if r["success"]])
        failed_tests = total_tests - passed_tests
        
        summary = {
            "total_tests": total_tests,
            "passed": passed_tests,
            "failed": failed_tests,
            "success_rate": (passed_tests / total_tests * 100) if total_tests > 0 else 0,
            "results": self.test_results
        }
        
        print("=" * 50)
        print("🏁 TEST SUMMARY")
        print("=" * 50)
        print(f"Total Tests: {total_tests}")
        print(f"Passed: {passed_tests}")
        print(f"Failed: {failed_tests}")
        print(f"Success Rate: {summary['success_rate']:.1f}%")
        
        if failed_tests > 0:
            print("\n❌ FAILED TESTS:")
            for result in self.test_results:
                if not result["success"]:
                    print(f"  - {result['test']}: {result['details']}")
        
        return summary

def main():
    """Main test execution"""
    tester = AdaptiLearnTester()
    summary = tester.run_all_tests()
    
    # Save results to file
    with open("/app/test_results_knowledge_progression.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    
    print(f"\n📊 Detailed results saved to: /app/test_results_knowledge_progression.json")
    
    # Return exit code based on success
    return 0 if summary["failed"] == 0 else 1

if __name__ == "__main__":
    exit(main())