#!/usr/bin/env python3
"""
Backend Test Suite for AdaptiLearn
Tests knowledge level progression and AI Image Generation features.
"""

import requests
import json
import time
import base64
from typing import Dict, Any, Optional

# Backend URL from frontend/.env
BACKEND_URL = "https://judge-impressor.preview.emergentagent.com/api"
TEST_USER_ID = "test_user_image_gen_456"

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
        print("🧪 Starting AdaptiLearn AI Image Generation Tests\n")
        
        # Test 1: Health check
        if not self.test_health_check():
            return self.get_summary()
        
        # Test 2: Create session
        if not self.test_create_session():
            return self.get_summary()
        
        # Test 3: Visual topics should generate images
        self.test_visual_topic_image_generation()
        
        # Test 4: Abstract topics should NOT generate images
        self.test_abstract_topic_no_images()
        
        # Test 5: Chat functionality with images
        self.test_chat_functionality_with_images()
        
        # Test 6: API structure validation
        self.test_image_generation_api_structure()
        
        # Test 7: Error handling
        self.test_error_handling()
        
        return self.get_summary()

    def test_visual_topic_image_generation(self) -> bool:
        """Test that visual topics generate images"""
        print("=== TESTING VISUAL TOPIC IMAGE GENERATION ===\n")
        
        visual_topics = [
            "What is photosynthesis?",
            "Explain the solar system",
            "Show me DNA structure",
            "What does the human heart look like?",
            "Explain the water cycle"
        ]
        
        success = True
        for topic in visual_topics:
            print(f"--- Testing Visual Topic: {topic} ---")
            response = self.send_chat_message(topic)
            
            if not response:
                self.log_result("Visual Topic Test", False, f"Failed to get response for: {topic}")
                success = False
                continue
            
            images = response.get("images")
            if images and len(images) > 0:
                # Validate base64 encoding
                try:
                    for i, img_data in enumerate(images):
                        base64.b64decode(img_data)
                    self.log_result("Visual Topic Test", True, f"Generated {len(images)} valid base64 images for: {topic}")
                except Exception as e:
                    self.log_result("Visual Topic Test", False, f"Invalid base64 image data for {topic}: {str(e)}")
                    success = False
            else:
                self.log_result("Visual Topic Test", False, f"No images generated for visual topic: {topic}")
                success = False
            
            time.sleep(2)  # Rate limiting
        
        return success

    def test_abstract_topic_no_images(self) -> bool:
        """Test that abstract topics do NOT generate images"""
        print("=== TESTING ABSTRACT TOPIC (NO IMAGES) ===\n")
        
        abstract_topics = [
            "What is philosophy?",
            "Explain logical reasoning",
            "What is the meaning of life?",
            "Tell me about ethics",
            "What is consciousness?"
        ]
        
        success = True
        for topic in abstract_topics:
            print(f"--- Testing Abstract Topic: {topic} ---")
            response = self.send_chat_message(topic)
            
            if not response:
                self.log_result("Abstract Topic Test", False, f"Failed to get response for: {topic}")
                success = False
                continue
            
            images = response.get("images")
            if images is None or len(images) == 0:
                self.log_result("Abstract Topic Test", True, f"Correctly no images generated for abstract topic: {topic}")
            else:
                self.log_result("Abstract Topic Test", False, f"Unexpected images generated for abstract topic: {topic} (got {len(images)} images)")
                success = False
            
            time.sleep(2)  # Rate limiting
        
        return success

    def test_chat_functionality_with_images(self) -> bool:
        """Test that chat functionality still works properly with image generation"""
        print("=== TESTING CHAT FUNCTIONALITY WITH IMAGES ===\n")
        
        # Test a visual topic
        response = self.send_chat_message("Explain how a volcano works")
        
        if not response:
            self.log_result("Chat Functionality", False, "Failed to get chat response")
            return False
        
        # Check all expected fields are present
        required_fields = ["messageId", "content", "detectedSubject", "sessionId"]
        missing_fields = [field for field in required_fields if field not in response]
        
        if missing_fields:
            self.log_result("Chat Functionality", False, f"Missing required fields: {missing_fields}")
            return False
        
        # Check content is meaningful
        content = response.get("content", "")
        if len(content) < 50:
            self.log_result("Chat Functionality", False, f"Response content too short: {len(content)} characters")
            return False
        
        # Check if images were generated (expected for volcano topic)
        images = response.get("images")
        if images and len(images) > 0:
            self.log_result("Chat Functionality", True, f"Chat working with {len(images)} images generated")
        else:
            self.log_result("Chat Functionality", True, "Chat working (no images generated for this topic)")
        
        return True

    def test_image_generation_api_structure(self) -> bool:
        """Test the API structure for image generation"""
        print("=== TESTING IMAGE GENERATION API STRUCTURE ===\n")
        
        # Test with specific payload structure
        payload = {
            "message": "What is photosynthesis?",
            "mode": "learning"
        }
        
        try:
            response = requests.post(
                f"{BACKEND_URL}/chat", 
                headers={"x-user-id": TEST_USER_ID}, 
                json=payload, 
                timeout=30
            )
            
            if response.status_code != 200:
                self.log_result("API Structure Test", False, f"API returned status {response.status_code}: {response.text}")
                return False
            
            data = response.json()
            
            # Verify ChatResponse structure
            expected_fields = ["messageId", "content", "sessionId"]
            missing_fields = [field for field in expected_fields if field not in data]
            
            if missing_fields:
                self.log_result("API Structure Test", False, f"Missing required fields in ChatResponse: {missing_fields}")
                return False
            
            # Check images field
            if "images" in data:
                images = data["images"]
                if images is not None and len(images) > 0:
                    # Validate each image is base64
                    for i, img in enumerate(images):
                        if not isinstance(img, str):
                            self.log_result("API Structure Test", False, f"Image {i} is not a string")
                            return False
                        try:
                            base64.b64decode(img)
                        except Exception as e:
                            self.log_result("API Structure Test", False, f"Image {i} is not valid base64: {str(e)}")
                            return False
                    
                    self.log_result("API Structure Test", True, f"API structure correct with {len(images)} valid base64 images")
                else:
                    self.log_result("API Structure Test", True, "API structure correct (no images)")
            else:
                self.log_result("API Structure Test", True, "API structure correct (images field not present)")
            
            return True
            
        except Exception as e:
            self.log_result("API Structure Test", False, f"Exception during API test: {str(e)}")
            return False

    def test_error_handling(self) -> bool:
        """Test error handling when image generation might fail"""
        print("=== TESTING ERROR HANDLING ===\n")
        
        # Test with a very complex prompt that might cause issues
        complex_prompt = "Generate a detailed molecular diagram of the most complex organic compound known to science with all electron configurations and quantum mechanical properties visualized in 3D space"
        
        response = self.send_chat_message(complex_prompt)
        
        if not response:
            self.log_result("Error Handling", False, "Failed to get response for complex prompt")
            return False
        
        # Even if image generation fails, chat should still work
        content = response.get("content", "")
        if len(content) < 20:
            self.log_result("Error Handling", False, "Chat response too short, error handling may have failed")
            return False
        
        self.log_result("Error Handling", True, "Chat continues to work even with complex image prompts")
        return True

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